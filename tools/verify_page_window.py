#!/usr/bin/env python3
"""The page's own window (batch 59.2, ``ratesplot/web_window.py``), tried with Playwright's mouse on the installed Chrome. A line for each check; exit 1 if any failed.

    python tools/verify_page_window.py --cache CACHE            # every part, plain and in a frame, a few at once
    python tools/verify_page_window.py --cache CACHE --only opens,zooms_tab --plain

It serves the page itself, one Canadian chart from the regression set's download cache, on two ports: as it is, and with every
drawing made to take twelve seconds, for what is done while one is awaited. Each part is tried twice: the page by itself, and in
a frame of the same site with the ``sandbox`` and ``allow`` that Streamlit Community Cloud gives its own (read off the live
page, 2026-12-30), where a script can neither move nor size the window but by the page round it.

Headless, so it takes no focus. Pop-up blocking is left on, as in anyone's Chrome (Playwright turns it off). A headless screen
is 800 by 600, and Chrome holds a window to its screen: only the parts that look at the chart give the browser a size, since a
pop-up then gets that size too, fills the screen and can't be moved. The parts with two monitors, the right one narrower and
taller, have them from Chrome's own ``--screen-info``, and Chrome's permission to manage windows on both set as it would be by
its question, which a headless Chrome never shows. The browser's own zoom, which Playwright's wheel doesn't turn, is set by a
small extension made for the trial, the page hearing a wheel just before, as with a hand on it.
"""

from __future__ import annotations

import argparse
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.parse
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from ratesplot import web_window  # noqa: E402

PARTS = ("opens", "carries", "moves", "leaves", "waits", "unheard", "crosses", "asks", "spread", "zooms", "zooms_tab", "narrow", "reloads", "unkept", "scales")
AT_ONCE = 4
SLOW_SECONDS = 12
CHART = "-c --yield --debt --no-interest --no-gdp -s:2010 --e:2026-09-01"
TWO = CHART + " -u"  # a second tab, drawn after the one in front
MONITORS = ["--screen-info={1600x1000}{1600,-200 900x1400}"]
SIZE = {"opens": ["--window-size=1400,900"], "leaves": ["--window-size=1400,900"], "waits": ["--window-size=1400,900"], "unheard": ["--window-size=1400,900"], "crosses": MONITORS, "asks": MONITORS, "spread": MONITORS,
        "narrow": ["--window-size=640,900"], "reloads": ["--window-size=1700,900"], "scales": ["--window-size=1200,900"]}
# What Community Cloud puts round the app: its frame's own attributes, and an address kept the same as the app's.
ALLOW = ("accelerometer; ambient-light-sensor; autoplay; battery; camera; clipboard-write; document-domain; encrypted-media; fullscreen; geolocation; gyroscope; "
         "layout-animations; legacy-image-formats; magnetometer; microphone; midi; oversized-images; payment; picture-in-picture; publickey-credentials-get; "
         "sync-xhr; usb; vr ; wake-lock; xr-spatial-tracking")
SANDBOX = "allow-forms allow-modals allow-popups allow-popups-to-escape-sandbox allow-same-origin allow-scripts allow-downloads"
ROUND = f"""<!doctype html><title>round</title><style>html, body {{ margin: 0; height: 100%; overflow: hidden }} iframe {{ border: 0; width: 100%; height: 100% }}</style>
<iframe allow="{ALLOW}" sandbox="{SANDBOX}"></iframe>
<script>const app = document.querySelector("iframe"); app.src = "/" + location.search;
setInterval(() => {{ const at = app.contentWindow.location.search; if (at !== location.search && app.contentWindow.location.href !== "about:blank") history.replaceState(null, "", location.pathname + at); }}, 50);</script>"""
_SERVED = """import sys, time
sys.path[:0] = [{tools!r}, {root!r}]
import regress_charts
from pathlib import Path
from ratesplot import http, web
if not getattr(http, "served_from_disk", False):
    http.served_from_disk = True
    regress_charts.install_disk_cache(http, Path({cache!r}))
    drawn = web.build_figure
    def slowly(*args, **words):
        time.sleep({seconds})
        return drawn(*args, **words)
    web.build_figure = slowly
web.main()
"""

IMAGE = """() => {
  const find = (root) => { for (const e of root.querySelectorAll('*')) { if (e.matches('.chart img')) return e; if (e.shadowRoot) { const f = find(e.shadowRoot); if (f) return f; } } return null; };
  const img = find(document);
  if (!img || !img.complete || !img.naturalWidth) return null;
  const r = img.getBoundingClientRect();
  return { x: r.left, y: r.top, w: r.width, h: r.height };
}"""
NOTES = "() => [...document.querySelectorAll('.ratesplot-window-note')].map((e) => e.textContent)"
PLACE = "() => { const w = window.top; return { x: w.screenX, y: w.screenY, w: w.outerWidth, h: w.outerHeight }; }"
LINE = "() => new URLSearchParams(location.search).get('chart') || ''"
START = "() => document.querySelector('section[data-testid=\"stSidebar\"] input[aria-label=\"Start\"]')?.value || ''"
WHEELS = "() => { window.taken = []; window.addEventListener('wheel', (e) => window.taken.push(e.defaultPrevented), { passive: true }); }"


class Trial:
    """One part, on the page by itself or in a frame: what it found, and the hands it uses."""

    def __init__(self, part: str, base: str, framed: bool) -> None:
        self.part, self.base, self.framed = part, base, framed
        self.said: list[str] = []
        self.failed = 0
        self.opened: list = []
        self.held: list | None = None  # what the server says, while it is held back from the browser ("unheard")

    def check(self, name: str, ok: bool, detail: object = "") -> None:
        self.failed += not ok
        self.said.append(f"{'ok  ' if ok else 'FAIL'} {self.part}{', in a frame' if self.framed else ''}: {name}" + (f"  [{detail}]" if detail != "" and not ok else ""))

    @property
    def address(self) -> str:
        return f"{self.base}/{'round' if self.framed else ''}?chart=" + urllib.parse.quote_plus(TWO if self.part == "waits" else CHART)

    def dress(self, context) -> None:
        """The page round the app, on every page of ``context`` that asks for it."""
        context.route("**/round?*", lambda route: route.fulfill(status=200, content_type="text/html", body=ROUND))

    def between(self, socket) -> None:
        """Between the page and its server: what the server says goes on to the browser, but while it is held back."""
        server = socket.connect_to_server()
        server.on_message(lambda message: socket.send(message) if self.held is None else self.held.append((socket.send, message)))

    def say(self, count: int | None = None) -> None:
        """Send on what was held back, the first ``count`` or all, in its order: more may come in as each is sent."""
        while self.held and count != 0:
            send, message = self.held.pop(0)
            send(message)
            count = None if count is None else count - 1

    def start_held(self, page, after: int = 0, seconds: float = 11) -> tuple[int, str]:
        """The place, past the first ``after``, of the message held back that gives the Start box its text, and the text; (0, "") if none comes."""
        from streamlit.proto.ForwardMsg_pb2 import ForwardMsg  # noqa: PLC0415

        end = time.monotonic() + seconds
        while time.monotonic() < end:
            for place, (_send, message) in enumerate(self.held[after:], after + 1):
                box = ForwardMsg.FromString(message).delta.new_element.text_input
                if box.label == "Start" and box.set_value:
                    return place, box.value
            page.wait_for_timeout(50)
        return 0, ""

    def app(self, page):
        """The frame the app is in: the page's own, or the one inside it."""
        return next((frame for frame in page.frames if frame != page.main_frame and frame.url.startswith(self.base)), None) if self.framed else page.main_frame

    def ask(self, page, script: str, argument: object = None):
        return self.app(page).evaluate(script, argument)

    def ready(self, page, seconds: float = 120) -> dict:
        """The picture's place once the page's runs have ended and stayed so for half a second."""
        end, since = time.monotonic() + seconds, None
        while time.monotonic() < end:
            found = None
            try:
                if self.app(page) is not None and self.ask(page, "() => document.querySelector('[data-testid=\"stApp\"]')?.getAttribute('data-test-script-state') === 'notRunning'"):
                    found = self.ask(page, IMAGE)
            except Exception:  # noqa: BLE001 (a frame that is loading)
                found = None
            since = None if found is None else since or time.monotonic()
            if since is not None and time.monotonic() - since >= 0.5:
                return found
            page.wait_for_timeout(50)
        raise TimeoutError("the page wasn't ready")

    def panned(self, page, before: str, seconds: float = 90) -> dict:
        """The picture's place once a pan has been drawn: till then the old one stays off its place, its axes under what was the margin."""
        end = time.monotonic() + seconds
        while self.ask(page, LINE) == before and time.monotonic() < end:
            page.wait_for_timeout(50)
        return self.ready(page)

    def heard(self, page, seconds: float = 40) -> int:
        """How many windows have opened, once Playwright has told of one: it does so only when the window's first answer has come."""
        end = time.monotonic() + seconds
        while not self.opened and time.monotonic() < end:
            page.wait_for_timeout(50)
        return len(self.opened)

    def noted(self, page, words: str, seconds: float = 40) -> bool:
        """Whether a note with these words shows: it is there for ten seconds, twenty with a button, which on a busy machine end before the chart is drawn."""
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            try:
                if any(words in each for each in self.ask(page, NOTES)):
                    return True
            except Exception:  # noqa: BLE001 (a frame that is loading)
                pass
            page.wait_for_timeout(100)
        return False

    def drag(self, page, start: tuple[float, float], by: tuple[float, float], steps: int = 12) -> None:
        """A right drag by so much of the screen: the pointer's place on the page is worked out from where the window is at each step, as it moves with it."""
        first = self.ask(page, PLACE)
        page.mouse.move(*start)
        page.mouse.down(button="right")
        for step in range(1, steps + 1):
            now = self.ask(page, PLACE)
            page.mouse.move(start[0] + by[0] * step / steps + first["x"] - now["x"], start[1] + by[1] * step / steps + first["y"] - now["y"])
            page.wait_for_timeout(25)
        page.mouse.up(button="right")
        page.wait_for_timeout(300)

    def ctrl_wheel(self, page, place: tuple[float, float]) -> None:
        page.mouse.move(*place)
        page.keyboard.down("Control")
        page.mouse.wheel(0, -100)
        page.keyboard.up("Control")
        page.wait_for_timeout(100)

    def own_window(self, context, page, features: str):
        """A window of the page's own, opened by the page as the drag does, once its chart is drawn."""
        with context.expect_page() as got:
            self.ask(page, "(features) => { window.open(window.top.location.href, '_blank', features); }", "popup," + features)
        self.ready(got.value)
        return got.value

    def permit(self, browser, page, setting: str) -> None:
        """Chrome's permission to manage windows on every monitor, set as its question would: "prompt" is not yet asked."""
        target = page.context.new_cdp_session(page).send("Target.getTargetInfo")["targetInfo"]
        browser.new_browser_cdp_session().send("Browser.setPermission", {
            "origin": self.base, "permission": {"name": "window-management"}, "setting": setting, "browserContextId": target["browserContextId"]})

    # -- the parts ----------------------------------------------------------------------------------

    def opens(self, context, page, img) -> None:
        self.ask(page, "() => { window.menus = []; window.addEventListener('contextmenu', (e) => window.menus.push(e.defaultPrevented)); }")
        before = self.ask(page, LINE)
        self.drag(page, at(img, 0.5, 0.5), (-80, 0))
        margin = at(self.panned(page, before), 0.02, 0.5)
        self.check("a right drag over the axes pans and opens nothing", not self.opened and self.ask(page, LINE) != before, self.ask(page, LINE))
        self.drag(page, margin, (120, 60))
        self.check("off them it opens one window, pop-ups blocked", self.heard(page) == 1, len(self.opened))
        self.check("no menu after either", all(self.ask(page, "() => window.menus")), self.ask(page, "() => window.menus"))
        if self.opened:
            window = self.opened[0]
            self.check("it says that the tab stays", self.noted(window, "The tab stays"))
            self.ready(window)
            self.check("the window shows the same chart", self.ask(window, LINE) == self.ask(page, LINE), self.ask(window, LINE))
            self.check("and knows itself for one", not self.ask(window, "() => window.top.toolbar.visible"))
            self.check("the tab says nothing under it", not self.ask(page, NOTES), self.ask(page, NOTES))

    def waits(self, context, page, img) -> None:
        self.ask(page, WHEELS)
        before, start, by = self.ask(page, START), at(img, 0.45, 0.5), img["w"] * 0.2
        self.drag(page, start, (by, 0), steps=4)
        first = self.asked_since(page, before)
        self.check("a pan asks for other dates", first != before, first)
        place = at(img, 0.12, 0.4)  # over the axes, but for the picture, which the pan has moved off them until it is drawn again
        self.ctrl_wheel(page, place)
        self.check("while it is drawn, the wheel over its axes is still the chart's", self.ask(page, "() => window.taken") == [True], self.ask(page, "() => window.taken"))
        second = self.asked_since(page, first)
        self.drag(page, start, (by, 0), steps=4)
        third = self.asked_since(page, second)
        self.check("and a right drag the chart's too", not self.opened and third != second, third)
        starts = [year_of(text) for text in (before, first, second, third)]
        self.check("the second pan goes on from the first, the wheel from both", starts[1] < starts[0] and starts[2] > starts[1] and starts[3] < starts[2], starts)
        off = self.ask(page, IMAGE)
        self.check("the picture lies as far off as both", off is not None and abs(off["x"] - img["x"] - 2 * by) <= 3, f"{img} {off} {by}")
        # Two at once: the second reaches the server before the browser has heard what the first made of the dates.
        for _twice in range(2):
            self.drag(page, start, (by / 4, 0), steps=2)
        drawn, last = self.panned(page, self.ask(page, LINE)), third
        third = self.ask(page, START)
        self.check("two pans one straight after the other: both count", 1.6 <= (year_of(last) - year_of(third)) / ((starts[2] - starts[3]) / 4) <= 2.4, f"{last} {third} {starts}")
        self.check("drawn, it is in its place, by the dates asked for last", abs(drawn["x"] - img["x"]) <= 1 and self.ask(page, LINE).count(f"--start:{third}") == 1, f"{drawn} {third} {self.ask(page, LINE)}")

        # Back between two pans: the second goes on from where Back went, not from the first.
        before = self.ask(page, LINE)
        self.drag(page, start, (by / 2, 0), steps=3)
        page.wait_for_timeout(200)
        self.app(page).get_by_role("button", name="Back").click()
        page.wait_for_timeout(200)
        self.drag(page, start, (by / 4, 0), steps=2)
        self.panned(page, before)
        ended = self.ask(page, START)
        self.check("a pan taken back and another: the second alone", 0.6 <= (year_of(third) - year_of(ended)) / ((starts[2] - starts[3]) / 4) <= 1.4, f"{third} {ended} {starts}")

    def unheard(self, context, page, img) -> None:
        """Back clicked before the browser has heard of a pan, and another pan before it has heard of Back: it then says the first's Start, which
        Back was sent without. A busy server's work, done here by holding back what it says (14.4's full run, 2026-12-31: the Back was lost)."""
        start, by, before, line = at(img, 0.45, 0.5), img["w"] * 0.2, self.ask(page, START), self.ask(page, LINE)
        self.drag(page, start, (by / 2, 0), steps=3)
        self.asked_since(page, before)
        self.panned(page, line)
        drawn, line = self.ask(page, START), self.ask(page, LINE)  # one pan drawn first: Back is greyed until then
        self.held = []
        self.drag(page, start, (by / 2, 0), steps=3)
        told, first = self.start_held(page)
        self.app(page).get_by_role("button", name="Back").click()
        back = self.start_held(page, told)[1]
        self.check("Back is clicked, the browser not knowing of the pan", first != drawn == back == self.ask(page, START), f"{drawn} {first} {back} {self.ask(page, START)}")
        self.say(told)
        self.check("then it hears of the pan, not of Back", self.asked_since(page, drawn) == first and bool(self.held), f"{first} {self.ask(page, START)} {len(self.held)}")
        self.drag(page, start, (by / 4, 0), steps=2)
        self.say()
        self.held = None
        self.panned(page, line)
        ended = self.ask(page, START)
        shares = [(year_of(drawn) - year_of(text)) / (year_of(before) - year_of(drawn)) for text in (first, ended)]
        self.check("a pan then goes on from where Back went, not from the first", 0.8 <= shares[0] <= 1.2 and 0.4 <= shares[1] <= 0.6, f"{before} {drawn} {first} {ended} {shares}")

    def narrow(self, context, page, img) -> None:
        """Under 700 pixels the page draws a square chart for a phone: a pan there sets the limits too."""
        self.check("a narrow window has the phone's chart", img["h"] / img["w"] > 0.9, img)
        before = self.ask(page, LINE)
        self.drag(page, at(img, 0.5, 0.5), (0, 50), steps=4)
        self.panned(page, before)
        self.check("a pan downwards sets its limits", "max:" in self.ask(page, LINE), self.ask(page, LINE))

    def reloads(self, context, page, img) -> None:
        """The sidebar's edge dragged and the page loaded again, the sidebar its old width: the chart as wide as its column, no zoom having been."""
        def column() -> float:
            return self.ask(page, """() => { const c = document.querySelector('[data-testid="stMainBlockContainer"]'), s = getComputedStyle(c); return c.clientWidth - parseFloat(s.paddingLeft) - parseFloat(s.paddingRight); }""")

        edge = self.ask(page, """() => { const r = document.querySelector('[data-testid="stSidebarResizeHandle"]').getBoundingClientRect(); return [r.left + r.width / 2, r.top + 300]; }""")
        page.mouse.move(*edge)
        page.mouse.down()
        page.mouse.move(edge[0] + 200, edge[1], steps=6)
        page.mouse.up()
        page.wait_for_timeout(600)
        now = self.ask(page, IMAGE)
        self.check("the sidebar dragged wider: the chart goes with its column", now["w"] < img["w"] - 150 and abs(now["w"] - column()) <= 2, f"{img['w']} {now['w']} {column()}")
        page.reload()
        page.wait_for_timeout(500)
        again = self.ready(page)
        page.wait_for_timeout(800)
        self.check("loaded again: as wide as its column, whatever that is now", abs(self.ask(page, IMAGE)["w"] - column()) <= 2, f"{again} {column()}")

    def unkept(self, context, page, img) -> None:
        """A browser that keeps nothing for the page: everything but what outlasts a reload."""
        self.check("the page has no error", "Component Error" not in self.ask(page, "() => document.body.innerText"), self.ask(page, "() => document.body.innerText")[:200])
        page.mouse.click(5, 5)
        window = self.own_window(context, page, "width=520,height=420,left=20,top=20")
        before = self.ask(window, PLACE)
        self.drag(window, (400, 20), (60, 40))
        after = self.ask(window, PLACE)
        self.check("a right drag still moves a window of its own", abs(after["x"] - before["x"] - 60) <= 2, f"{before} {after}")

    def scales(self, context, page, img) -> None:
        """A window taken to a monitor of another scale: no phone, and the chart as wide as its column."""
        session, line = context.new_cdp_session(page), self.ask(page, LINE)
        for scale in (2, 1, 1.5, 1):
            session.send("Emulation.setDeviceMetricsOverride", {"width": 1180, "height": 850, "deviceScaleFactor": scale, "mobile": False})
            page.wait_for_timeout(700)
        now = self.ready(page)
        self.check("the same chart at every scale", now["h"] / now["w"] < 0.8 and self.ask(page, LINE) == line, now)
        # A maximized window sent to a smaller monitor of a larger scale, both told at once.
        session.send("Emulation.setDeviceMetricsOverride", {"width": 1800, "height": 1000, "deviceScaleFactor": 1, "mobile": False})
        page.wait_for_timeout(700)
        wide = self.ask(page, IMAGE)
        session.send("Emulation.setDeviceMetricsOverride", {"width": 1200, "height": 700, "deviceScaleFactor": 1.25, "mobile": False})
        page.wait_for_timeout(900)
        small = self.ask(page, IMAGE)
        self.check("another size and another scale at once: fitted anew", small["x"] + small["w"] <= 1200 < wide["x"] + wide["w"], f"{wide} {small}")

    def asked_since(self, page, before: str, seconds: float = 11) -> str:
        """The Start in its box once it is another than ``before``: the address has it only when the chart is drawn."""
        end = time.monotonic() + seconds
        while self.ask(page, START) == before and time.monotonic() < end:
            page.wait_for_timeout(25)
        return self.ask(page, START)

    def carries(self, context, page, img) -> None:
        x, y = 330, 20  # the page's head, off the picture
        page.mouse.move(x, y)
        page.mouse.down(button="right")
        page.mouse.move(x + 45, y + 5)
        self.check("it opens while the button is held", self.heard(page) == 1, len(self.opened))
        if not self.opened:
            return
        window = self.opened[0]
        place = "() => ({ x: screenX, y: screenY, w: outerWidth, h: outerHeight })"
        before = window.evaluate(place)
        for step in range(1, 7):
            page.mouse.move(x + 45 + 10 * step, y + 5 + 5 * step)
            page.wait_for_timeout(25)
        page.wait_for_timeout(300)
        after = window.evaluate(place)
        self.check("and goes on with the pointer", abs(after["x"] - before["x"] - 60) <= 2 and abs(after["y"] - before["y"] - 30) <= 2, f"{before} {after}")
        self.check("its size as it was", same_size(after, before), f"{before} {after}")
        page.mouse.up(button="right")
        page.mouse.move(x, y)
        page.wait_for_timeout(300)
        self.check("and stays once the button is let go", window.evaluate(place) == after)

    def moves(self, context, page, img) -> None:
        page.mouse.click(5, 5)
        window = self.own_window(context, page, "width=520,height=420,left=20,top=20")
        before = self.ask(window, PLACE)
        self.drag(window, (400, 20), (60, 40))
        after = self.ask(window, PLACE)
        self.check("a right drag moves the window by as much", abs(after["x"] - before["x"] - 60) <= 2 and abs(after["y"] - before["y"] - 40) <= 2, f"{before} {after}")
        self.check("and leaves its size", same_size(after, before), f"{before} {after}")
        self.check("and opens no other", len(self.opened) == 1, len(self.opened))

    def leaves(self, context, page, img) -> None:
        margin = at(img, 0.02, 0.5)
        self.ask(page, "() => { window.menus = []; window.addEventListener('contextmenu', (e) => window.menus.push(e.defaultPrevented)); }")
        page.mouse.click(*margin, button="right")
        page.wait_for_timeout(200)
        self.check("a right click off the axes keeps the browser's menu", self.ask(page, "() => window.menus") == [False], self.ask(page, "() => window.menus"))
        self.drag(page, margin, (20, 10))
        self.check("a slip of the hand opens nothing", not self.opened)
        self.ask(page, WHEELS)
        for place in (margin, at(img, 0.5, 0.5)):
            self.ctrl_wheel(page, place)
        self.check("Ctrl and the wheel: the browser's off the axes, the chart's over them", self.ask(page, "() => window.taken") == [False, True], self.ask(page, "() => window.taken"))

    def crosses(self, context, page, img) -> None:
        head = (400, 20)
        page.mouse.click(5, 5)
        self.permit(context.browser, page, "granted")
        window = self.own_window(context, page, "width=1100,height=600,left=200,top=100")
        before = self.ask(window, PLACE)
        self.drag(window, head, (1200, 0), steps=24)
        after = self.ask(window, PLACE)
        self.check("with the browser's word a right drag takes the window to the other monitor", after["x"] == 1600, f"{before} {after}")
        self.check("cut down to fit it", after["w"] <= 901 and abs(after["h"] - before["h"]) <= 8, after)
        self.check("and says nothing", not self.ask(window, NOTES), self.ask(window, NOTES))
        self.drag(window, head, (0, 60))
        lower = self.ask(window, PLACE)
        self.check("a drag there moves it on", abs(lower["y"] - after["y"] - 60) <= 2, lower)
        self.drag(window, head, (-1000, 0), steps=24)
        back = self.ask(window, PLACE)
        self.check("and a later one brings it back, its size too", back["x"] < 1600 and same_size(back, before), f"{before} {back}")

    def asks(self, context, page, img) -> None:
        head, browser = (400, 20), context.browser
        page.mouse.click(5, 5)
        self.permit(browser, page, "prompt")
        window = self.own_window(context, page, "width=700,height=500,left=600,top=100")
        button = self.app(window).locator(".ratesplot-window-note button")
        self.drag(window, head, (900, 0), steps=24)
        held = self.ask(window, PLACE)
        self.check("without the browser's word the window stays on its monitor", held["x"] + held["w"] <= 1601, held)
        self.check("and a note offers to ask", button.count() == 1, self.ask(window, NOTES))
        self.drag(window, head, (-500, 0), steps=12)
        self.drag(window, head, (300, 0), steps=12)
        self.check("stopped by the edge, the pointer still on the monitor, it offers to ask too", button.count() == 1, self.ask(window, NOTES))
        page.mouse.move(700, 20)
        with context.expect_page() as got:
            page.mouse.down(button="right")
            page.mouse.move(760, 24, steps=3)
        page.mouse.move(1650, 24, steps=12)
        page.mouse.up(button="right")
        self.noted(got.value, "until you let the page")  # before the chart is drawn, which on a busy machine takes longer than the note's twenty seconds
        got.value.wait_for_timeout(500)
        # Seen, not only there: within the window it is in, since the tab lies under that (NG_Analysis's fault of 2026-12-30).
        rect = self.ask(got.value, "() => { const r = document.querySelector('.ratesplot-window-note')?.getBoundingClientRect(); return r && r.left >= 0 && r.top >= 0 && r.right <= innerWidth && r.bottom <= innerHeight; }")
        self.check("a window dragged out of the tab and past the edge offers it itself, in sight, the tab lying under it",
                   self.app(got.value).locator(".ratesplot-window-note button").count() == 1 and rect is True and not self.ask(page, NOTES), f"{self.ask(got.value, NOTES)} {rect} {self.ask(page, NOTES)}")
        self.ready(got.value)
        got.value.close()
        self.drag(window, head, (300, 0), steps=12)  # the note anew: it stays ten seconds, which a full machine has used up by now
        self.permit(browser, page, "granted")
        button.click()
        window.wait_for_timeout(500)
        self.check("asked and given, it says so", any("on to your other monitors" in each for each in self.ask(window, NOTES)), self.ask(window, NOTES))
        self.drag(window, head, (900, 0), steps=24)
        self.check("and the next drag goes over", self.ask(window, PLACE)["x"] >= 1600, self.ask(window, PLACE))
        self.drag(window, head, (-900, 0), steps=24)
        self.permit(browser, page, "denied")
        self.drag(window, head, (900, 0), steps=24)
        self.check("refused, it names the title bar and has no button", button.count() == 0 and any("title bar takes it to another" in each for each in self.ask(window, NOTES)), self.ask(window, NOTES))
        self.check("and stays", self.ask(window, PLACE)["x"] < 1600, self.ask(window, PLACE))

    def spread(self, context, page, img) -> None:
        head = (400, 20)
        page.mouse.click(5, 5)
        self.permit(context.browser, page, "granted")
        window = self.own_window(context, page, "width=700,height=500,left=600,top=100")
        session = context.new_cdp_session(window)
        session.send("Browser.setWindowBounds", {  # what the title bar and the edges do
            "windowId": session.send("Browser.getWindowForTarget")["windowId"], "bounds": {"left": 300, "top": 100, "width": 2000, "height": 600}})
        window.wait_for_timeout(500)
        before = self.ask(window, PLACE)
        self.check("a window lies over both monitors", before["w"] >= 1990 and before["x"] == 300, before)
        self.drag(window, head, (80, 40))
        self.check("a right drag leaves its size and place", self.ask(window, PLACE) == before, self.ask(window, PLACE))
        self.check("and names the title bar", any("cut it down to fit. Its title bar" in each for each in self.ask(window, NOTES)), self.ask(window, NOTES))
        zoomed = """(scale) => {  // the browser's zoom, as the script hears it
            Object.defineProperty(window, 'devicePixelRatio', { value: scale, configurable: true });
            window.dispatchEvent(new WheelEvent('wheel', { ctrlKey: true, screenX: window.top.screenX + 200, screenY: window.top.screenY + 200 }));
            window.dispatchEvent(new Event('resize'));
        }"""
        self.ask(window, zoomed, 1.1)
        window.wait_for_timeout(300)
        self.check("so does the browser's zoom", self.ask(window, PLACE) == before, self.ask(window, PLACE))
        self.ask(window, "() => window.top.resizeTo(700, 500)")
        window.wait_for_timeout(300)
        small = self.ask(window, PLACE)
        self.ask(window, zoomed, 1.21)
        window.wait_for_timeout(300)
        self.check("which sizes a window that fits its monitor", abs(self.ask(window, PLACE)["w"] - small["w"] * 1.1) <= 8, f"{small} {self.ask(window, PLACE)}")

    def zoomed(self, driver) -> None:
        """The browser's own zoom, in a window of the page's own and in a tab: the chart changes as all the rest does, whether the window can follow or not."""
        with tempfile.TemporaryDirectory(prefix="ratesplot_", ignore_cleanup_errors=True) as folder:
            extension = Path(folder, "extension")
            extension.mkdir()
            (extension / "manifest.json").write_text(json.dumps({
                "manifest_version": 3, "name": "zoom", "version": "1", "permissions": ["tabs"], "host_permissions": [self.base.rsplit(":", 1)[0] + "/*"], "background": {"service_worker": "zoom.js"}}))
            (extension / "zoom.js").write_text(
                "self.zoom = async (scale) => { for (const each of await chrome.tabs.query({})) if ((each.url || '').startsWith('" + self.base + "')) await chrome.tabs.setZoom(each.id, scale); };")
            tab = self.part == "zooms_tab"
            # The window's monitor is a tall one, as Terry's three upper ones are: its width is what stops the window.
            args = ["--enable-unsafe-extension-debugging"] + (["--screen-info={1900x1000}", "--window-size=1900,1000"] if tab else ["--screen-info={1400x2600}"])
            context = driver.chromium.launch_persistent_context(str(Path(folder, "profile")), channel="chrome", headless=True, no_viewport=True, args=args, ignore_default_args=["--disable-extensions"])
            self.dress(context)
            page = context.pages[0]
            context.browser.new_browser_cdp_session().send("Extensions.loadUnpacked", {"path": str(extension)})
            worker = context.service_workers[0] if context.service_workers else context.wait_for_event("serviceworker")
            page.goto(self.address)
            self.ready(page)
            window = page if tab else self.own_window(context, page, "width=1000,height=1100,left=100,top=50")
            usual, size, steps, line = self.ready(window), self.ask(window, PLACE), [], self.ask(window, LINE)

            def zoom(scale: float) -> None:
                self.ask(window, "() => window.dispatchEvent(new WheelEvent('wheel', { ctrlKey: true, screenX: window.top.screenX + 200, screenY: window.top.screenY + 200 }))")
                worker.evaluate("(scale) => zoom(scale)", scale)

            def comes_to(scale: float, whole: float) -> tuple:
                """The chart's share of ``whole`` at this zoom: a full machine lays the page out slowly, so the size it comes to is judged, and must stay."""
                began = time.monotonic()
                while True:
                    now, told = self.ask(window, IMAGE), self.ask(window, "() => devicePixelRatio")
                    if now and abs(told - scale) < 0.01 and abs(now["w"] / whole - 1) <= 0.01 or time.monotonic() - began > 8:
                        break
                    window.wait_for_timeout(100)
                took = time.monotonic() - began
                window.wait_for_timeout(300)
                now = self.ask(window, IMAGE)
                return scale, now and round(now["w"] / whole, 3), self.ask(window, PLACE)["w"], self.ask(window, "() => innerWidth"), round(took, 1)

            for scale in (1.1, 1.25, 1.75, 2, 3, 1.25, 0.75, 1):
                zoom(scale)
                window.wait_for_timeout(700)
                steps.append(comes_to(scale, usual["w"]))
            self.check("the chart keeps its size among the rest at every zoom", all(share is not None and abs(share - 1) <= 0.01 for _, share, *_rest in steps), steps)
            self.said.append(f"     {self.part}{', in a frame' if self.framed else ''}: seconds past 0.7 till it was so: {[took for *_rest, took in steps]}")
            self.check("the same chart, no phone's", self.ask(window, LINE) == line and self.ready(window)["h"] / self.ready(window)["w"] < 0.8, self.ask(window, LINE))
            self.check("its window follows as far as the screen lets it", tab or [w for _, _, w, *_rest in steps][:4] != [size["w"]] * 4 and abs(steps[-1][2] - size["w"]) <= 8, f"{size} {steps}")
            if tab:
                worker.evaluate("(scale) => zoom(scale)", 2)
                window.wait_for_timeout(700)
                self.check("the page scrolls to all of it", self.ask(window, "() => { const m = document.querySelector('[data-testid=\"stMain\"]'); return m.scrollWidth > m.clientWidth && m.scrollHeight > m.clientHeight; }"))
                page.reload()
                self.check("a reload keeps it", abs(self.ready(page)["w"] / usual["w"] - 1) <= 0.01, self.ready(page))
            else:
                self.ask(window, "() => window.top.resizeBy(-120, -100)")  # not under 768, where the sidebar lies over the chart and its column is the wider for it
                window.wait_for_timeout(web_window.ZOOM_WAIT_MS + 1000)  # so soon after a zoom it is seen once the window is still
                self.check("an edge dragged fits it anew", self.ask(window, IMAGE)["w"] < usual["w"] - 50, f"{usual['w']} {self.ask(window, IMAGE)['w']}")
                # Zooms a little further apart than the script's wait, and a window slow to take its size, so that the wait of the zoom before runs out
                # in between: each left the chart another size for good until 2026-12-30, the first the window too.
                usual, size = self.ready(window), self.ask(window, PLACE)
                for name, waits, slow in (("zooms two seconds apart", (50, 100, 150, 250), 0), ("a window slow to take its size", (-500, -300, -100), 900)):
                    found = []
                    for wait in waits:
                        window.wait_for_timeout(web_window.ZOOM_WAIT_MS + 500)
                        self.ask(window, "() => { window.top.ratesplotSized ??= window.top.resizeTo.bind(window.top); window.top.resizeTo = window.top.ratesplotSized; }")
                        zoom(1.25)
                        window.wait_for_timeout(web_window.ZOOM_WAIT_MS + wait)
                        if slow:
                            self.ask(window, "(slow) => { window.top.resizeTo = (width, height) => setTimeout(() => window.top.ratesplotSized(width, height), slow); }", slow)
                        zoom(1)
                        window.wait_for_timeout(slow + web_window.ZOOM_WAIT_MS + 300)
                        found.append(comes_to(1, usual["w"]))
                    self.check(f"{name}: the chart and the window as they were", all(share is not None and abs(share - 1) <= 0.01 and abs(width - size["w"]) <= 8 for _, share, width, *_rest in found), f"{size} {found}")
                self.ask(window, "() => { window.top.resizeTo = window.top.ratesplotSized; }")
                window.wait_for_timeout(web_window.ZOOM_WAIT_MS + 500)
                was = self.ask(window, "() => innerWidth")
                self.ask(window, "() => window.top.resizeBy(80, 60)")
                began = time.monotonic()
                while self.ask(window, "() => innerWidth") == was and time.monotonic() - began < 8:
                    window.wait_for_timeout(50)
                window.wait_for_timeout(300)
                usual, size = self.ask(window, IMAGE), self.ask(window, PLACE)
                zoom(1.25)
                window.wait_for_timeout(700)
                _, share, width, *_rest = found = comes_to(1.25, usual["w"])
                self.check("an edge dragged and a zoom at once after it: both are followed", abs(share - 1) <= 0.01 and abs(width - size["w"] * 1.25) <= 12, f"{size} {found}")
            context.close()

    def run(self) -> Trial:
        from playwright.sync_api import sync_playwright  # noqa: PLC0415

        try:
            with sync_playwright() as driver:
                if self.part.startswith("zooms"):
                    self.zoomed(driver)
                    return self
                browser = driver.chromium.launch(channel="chrome", headless=True, args=SIZE.get(self.part, []), ignore_default_args=["--disable-popup-blocking"])
                context = browser.new_context(no_viewport=True)
                self.dress(context)
                if self.part == "unkept":
                    context.add_init_script("for (const name of ['sessionStorage', 'localStorage']) Object.defineProperty(window, name, { get() { throw new DOMException('no storage', 'SecurityError'); } });")
                if self.part == "unheard":
                    context.route_web_socket("**/_stcore/stream", self.between)
                page, errors = context.new_page(), []
                context.on("page", lambda new: self.opened.append(new))  # not the list's own method, which Playwright can't mark
                page.on("pageerror", lambda error: errors.append(str(error)))
                page.goto(self.address)
                getattr(self, self.part)(context, page, self.ready(page))
                self.check("no errors on the page", not errors, " | ".join(errors[:3]))
                browser.close()
        except Exception as error:  # noqa: BLE001 (a part that stops is a failure, and the others go on)
            self.check("ran to its end", False, f"{type(error).__name__}: {str(error)[:300]}")
        return self


def at(img: dict, across: float, down: float) -> tuple[float, float]:
    return img["x"] + img["w"] * across, img["y"] + img["h"] * down


def same_size(one: dict, other: dict) -> bool:
    return abs(one["w"] - other["w"]) <= web_window.SLACK_PX and abs(one["h"] - other["h"]) <= web_window.SLACK_PX


def year_of(text: str) -> float:
    """A date as its box has it, as a number of years."""
    year, month, day = (*text.split("-"), "1", "1")[:3]
    return int(year) + int(month) / 12 + int(day) / 365


@contextmanager
def served(cache: Path, seconds: float) -> Iterator[str]:
    """The page on a port of its own, its data from ``cache``, each drawing ``seconds`` slower than it is."""
    with tempfile.TemporaryDirectory(prefix="ratesplot_", ignore_cleanup_errors=True) as folder:
        script = Path(folder) / "page.py"
        script.write_text(_SERVED.format(tools=str(ROOT / "tools"), root=str(ROOT), cache=str(cache.resolve()), seconds=seconds), encoding="utf-8")
        with socket.socket() as held:
            held.bind(("127.0.0.1", 0))
            port = held.getsockname()[1]
        server = subprocess.Popen(
            [sys.executable, "-m", "streamlit", "run", str(script), "--server.port", str(port), "--server.address", "127.0.0.1", "--server.headless", "true",
             "--browser.gatherUsageStats", "false", "--server.fileWatcherType", "none"], cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env={**os.environ, "PYTHONIOENCODING": "utf-8"})
        try:
            for _attempt in range(240):
                with socket.socket() as asked:
                    if asked.connect_ex(("127.0.0.1", port)) == 0:
                        break
                time.sleep(0.25)
            yield f"http://127.0.0.1:{port}"
        finally:
            server.terminate()
            server.wait(20)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--cache", type=Path, default=ROOT / "out" / "download_cache", help="download cache folder (default out/download_cache)")
    parser.add_argument("--only", help=f"comma-separated parts (default: {','.join(PARTS)})")
    parser.add_argument("--plain", action="store_true", help="the page by itself only, not in a frame too")
    args = parser.parse_args(argv)
    parts = args.only.split(",") if args.only else list(PARTS)
    if unknown := set(parts) - set(PARTS):
        parser.error(f"unknown part: {', '.join(sorted(unknown))}")
    with served(args.cache, 0) as base, served(args.cache, SLOW_SECONDS) as slow, ThreadPoolExecutor(AT_ONCE) as pool:
        run: Callable[[Trial], Trial] = Trial.run
        trials = [Trial(part, slow if part in ("waits", "unheard") else base, framed) for part in parts for framed in ((False,) if args.plain else (False, True))]
        failed = checks = 0
        for trial in pool.map(run, trials):
            print("\n".join(trial.said), flush=True)
            failed += trial.failed
            checks += sum(line.startswith(("ok", "FAIL")) for line in trial.said)
    print(f"[page window] {checks - failed} of {checks} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

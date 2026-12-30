"""The page's own window, larger, smaller or moved by a mouse off a chart's axes (batch 59.2; Terry, 2026-12-28), as far as a browser lets a page.

NG_Analysis's ``web_window`` of its version 2.55 (its f2b3f03), where it was
built first and tried by Terry on his monitors, with what differs here: the
page round the app on Streamlit Community Cloud, and a chart fitted to its
column's width alone.

A page can neither move nor resize a browser's window of tabs; it can a window
that a page opened. So a right drag begun anywhere on the page but over a
chart's axes opens, from a tab, the same chart in a window of its own under
the pointer, and goes on moving it while the button is held ("detaching the
tab from the browser window and making it an independent window"): the tab
stays, since a script can't close it. In that window the same drag moves it,
as its title bar does. Ctrl and the wheel there, and Ctrl with +, - or 0, are
the browser's own zoom, which this follows by making the window larger or
smaller by as much, about the pointer; in a tab they are the browser's alone.
Over the axes both are the chart's (``web._CHART_JS``), which says so by
``preventDefault``.

The chart is as wide as its column, and a zoom leaves the column as wide on
the screen while all around the chart grows, so the chart kept its size, or
shrank as the sidebar grew. The width it is fitted to is now left alone by a
zoom, in a tab too: the chart grows with the rest, and the page scrolls
sideways where it no longer fits.

⚑ On Streamlit Community Cloud the app is in a frame, of the same site as the
page round it (measured on the live page, 2026-12-30): a window's ``moveTo``
and ``resizeTo`` do nothing called from the frame and work on the page round
it, and the frame isn't given the permission to manage windows on every
display. So the window, its address and that permission are asked of ``host``,
the outermost page where it is this site's, else this one.

What Chrome does was tried, not assumed (2026-12-29, for NG_Analysis). The
press of a right button lets a page open a window, for some five seconds,
pop-ups blocked or not. A window it opened is held to its monitor, moved or
resized, until Chrome has the user's word that the page may manage windows on
all the displays (asked once, by a button in the note that a drag past the
monitor's edge, or one that the edge stops, brings, in the window itself,
since it lies over the tab it was dragged out of; only at localhost or an
https address, as the public page's is). Then it goes over to the monitor that
holds most of it, in one jump, cut down to fit that one; its size comes back
where there is room (``KEPT``). With that word or without, Chrome fits a
window that a script moves or resizes wholly on one monitor: one that its
title bar and edges have spread over several would be cut down, so neither the
drag nor the zoom touches it. On a screen at 125 % each ``moveTo`` makes the
window a pixel or two larger, so its size is asked for again after each, and a
size asked for comes some four pixels larger (``SLACK_PX``). Firefox and
Safari have no such permission: there the note names the title bar.

``JS`` holds one function, called by the page's sidebar script
(``web._SIDEBAR_JS``) and doing its work once a visit. What it keeps, sizes
alone, is in the tab's own ``sessionStorage``, gone with the tab.
"""

from __future__ import annotations

import json

from . import hover
from .options import ADDRESS_KEY

MIN_DRAG_PX = 8  # a right drag this long moves a window that the page opened
OPENS_AT_PX = 40  # a right drag this long opens the window: a shorter one is more likely a slip of the hand on a click
SHARE = 0.75  # the new window's size, of the browser's
LEAST_PX = (480, 360)  # no smaller, by the browser's zoom
ZOOM_WAIT_MS = 2000  # a change of the page's scale within this of Ctrl and the wheel is the browser's zoom; else the window went to another monitor
SLACK_PX = 8  # a size this near the one asked for is that one, not an edge dragged; at 2, zooming in and out again left the window larger
NOTE_MS = 10000
ASK_MS = 20000  # the note with a button or a link
OPENED = "This chart has a window of its own now, which a right drag off the axes moves. The tab stays: a page can't close it."
ASKS = "The browser keeps this window on its monitor until you let the page manage windows on all your displays. The title bar takes it anywhere."
ASK_WORDS = "Ask the browser"
CROSSES = "A right drag now takes the window on to your other monitors."
HELD = "The browser keeps this window on its monitor. Its title bar takes it to another."
NOT_HERE = "At this address the browser keeps the window on its monitor: only at localhost, or an https address, does it let a page do more. Its title bar takes it to another."
SPREAD = "This window is larger than its monitor, and a right drag would have the browser cut it down to fit. Its title bar moves it as it is; made smaller by its edges, it goes with a right drag again."
NOT_OPENED = "The browser kept the window from opening: press the right button and drag again, or allow pop-ups for this address."

JS = """
function letWindowMove() {
  if (window.ratesplotWindowMoves) return;
  window.ratesplotWindowMoves = true;
  const MIN_DRAG = __MIN_DRAG__, OPENS_AT = __OPENS_AT__, SHARE = __SHARE__, LEAST = __LEAST__, SLACK = __SLACK__, ZOOM_WAIT_MS = __ZOOM_WAIT_MS__, KEPT = "ratesplotWindowSize", ROOM = "ratesplotChartRoom", ARRIVED = "ratesplotArrived";
  const root = document.documentElement;
  // The page round this one where there is one of the same site, as on Streamlit Community Cloud: the browser's window, its address and its leave are that one's.
  const host = (() => {
    try {
      return window.top.location.href && window.top;
    } catch (error) {
      return window;  // another site's page holds this one
    }
  })();
  // What outlasts a reload, in the tab's own storage, or a window's this one opened; a browser that keeps nothing for the page goes without.
  const kept = (name) => {
    try {
      return JSON.parse(sessionStorage.getItem(name) || "null");
    } catch (error) {
      return null;
    }
  };
  const keep = (name, value, target = window) => {
    try {
      if (value === null) target.sessionStorage.removeItem(name);
      else target.sessionStorage.setItem(name, JSON.stringify(value));
    } catch (error) {}
  };
  const ownWindow = () => !host.toolbar.visible;  // one that a page opened has no tabs and no address to type in
  const near = (a, b) => Math.abs(a.width - b.width) <= SLACK && Math.abs(a.height - b.height) <= SLACK;
  const sizeOf = (target) => ({ width: target.outerWidth, height: target.outerHeight });
  let drag = null, dragged = false;

  // Larger than its monitor: it was spread over several by its title bar and edges. A script's least move or size would cut it down.
  const spread = () => host.outerWidth > screen.availWidth + SLACK || host.outerHeight > screen.availHeight + SLACK;
  // The pointer beyond the window's own monitor, the taskbar's strip allowed for at any side. ``isExtended`` is there only at localhost or an https address.
  const past = (target, event) => {
    if (target.screen.isExtended === false) return false;  // one monitor
    const { availLeft, availTop, availWidth, availHeight, width, height } = target.screen;
    return event.screenX < availLeft - (width - availWidth) || event.screenX >= availLeft + width || event.screenY < availTop - (height - availHeight) || event.screenY >= availTop + height;
  };
  // A window cut down to fit a smaller monitor gets its size back in a later drag too: both are kept in its own storage, which a reload leaves.
  const fullSize = () => {
    const size = kept(KEPT);
    return size !== null && near(size.fitted, sizeOf(host)) ? size.full : sizeOf(host);
  };
  const keepSize = ({ target, width, height }) => {
    const full = { width, height }, fitted = sizeOf(target);
    keep(KEPT, near(full, fitted) ? null : { full, fitted }, target);
  };

  // The chart in this tab, in a window of its own, the pointer at the same part of it as of the browser's.
  const openWindow = (event) => {
    const address = new URL(host.location.href);
    if (!address.searchParams.has(__ADDRESS_KEY__)) address.searchParams.set(__ADDRESS_KEY__, "");  // the defaults, not the settings this browser keeps
    const width = Math.round(host.outerWidth * SHARE), height = Math.round(host.outerHeight * SHARE);
    const left = Math.round(event.screenX - (event.screenX - host.screenX) * SHARE), top = Math.round(event.screenY - (event.screenY - host.screenY) * SHARE);
    const opened = window.open(address.href, "_blank", `popup,width=${width},height=${height},left=${left},top=${top}`);
    return opened ? { target: opened, left, top, width, height, x: event.screenX, y: event.screenY } : null;
  };
  const follow = (event) => {
    const { target, left, top, width, height, x, y } = drag.moving;
    drag.moving.asked = { left: left + event.screenX - x, top: top + event.screenY - y };
    try {
      target.moveTo(drag.moving.asked.left, drag.moving.asked.top);
      if (target.outerWidth !== width || target.outerHeight !== height) target.resizeTo(width, height);  // see above: it grows as it is moved
    } catch (error) {
      drag = null;  // closed meanwhile
    }
  };
  const say = (text, event, ask = null) => {
    document.querySelectorAll(".ratesplot-window-note").forEach((each) => each.remove());
    const note = document.createElement("div");
    note.className = "ratesplot-window-note";
    note.textContent = text;
    note.style.cssText = "position:fixed;z-index:1000000;max-width:340px;padding:6px 10px;border:1.5px solid #888888;border-radius:4px;font:14px sans-serif;background:__FACE__;color:__TEXT__;box-shadow:0 1px 4px rgba(0,0,0,0.25)";
    if (ask !== null) {
      const button = document.createElement("button");
      button.textContent = __ASK_WORDS__;
      button.style.cssText = "display:block;margin-top:6px;font:inherit;cursor:pointer";
      button.onclick = () => ask(event);
      note.appendChild(button);
    }
    document.body.appendChild(note);
    note.style.left = Math.max(Math.min(event.clientX + 12, window.innerWidth - note.offsetWidth - 8), 8) + "px";
    note.style.top = Math.max(Math.min(event.clientY + 12, window.innerHeight - note.offsetHeight - 8), 8) + "px";
    setTimeout(() => note.remove(), ask === null ? __NOTE_MS__ : __ASK_MS__);
  };
  // Short of where the drag asked for it: the monitor's edge stopped it, the pointer still on that monitor. Its place is known a moment after the last move.
  const short = async ({ target, asked }) => {
    if (target.screen.isExtended === false || !asked) return false;  // one monitor
    await new Promise((resolve) => setTimeout(resolve, 200));
    return !target.closed && Math.hypot(target.screenX - asked.left, target.screenY - asked.top) > SLACK;
  };
  // After a drag that the monitor's edge stopped: whether the browser would let the window over, asked for by a press of the note's button, as it must be.
  // ``beyond``: the pointer went past the edge; else only the question is worth a note.
  const heldBack = async (event, beyond) => {
    let state = "unknown";
    try {
      state = (await host.navigator.permissions.query({ name: "window-management" })).state;
    } catch (error) { /* a browser without it, or an address it isn't given at */ }
    if (state === "granted" || (!beyond && state !== "prompt")) return false;
    if (!host.isSecureContext) say(__NOT_HERE__, event);
    else if (state !== "prompt" || !host.getScreenDetails) say(__HELD__, event);
    else say(__ASKS__, event, (at) => host.getScreenDetails().then(() => say(__CROSSES__, at), () => say(__HELD__, at)));
    return true;
  };

  // What a window just opened has to say, told by the tab it was dragged out of, which it lies over: a note there was never seen (Terry, 2026-12-30).
  // Not loaded yet, it finds it in its own storage.
  host.ratesplotArrived = async ({ x, y, beyond, short }) => {
    const at = { clientX: x - host.screenX, clientY: y - host.screenY - (host.outerHeight - host.innerHeight) };
    if ((beyond || short) && await heldBack(at, beyond)) return;
    say(__OPENED__, at);
  };
  const told = kept(ARRIVED);
  if (told !== null) {
    keep(ARRIVED, null);
    host.ratesplotArrived(told);
  }

  window.addEventListener("pointerdown", (event) => {
    dragged = false;
    if (event.defaultPrevented || event.pointerType !== "mouse" || drag !== null) return;  // over the axes the drag is the chart's
    const pressed = event.composedPath()[0];
    const picture = pressed instanceof Element && pressed.matches(".chart img");
    if (event.button !== 2 && !(event.button === 1 && picture)) return;  // a middle drag elsewhere is the browser's scrolling
    if (event.button === 1) event.preventDefault();
    drag = { x: event.screenX, y: event.screenY, id: event.pointerId, moving: null };
  });
  window.addEventListener("pointermove", (event) => {
    if (drag === null || event.pointerId !== drag.id) return;
    if (event.buttons === 0) {  // let go where the page didn't hear it
      drag = null;
      return;
    }
    const far = Math.hypot(event.screenX - drag.x, event.screenY - drag.y);
    if (drag.moving === null) {
      if (far < (ownWindow() ? MIN_DRAG : OPENS_AT)) return;
      dragged = true;
      if (ownWindow() && spread()) {
        say(__SPREAD__, event);
        drag = null;
        return;
      }
      drag.moving = ownWindow()
        ? { target: host, left: host.screenX, top: host.screenY, ...fullSize(), x: drag.x, y: drag.y }
        : openWindow(event);
      if (drag.moving === null) {
        say(__NOT_OPENED__, event);
        drag = null;
        return;
      }
      drag.opened = drag.moving.target !== host;
      root.setPointerCapture(drag.id);  // the drag goes on past the window's edge
      root.style.cursor = "move";
    }
    follow(event);
  });
  const ended = async (event) => {
    if (drag === null || event.pointerId !== drag.id) return;
    const { moving, opened } = drag;
    drag = null;
    root.style.cursor = "";
    if (moving === null || moving.target.closed) return;
    keepSize(moving);
    const beyond = past(moving.target, event), stopped = beyond || await short(moving);
    if (moving.target.closed) return;
    if (!opened) {
      if (stopped) await heldBack(event, beyond);
      return;
    }
    const what = { x: event.screenX, y: event.screenY, beyond, short: stopped };
    if (moving.target.ratesplotArrived) moving.target.ratesplotArrived(what);
    else keep(ARRIVED, what, moving.target);
  };
  window.addEventListener("pointerup", ended);
  window.addEventListener("pointercancel", ended);
  window.addEventListener("contextmenu", (event) => {  // on Windows it comes after the button is let go: a drag brings no menu
    if (dragged) event.preventDefault();
    dragged = false;
  }, true);

  // The browser's zoom in a window of its own: the window by as much. ``usual`` is its size at a scale of 1, so that
  // what the screen or LEAST cut off comes back as the zoom does.
  let asked = null, scale = window.devicePixelRatio, usual = null, set = null;
  window.addEventListener("wheel", (event) => {
    if (event.ctrlKey && !event.defaultPrevented) asked = { at: performance.now(), x: event.screenX, y: event.screenY };
  }, { passive: true });
  window.addEventListener("keydown", (event) => {
    if ((event.ctrlKey || event.metaKey) && ["+", "=", "-", "0"].includes(event.key)) asked = { at: performance.now(), x: null, y: null };
  }, true);
  // The room the chart is fitted to (``web._CHART_CSS``): its column's width, in the page's own pixels. A zoom leaves it alone, so
  // the chart changes with all the rest; any other change of the window's size fits the chart anew. The column is measured, not worked out from the window:
  // Streamlit narrows its margins, and lays the sidebar over it, on a page few pixels wide. Kept in the tab's storage for a reload.
  const column = document.querySelector('[data-testid="stMainBlockContainer"]');
  const across = () => {
    const style = getComputedStyle(column);
    return column.clientWidth - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight);
  };
  const windowNow = () => ({ width: window.innerWidth, height: window.innerHeight });
  const same = (a, b) => a.width === b.width && a.height === b.height;
  let seen = windowNow(), more = 0, room = { width: across() }, zoomedAt = -ZOOM_WAIT_MS;
  const keepRoom = () => keep(ROOM, { more, at: seen, scale });  // what the zoom took from it: the column may come back another width
  const fitTo = () => {
    more = room.width - across();
    root.style.setProperty("--ratesplot-more-width", more + "px");
    keepRoom();
  };
  const last = kept(ROOM);
  if (last !== null && last.scale === scale && same(last.at, seen)) room.width += last.more;
  fitTo();
  new ResizeObserver(() => {
    if (window.devicePixelRatio !== scale || !same(windowNow(), seen)) return;  // the window's own change is to be told yet, below
    if (performance.now() - zoomedAt < ZOOM_WAIT_MS) {  // the page still settling after a zoom
      fitTo();
      return;
    }
    room.width = across() + more;  // the sidebar's edge dragged: the chart goes with its column
    keepRoom();
  }).observe(column);
  const fitAnew = () => {
    usual = null;
    room = { width: across() };
    zoomedAt = -ZOOM_WAIT_MS;
    fitTo();
  };
  const alike = (one, other) => Math.abs(one - other) <= 0.03 * other;
  // Zoom or size? A page in a frame can hear of a zoom in two halves, its scale and its width, in either order, and a window goes on changing for a
  // while after a script has sized it. So what is judged is the whole change since the window was last still, ``start``.
  let start = null, setAt = -ZOOM_WAIT_MS, still = null;
  window.addEventListener("resize", () => {
    const at = performance.now(), now = window.devicePixelRatio, before = scale, was = seen;
    scale = now;
    seen = windowNow();
    const fromHere = () => ({ at, width: was.width, scale: before, room: room.width, usual });
    if (start === null || at - start.at > ZOOM_WAIT_MS) start = fromHere();
    start.at = at;
    if (at - setAt < ZOOM_WAIT_MS && now === before) {  // sized by this script; an edge dragged so soon after is seen once it is still
      start = null;  // still again, but for this: the next zoom is judged from here
      fitTo();
      clearTimeout(still);
      still = setTimeout(() => {
        if (!near(sizeOf(host), set)) fitAnew();
      }, ZOOM_WAIT_MS);
      return;
    }
    // A zoom leaves the window as many of the screen's own dots; another monitor's scale, or the first half of a zoom, as many pixels.
    const isWhole = () => alike(seen.width * now, start.width * start.scale);
    const isZoom = () => now === start.scale
      ? now !== before && isWhole()  // back again already
      : isWhole() || alike(seen.width, start.width) || at - setAt < ZOOM_WAIT_MS;
    if (now !== before && !isZoom()) start = fromHere();  // an edge dragged, and a zoom at once after it
    const whole = isWhole(), zoomed = isZoom();
    if (!zoomed) {
      if (now !== before || !same(was, seen)) fitAnew();  // of another size
      return;
    }
    room.width = start.room;
    if (usual === null) usual = start.usual;  // its width told first, a zoom was taken for an edge dragged
    zoomedAt = at;
    fitTo();
    if (whole) start = null;
    if (now === before || !ownWindow()) return;
    if (asked === null || performance.now() - asked.at > ZOOM_WAIT_MS) {  // another monitor's scale, not a zoom
      usual = null;
      return;
    }
    if (spread()) {  // the browser's zoom alone
      usual = null;
      return;
    }
    if (usual === null) {
      const bar = host.outerHeight - was.height * host.outerWidth / was.width;  // the title's and the address's, which the browser's zoom leaves alone
      usual = { width: host.outerWidth / before, height: (host.outerHeight - bar) / before, bar };
    }
    const width = Math.round(Math.min(Math.max(usual.width * now, LEAST[0]), screen.availWidth));
    const height = Math.round(Math.min(Math.max(usual.height * now + usual.bar, LEAST[1]), screen.availHeight));
    const x = asked.x ?? host.screenX + host.outerWidth / 2, y = asked.y ?? host.screenY + host.outerHeight / 2;
    const left = Math.round(x - (x - host.screenX) * width / host.outerWidth), top = Math.round(y - (y - host.screenY) * height / host.outerHeight);
    set = { width, height };
    setAt = at;
    clearTimeout(still);  // the last zoom's: run out before the window has this size, it would take that for an edge dragged
    host.resizeTo(width, height);
    host.moveTo(left, top);
  });
}
""".replace("__MIN_DRAG__", str(MIN_DRAG_PX)).replace("__OPENS_AT__", str(OPENS_AT_PX)).replace("__ADDRESS_KEY__", json.dumps(ADDRESS_KEY)).replace("__SHARE__", str(SHARE)).replace(
    "__LEAST__", json.dumps(LEAST_PX)).replace("__SLACK__", str(SLACK_PX)).replace("__ZOOM_WAIT_MS__", str(ZOOM_WAIT_MS)).replace("__NOTE_MS__", str(NOTE_MS)).replace(
    "__ASK_MS__", str(ASK_MS)).replace("__ASKS__", json.dumps(ASKS)).replace("__ASK_WORDS__", json.dumps(ASK_WORDS)).replace("__CROSSES__", json.dumps(CROSSES)).replace(
    "__HELD__", json.dumps(HELD)).replace("__NOT_HERE__", json.dumps(NOT_HERE)).replace("__SPREAD__", json.dumps(SPREAD)).replace("__NOT_OPENED__", json.dumps(NOT_OPENED)).replace("__OPENED__", json.dumps(OPENED)).replace("__FACE__", hover.BOX_FACE).replace("__TEXT__", hover.BOX_TEXT)

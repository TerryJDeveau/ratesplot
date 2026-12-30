"""The whole window larger or smaller by Ctrl and the wheel, and moved by a right or middle drag, anywhere but over a chart's axes (batch 59.1; Terry, 2026-12-28).

NG_Analysis's ``window_zoom`` of its version 2.55 (its f2b3f03), where the
gestures were built first, with what differs here: fonts of the program's own
(``fonts``), a chart shown at "Actual size", a tab's controls made when it is
first shown (``adopt``), and the factor's place among the remembered settings.

As a browser's zoom does, everything in the window grows or shrinks by one
factor, and the window's frame with it, kept about the pointer so that it
stays over the same part from notch to notch: "easier to see for people with
difficult vision", and "actually shrinking the window frame (proportionately
in x and y) in the process, stopping when the minimum window size has been
reached". What the factor multiplies:

- the type: Tk's named fonts, which every widget without a font of its own
  uses, and the program's own. A widget, a text's tag or a style with a font
  written out is given a named one of the same look the first time the factor
  changes (``_named_font``), so nothing is touched in a window never zoomed;
- the pixels fixed in the program: the widths texts wrap at, the canvases
  that ask for a size;
- the size of each of the program's windows: the one under the pointer about
  it, the rest about their corners.

Its ends: smaller, ``LEAST_PX``; larger, ``ZOOMS``' second times its usual
size or ``GREATEST_PX`` a side, past the monitors' edges if need be (Windows
takes no window of more than 32,767 pixels, and a chart's picture that size
would take gigabytes). The charts aren't touched here: ``gui`` shows each in
its canvas. Ctrl and 0 go back to the usual size, as a browser's do. The
boxes of tick boxes and the spaces between things keep their size: Windows
draws the one, and the other is lost in the type's.

``WindowZoom.press``, ``motion`` and ``release`` move a window as its title
bar does, which may be off the screen's edge.

What is built while the factor isn't 1 is written as if it were, its fonts
and pixels the usual ones, and ends with ``adopt(window)``; ``px`` gives its
size, and ``usual_font`` one of Tk's fonts as it is at the factor 1. Under a
root with no ``WindowZoom`` (a window opened by itself, a check's) they
change nothing.
"""

from __future__ import annotations

import math
import re
import tkinter as tk
from collections.abc import Callable, Iterable, Iterator
from tkinter import font as tkfont
from tkinter import ttk

ZOOMS = (0.05, 4.0)  # how small and how large everything in the window may be made
NOTCH = 1.1  # the factor of a notch of the wheel
PAUSE_MS = 120  # the notches are collected, and applied once the wheel has been still this long: Tk takes half a second to lay a window of 400 widgets out again
GREATEST_PX = 16000  # the longest side
LEAST_PX = (640, 480)  # the smallest window, inside its frame
MOVED_PX = 4  # a press with less movement than this moves nothing
_BY_WHEEL = ("Text", "Entry", "TEntry", "TCombobox", "TSpinbox", "Spinbox", "Listbox", "TNotebook", "Scrollbar", "TScrollbar", "TScale", "Scale", "Panedwindow")
_MIDDLE = ("<Button-2>", "<B2-Motion>", "<ButtonRelease-2>", "<<PasteSelection>>")  # the last is what a field does as the button is let go, unless it has scrolled

STATE_KEY = "window_factor"  # among the remembered settings; their "zoom" is the preview's
_GEOMETRY = re.compile(r"(\d+)x(\d+)[+]")

Place = tuple[int, int, int, int]  # a window's inside width and height, and its frame's outer left and top, as Tk's geometry has them


def about(place: Place, frame: tuple[int, int], point: tuple[int, int], ratio: float) -> Place:
    """A window's ``place`` after its inside is scaled by ``ratio`` with what is under ``point`` (on the screen) staying there. ``frame``: its frame's
    width at the left and its title bar's height."""
    width, height, x, y = place
    left, top = x + frame[0], y + frame[1]
    return (round(width * ratio), round(height * ratio), round(point[0] - (point[0] - left) * ratio) - frame[0], round(point[1] - (point[1] - top) * ratio) - frame[1])


def held(factor: float, wanted: float, size: tuple[int, int]) -> float:
    """The factor to go to from ``factor`` when ``wanted``, within its ends for a window ``size`` inside now."""
    width, height = size
    if factor != 1.0 and abs(math.log(wanted)) < abs(math.log(factor)) and abs(math.log(wanted)) < math.log(NOTCH) / 2:
        wanted = 1.0  # within half a notch on the way back: the usual size exactly, wherever the turn began
    most = min(ZOOMS[1], factor * GREATEST_PX / width, factor * GREATEST_PX / height)
    least = min(factor, max(ZOOMS[0], factor * LEAST_PX[0] / width, factor * LEAST_PX[1] / height))  # one smaller already isn't made larger by it
    return min(max(wanted, least), max(most, factor))


def kept_factor(state: dict, geometry: str | None) -> float:
    """The factor remembered in ``state``, for a window opened at ``geometry``, the size and place remembered; 1 for one that isn't. Smaller where the
    window had to be, to fit another monitor (``gui._moved_onto_a_monitor``), but not under 1 for that."""
    saved, was, now = state.get(STATE_KEY), _GEOMETRY.match(str(state.get("geometry", ""))), _GEOMETRY.match(geometry or "")
    if isinstance(saved, bool) or not isinstance(saved, (int, float)) or not ZOOMS[0] <= saved <= ZOOMS[1] or not was or not int(was[1]) or not now:
        return 1.0
    return float(saved) if saved <= 1.0 else max(1.0, saved * min(1.0, int(now[1]) / int(was[1])))


def said(factor: float) -> str:
    """The factor in words, for the status line."""
    return f"Everything in the window at {factor:.0%} of its usual size."


def _of(widget: tk.Misc) -> WindowZoom | None:
    """The zoom of the program ``widget`` is in, if it has one."""
    return getattr(widget.nametowidget("."), "window_zoom", None)


def factor_of(widget: tk.Misc) -> float:
    """The factor now of the program ``widget`` is in."""
    zoom = _of(widget)
    return 1.0 if zoom is None else zoom.factor


def px(widget: tk.Misc, pixels: int) -> int:
    """Pixels of the program's own at the factor now: a window's size as it opens."""
    return round(pixels * factor_of(widget))


def usual_font(widget: tk.Misc, name: str) -> dict:
    """One of Tk's named fonts as it is at the factor 1, for a font written after it ("two points larger")."""
    zoom, font = _of(widget), tkfont.nametofont(name, root=widget).actual()
    return font if zoom is None or name not in zoom.fonts else {**font, "size": zoom.fonts[name][0]}


def adopt(window: tk.Misc, pixels: bool = True) -> None:
    """Put what is in a window, or a part of one, just built at the factor now; not ``pixels``: its fonts alone, its widths being measured ones already."""
    zoom = _of(window)
    if zoom is not None:
        zoom.adopt(window, pixels)


class WindowZoom:
    """The factor of a program's windows, all under one ``root``. ``charts``: gives the canvases left alone, whose own handlers decide (``press`` and
    ``turned`` are called by them for what is outside the axes). ``changed``: called once a change is made, with the ratio to the factor before.
    ``fonts``: the names of the program's own named fonts, scaled with Tk's."""

    def __init__(
        self, root: tk.Tk, charts: Callable[[], Iterable[tk.Canvas]] = list, changed: Callable[[float], None] = lambda _ratio: None, fonts: Iterable[str] = (),
    ) -> None:
        self.root, self.charts, self.changed = root, charts, changed
        self._program_fonts = frozenset(fonts)
        root.window_zoom = self  # for the windows opened later (``_of``)
        self.factor = self._was = 1.0  # now, and before the change under way
        self._scaling = float(root.tk.call("tk", "scaling"))  # pixels a point
        self.fonts: dict[str, tuple[int, float]] = {}  # each named font's own size and its height in pixels at the factor 1
        self._given: dict[str, str] = {}  # the named font made for a font written out
        self._own: list[tkfont.Font] = []  # kept, or Tk forgets them
        self._pixels: dict[tuple[str, str], tuple[float, int]] = {}  # a widget's option: its pixels at the factor 1, and as last set here
        self._notches, self._after, self._at = 0.0, None, None
        self._drag: dict | None = None
        root.maxsize(2 * GREATEST_PX, 2 * GREATEST_PX)  # Tk's own is about the screens' size
        self._bind()

    # -- the wheel ----------------------------------------------------------------------------------

    def _bind(self) -> None:
        for name in _BY_WHEEL:
            for sequence in self.root.bind_class(name):
                if sequence == "<MouseWheel>":  # or a list under the pointer would take Ctrl and the wheel for its own
                    self.root.bind_class(name, "<Control-MouseWheel>", lambda _event: None)
                if sequence in _MIDDLE:  # a text field's own scrolling by a middle drag, and the handle's between two panes
                    self.root.unbind_class(name, sequence)
        self.root.bind_all("<Control-MouseWheel>", lambda event: None if self._is_chart(event.widget) else self.turned(event))
        self.root.bind_all("<Control-Key-0>", lambda _event: self.to(1.0))
        for button in (2, 3):
            self.root.bind_all(f"<ButtonPress-{button}>", lambda event: None if self._is_chart(event.widget) else self.press(event))
            self.root.bind_all(f"<B{button}-Motion>", lambda event: None if self._is_chart(event.widget) else self.motion(event))
            self.root.bind_all(f"<ButtonRelease-{button}>", lambda event: None if self._is_chart(event.widget) else self.release(event))

    def _is_chart(self, widget: object) -> bool:
        return any(widget is canvas for canvas in self.charts())

    def _window_of(self, widget: object) -> tk.Tk | tk.Toplevel | None:
        """The window a widget is in; None for a tip or a list's drop-down, which have no frame, and for a widget Tk alone knows."""
        if not isinstance(widget, tk.Misc):
            return None
        window = widget.winfo_toplevel()
        return None if window.wm_overrideredirect() else window

    def turned(self, event: tk.Event) -> None:
        """A notch of Ctrl and the wheel outside the axes: applied, with those before it, once the wheel pauses."""
        window = self._window_of(event.widget)
        if window is None:
            return
        self._notches += event.delta / 120.0  # positive away from the person: larger, as a browser's
        self._at = (window, (event.x_root, event.y_root))
        self.cancel(keep=True)
        self._after = self.root.after(PAUSE_MS, self._apply_turn)

    def cancel(self, keep: bool = False) -> None:
        """Take the timer away; the notches collected too, unless ``keep``."""
        if self._after is not None:
            self.root.after_cancel(self._after)
        self._after = None
        if not keep:
            self._notches = 0.0

    def _apply_turn(self) -> None:
        notches, self._notches, self._after = self._notches, 0.0, None
        window, point = self._at
        if window.winfo_exists():
            self.to(self.factor * NOTCH ** notches, window, point)

    def to(self, wanted: float, window: tk.Tk | tk.Toplevel | None = None, point: tuple[int, int] | None = None) -> None:
        """Go to the factor ``wanted``, or as near as its ends let it: ``window`` (the first, unless given) about ``point`` of the screen, or its corner."""
        window = window or self.root
        factor = held(self.factor, wanted, (self.root.winfo_width(), self.root.winfo_height()))
        ratio = factor / self.factor
        if abs(ratio - 1.0) < 1e-6:
            return
        self._made_normal(self.root)  # not before: a maximized window stays so where nothing changes
        self._made_normal(window)
        for each in self._windows():
            place, frame = self._place(each)
            corner = (place[2] + frame[0], place[3] + frame[1])
            width, height, x, y = about(place, frame, point if point is not None and each is window else corner, ratio)
            each.geometry(f"+{x}+{y}" if not any(each.resizable()) else f"{width}x{height}+{x}+{y}")  # one of a fixed size asks for its own
        self.contents(factor)
        self.changed(ratio)

    def contents(self, factor: float) -> None:
        """Put what is in the windows at ``factor``, their sizes left as they are: at the start, for a window remembered at its size."""
        self._was, self.factor = self.factor, factor
        widgets = list(self._widgets(self.root))
        self._name_fonts(widgets)
        for name in tkfont.names(self.root):
            if name.startswith("Tk") or name in self._program_fonts or name in self._given.values():
                self._scale_font(name)
        for widget in widgets:
            self._scale_pixels(widget)

    def adopt(self, window: tk.Misc, pixels: bool = True) -> None:
        """Put what is in a window just built, its fonts and pixels written as at the factor 1, at the factor; not ``pixels``: the fonts alone."""
        if self.factor != 1.0:
            widgets = list(self._widgets(window))
            self._name_fonts(widgets)
            for widget in widgets if pixels else ():
                self._scale_pixels(widget, new=True)

    # -- what is scaled -----------------------------------------------------------------------------

    def _windows(self) -> list[tk.Tk | tk.Toplevel]:
        return [self.root, *(each for each in self._widgets(self.root) if isinstance(each, tk.Toplevel) and not each.wm_overrideredirect() and each.winfo_ismapped())]

    @staticmethod
    def _widgets(top: tk.Misc) -> Iterator[tk.Misc]:
        stack = [top]
        while stack:
            widget = stack.pop()
            yield widget
            stack.extend(widget.winfo_children())

    @staticmethod
    def _place(window: tk.Tk | tk.Toplevel) -> tuple[Place, tuple[int, int]]:
        x, y = window.winfo_x(), window.winfo_y()
        return (window.winfo_width(), window.winfo_height(), x, y), (window.winfo_rootx() - x, window.winfo_rooty() - y)

    def _made_normal(self, window: tk.Tk | tk.Toplevel) -> None:
        """A maximized window as a plain one of the size and place it has."""
        if window.state() != "zoomed":
            return
        width, height, left, top = window.winfo_width(), window.winfo_height(), window.winfo_rootx(), window.winfo_rooty()
        window.state("normal")
        window.update_idletasks()
        _place, frame = self._place(window)
        window.geometry(f"{width}x{height}+{left - frame[0]}+{top - frame[1]}")
        window.update_idletasks()

    def _scale_font(self, name: str) -> None:
        font = tkfont.nametofont(name, root=self.root)
        if name not in self.fonts:  # Tk's own at the first change, one named here as it is made: as written, so at the factor 1
            size = int(font.cget("size"))
            self.fonts[name] = (size, float(-size) if size < 0 else size * self._scaling)
        size, height = self.fonts[name]
        font.configure(size=size if self.factor == 1.0 else -max(1, round(height * self.factor)))  # in pixels, for finer steps than points have

    def _named_font(self, written: str) -> str:
        """The named font for one written out ("{Segoe UI} 12 bold"), made the first time, at the factor."""
        if written not in self._given:
            font = tkfont.Font(self.root, font=written)
            self._own.append(font)
            self._given[written] = font.name
            self._scale_font(font.name)
        return self._given[written]

    def _name_fonts(self, widgets: list[tk.Misc]) -> None:
        """Give each widget, text's tag and style with a font written out the named one of the same look."""
        names, style, styles = set(tkfont.names(self.root)), ttk.Style(self.root), set()
        for widget in widgets:
            try:
                written = str(widget.cget("font"))
            except tk.TclError:  # it has none: most of ttk's, whose style has it
                written = ""
            if written and written not in names and written not in self._given.values():
                widget.configure(font=self._named_font(written))
            if isinstance(widget, tk.Text):
                for tag in widget.tag_names():
                    written = str(widget.tag_cget(tag, "font"))
                    if written and written not in names and written not in self._given.values():
                        widget.tag_configure(tag, font=self._named_font(written))
            elif isinstance(widget, ttk.Widget):
                styles.add(str(widget.cget("style")))
        for name in styles - {""}:
            written = str(style.lookup(name, "font"))
            if written and written not in names and written not in self._given.values():
                style.configure(name, font=self._named_font(written))

    def _scale_pixels(self, widget: tk.Misc, new: bool = False) -> None:
        if isinstance(widget, ttk.Entry):  # and the lists: Tk centres a field's text anew only when an option is set
            widget.configure(font=widget.cget("font"))
        if isinstance(widget, (tk.Label, ttk.Label)):
            self._option(widget, "wraplength", lambda: widget.cget("wraplength"), lambda pixels: widget.configure(wraplength=pixels), new)
        elif isinstance(widget, tk.Canvas) and not self._is_chart(widget):
            for side in ("width", "height"):
                self._option(widget, side, lambda s=side: widget.cget(s), lambda pixels, s=side: widget.configure({s: pixels}), new)

    def _option(self, widget: tk.Misc, option: str, read: Callable[[], object], write: Callable[[int], object], new: bool) -> None:
        """Scale one option of pixels: from what it is at the factor 1, or, where the program has set it since, from that."""
        now = round(widget.winfo_fpixels(str(read()) or "0"))  # a canvas's own height is "7c"
        if now <= 0:
            return
        base, last = self._pixels.get((str(widget), option), (0.0, -1))
        if now != last:
            base = float(now) if new else now / self._was
        pixels = max(1, round(base * self.factor))
        write(pixels)
        self._pixels[(str(widget), option)] = (base, pixels)

    # -- the drag -----------------------------------------------------------------------------------

    def press(self, event: tk.Event) -> None:
        """A right or middle button pressed outside the axes: the window's place, to move it from."""
        window = self._window_of(event.widget)
        self._drag = None if window is None else {"window": window, "from": (event.x_root, event.y_root), "place": (window.winfo_x(), window.winfo_y()), "moving": False}

    @property
    def dragging(self) -> bool:
        """Whether a button pressed outside the axes is still down."""
        return self._drag is not None

    def motion(self, event: tk.Event) -> None:
        """The window goes where the pointer does, by its place on the screen: the window's own coordinates move with it."""
        drag = self._drag
        if drag is None:
            return
        across, down = event.x_root - drag["from"][0], event.y_root - drag["from"][1]
        if not drag["moving"]:
            if max(abs(across), abs(down)) < MOVED_PX:
                return
            drag["moving"] = True
            if drag["window"].state() == "zoomed":
                self._pulled_down(drag)
        drag["window"].geometry(f"+{drag['place'][0] + across}+{drag['place'][1] + down}")

    def _pulled_down(self, drag: dict) -> None:
        """A maximized window dragged is made normal, at the size it had before, the pointer as far across and down it as it was: as by its title bar."""
        window, (x, y) = drag["window"], drag["from"]
        across = (x - window.winfo_rootx()) / max(1, window.winfo_width())
        down = (y - window.winfo_rooty()) / max(1, window.winfo_height())
        window.state("normal")
        window.update_idletasks()
        (width, height, _x, _y), frame = self._place(window)
        drag["place"] = (round(x - across * width) - frame[0], round(y - down * height) - frame[1])

    def release(self, _event: tk.Event) -> bool:
        """The button let go; whether the window was moved."""
        drag, self._drag = self._drag, None
        return drag is not None and drag["moving"]

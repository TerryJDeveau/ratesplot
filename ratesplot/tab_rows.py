"""The window's tabs in rows (56.4; Terry, 2026-12-28).

``ttk.Notebook`` lays its tabs out in one row only and squeezes them where
they ask for more than its width. So the window's notebook holds the charts'
pages and takes the keys, its own tabs hidden by its style, and ``TabRows``
above it draws them, each with its name whole, in as many rows as they need.
Which tab goes on which row is ``tab_rows``, which knows no Tk; the page's
tabs follow the same rule in its own script (``web._TAB_ROWS_JS``).
"""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable, Iterable, Mapping
from tkinter import font as tkfont
from tkinter import ttk

from .config import COMMODITY_KEYS, COMPARE_KEY, PRICED_KEYS, PRIVATE_KEYS
from .frontend import SELECTED_EDGE, SELECTED_GROUND, SHARED_ROW_SHARE

# The notebook's style, whose tabs take no room, and a drawn tab's.
NOTEBOOK_STYLE = "Chart.TNotebook"
TAB_STYLE = "Chart.Tab"
TAB_HOVER = "#e5f3ff"  # a tab under the pointer, lighter than the one in front
# The room at each side of a tab's name.
_TAB_PADDING_PX = 6
# The tab in front is this much larger on three sides, as ttk's own is, and the rows keep this much clear around them.
_FRONT_LARGER_PX = 1
_ROWS_MARGIN_PX = 2


def _filled(keys: Iterable[str], widths: Mapping[str, int], room: int) -> list[list[str]]:
    """``keys`` in rows, each filled before the next is begun; a tab wider than ``room`` has a row to itself."""
    rows: list[list[str]] = []
    left = 0
    for key in keys:
        if not rows or widths[key] > left:
            rows.append([])
            left = room
        rows[-1].append(key)
        left -= widths[key]
    return rows


def tab_rows(widths: Mapping[str, int], room: int) -> list[list[str]]:
    """The tabs shown, in rows within ``room`` pixels. ``widths``: each tab's, by its chart's key, in the charts' order.

    Terry's rule (2026-12-28): the nations fill the first row, then the next.
    With no commodity and no share index (batch 57) shown that is all, the comparison's tab after the last
    nation's. With one, the row the nations end on is added up as it would be
    with every commodity's tab and the comparison's on it: at most half the
    room, and they go there; more, and they begin a row under it, filling as
    many as they need. With no nation shown there is nothing to part them
    from, and they fill the first row, then the next. The comparison's tab is
    the last in every case.
    """
    priced = (*PRICED_KEYS, *PRIVATE_KEYS)
    others = [key for key in widths if key in priced or key == COMPARE_KEY]
    nations = [key for key in widths if key not in others]
    rows = _filled(nations, widths, room)
    if nations and any(key in priced for key in others) and sum(widths[key] for key in (*rows[-1], *others)) > room * SHARED_ROW_SHARE:
        return rows + _filled(others, widths, room)
    return _filled([*nations, *others], widths, room)


def _make_styles(style: ttk.Style) -> None:
    """The tabs' styles: the one in front on ``SELECTED_GROUND`` edged in ``SELECTED_EDGE``, the others on the window's own ground (batch 51.2).

    NG_analysis's ``gui._tab_style``, copied (Terry, 2026-12-01, decision 198): the tab is the default theme's element,
    since the vista theme's is an image that takes no colour; made once for each Tk.
    """
    try:
        style.element_create("Chart.Notebook.tab", "from", "default")
    except tk.TclError:  # made already, for an earlier window of this Tk
        pass
    ground = style.lookup("TFrame", "background") or "#f0f0f0"
    style.layout(f"{NOTEBOOK_STYLE}.Tab", [])
    style.configure(NOTEBOOK_STYLE, tabmargins=0)
    style.layout(TAB_STYLE, [("Chart.Notebook.tab", {"sticky": "nswe", "children": [
        ("Label.padding", {"sticky": "nswe", "children": [("Label.label", {"sticky": ""})]})]})])
    style.configure(TAB_STYLE, padding=(_TAB_PADDING_PX, 2), borderwidth=1, background=ground, bordercolor="#d9d9d9", lightcolor=ground, darkcolor="#d9d9d9")
    style.map(TAB_STYLE, background=[("selected", SELECTED_GROUND), ("active", TAB_HOVER)], bordercolor=[("selected", SELECTED_EDGE)],
              lightcolor=[("selected", SELECTED_GROUND)], darkcolor=[("selected", SELECTED_EDGE)])


class TabRows(ttk.Frame):
    """The tabs of ``notebook``, made with it, drawn in rows to be put above it: the one in front as the notebook has it, those of its hidden pages left out.

    A click does what one on a notebook's own tab does, by Tk's own procedure
    for it, and a turn of the wheel goes to the notebook. A tab keeps its
    place when it comes to the front: the rows never change order.
    ``italic``: the font of a commodity's name (decision 243).
    """

    def __init__(self, parent: tk.Misc, italic: tkfont.Font) -> None:
        super().__init__(parent)
        _make_styles(ttk.Style(self))
        self.notebook = ttk.Notebook(parent, style=NOTEBOOK_STYLE)
        self._italic = italic
        self.labels: dict[str, ttk.Label] = {}  # each chart's tab, by its key
        self.rows: list[list[str]] = []  # as last laid out
        self._sizes: tuple[dict[str, int], int] = ({}, 0)  # the tabs' widths then, and their height
        self.front: str | None = None
        self._pages: dict[str, tk.Misc] = {}
        self.bind("<Configure>", lambda _event: self.lay_out())
        self.bind("<MouseWheel>", self._wheel)
        self.bind("<Control-MouseWheel>", lambda _event: None)  # everything in the window larger or smaller (``window_zoom``), no other tab
        self.notebook.bind("<<NotebookTabChanged>>", lambda _event: self.lay_out(), add="+")

    def add(self, key: str, page: tk.Misc, caption: str) -> None:
        """A tab captioned ``caption`` for the chart ``key``, whose ``page`` goes into the notebook."""
        self.notebook.add(page)
        label = ttk.Label(self, text=caption, style=TAB_STYLE, font=self._italic if key in COMMODITY_KEYS else "")
        label.bind("<Button-1>", lambda _event: self.tk.call("ttk::notebook::ActivateTab", self.notebook, page))
        label.bind("<Enter>", lambda _event: label.state(["active"]))
        label.bind("<Leave>", lambda _event: label.state(["!active"]))
        label.bind("<MouseWheel>", self._wheel)
        label.bind("<Control-MouseWheel>", lambda _event: None)
        self.labels[key], self._pages[key] = label, page

    def before_front(self, prepare: Callable[[str], None]) -> None:
        """Have ``prepare`` called with a chart's key before a click, the wheel or a key brings its tab to the front.

        Each of the three ends in Tk's own ``ttk::notebook::ActivateTab``, which
        gives the keyboard to the first control it finds under the new tab: so
        what ``prepare`` makes there must be there before it, and
        ``<<NotebookTabChanged>>`` comes after.
        """
        def entered(command: str, _operation: str) -> None:
            _procedure, notebook, tab = self.tk.splitlist(command)
            if str(notebook) == str(self.notebook):
                page = self.notebook.tabs()[self.notebook.index(tab)]
                prepare(next(key for key, each in self._pages.items() if str(each) == page))

        self.tk.call("trace", "add", "execution", "ttk::notebook::ActivateTab", "enter", self.register(entered))

    def shown(self) -> list[str]:
        """The charts whose tabs are shown, in their order."""
        return [key for key, page in self._pages.items() if str(self.notebook.tab(page, "state")) != "hidden"]

    def lay_out(self) -> None:
        """Put the tabs shown in their rows: when the width changes, a chart is shown or taken away, or another tab comes to the front."""
        width = self.winfo_width()
        if width <= 1:  # not laid out yet: its <Configure> comes
            return
        front = next((key for key, page in self._pages.items() if str(page) == self.notebook.select()), None)
        widths = {key: self.labels[key].winfo_reqwidth() for key in self.shown()}
        rows = tab_rows(widths, width - 2 * _ROWS_MARGIN_PX)
        height = max((label.winfo_reqheight() for label in self.labels.values()), default=0)
        if (rows, front, (widths, height)) == (self.rows, self.front, self._sizes):  # the sizes: everything made larger or smaller
            return
        self.rows, self.front, self._sizes = rows, front, (widths, height)
        for key, label in self.labels.items():
            if key not in widths:
                label.place_forget()
        for number, row in enumerate(rows):
            x, y = _ROWS_MARGIN_PX, _ROWS_MARGIN_PX + number * height
            for key in row:
                larger = _FRONT_LARGER_PX if key == front else 0
                self.labels[key].state(["selected" if key == front else "!selected"])
                self.labels[key].place(x=x - larger, y=y - larger, width=widths[key] + 2 * larger, height=height + larger)
                x += widths[key]
        if front in widths:
            self.labels[front].lift()
        self.configure(height=_ROWS_MARGIN_PX + len(rows) * height)

    def _wheel(self, event: tk.Event) -> None:
        self.notebook.event_generate("<MouseWheel>", delta=event.delta, state=event.state)

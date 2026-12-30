"""The window's Settings (batch 55): the program's own rules, each with its default and its bounds, in a window of their own.

Terry, 2026-12-24: "a “Settings” button somewhere that opens up a separate window/page to see and adjusts some of the
internal settings". Its rows are made from ``settings.SETTINGS`` and ``settings.FIXED``, as the page's are
(``web_settings``): this module holds no rule and no figure.

The settings are one text, the ``--settings`` option's ("segment-months=120"), in the variable the main window keeps
beside its other choices; a row is a view of it. A value is taken with Enter or by leaving its box, as a field of the
column is; one out of bounds is refused in its row, in words, and what was in force stays. A blank box is the default,
shown in grey. Each group folds; the fixed ones start folded, and are made only when unfolded, as tables whose columns
follow the window's width.

A setting that is one of a few words is a list of their captions, its default in grey; one that is a text has a wider box.
"What does a file hold?" at the foot is ``file_reader``'s, for a file saved with these settings or any other.
"""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from tkinter import ttk

from . import window_zoom
from .gui_private import PRIVATE_LABEL, PrivatePanel
from .settings import (
    ALL_DEFAULTS_LABEL,
    CHOICE,
    FIXED,
    FIXED_HEADING,
    FIXED_INTRO,
    SETTINGS_INTRO,
    SETTINGS_LABEL,
    TEXT,
    RuleGroup,
    Setting,
    groups,
    settings_in,
    with_setting,
)

SIZE_PX = (760, 780)  # its inside size at first
_WRAP_MARGIN_PX = 60  # what a row's text leaves at its right for the scroll bar and the margins
_BOX_CHARS = 12
_WIDE_BOX_CHARS = 44  # one that holds words
_VALUE_PX = 180  # a fixed rule's value wraps at this
_LEAST_TEXT_PX = 160  # what its description keeps in a narrow window, and then its name
_COLUMN_GAP_PX = 12  # between the three
READER_LABEL = "What does a file hold?…"
_NOTE_FOREGROUND = "#555555"
_GREYED_FOREGROUND = "#6d6d6d"
_UNFOLDED, _FOLDED = "▾", "▸"


class _Row:
    """One setting: its name, its box, its unit, a button back to its default, and under them what it is."""

    entry: ttk.Entry  # a list (``ttk.Combobox``) is one too

    def __init__(self, parent: ttk.Frame, setting: Setting, settled: Callable[[Setting, str], str | None], hint: Callable) -> None:
        self.setting = setting
        self._settled = settled
        self.text = tk.StringVar()
        self.frame = ttk.Frame(parent, padding=(0, 6, 0, 2))
        self.frame.columnconfigure(3, weight=1)
        ttk.Label(self.frame, text=setting.label, width=32).grid(row=0, column=0, sticky="w")
        self._words = {caption: word for word, caption in setting.choices} if setting.kind == CHOICE else {}
        if self._words:
            self.entry = ttk.Combobox(self.frame, textvariable=self.text, values=tuple(self._words), state="readonly", width=max(map(len, self._words)) + 2)
            self.entry.bind("<<ComboboxSelected>>", lambda _event: self._chosen())
            # The wheel moves the window's rows over a list too, and doesn't choose in it (Tk's own way).
            self.entry.bind("<MouseWheel>", self._wheel_passes)
            self.entry.bind("<Control-MouseWheel>", lambda _event: None)  # everything larger or smaller (``window_zoom``)
        else:
            self.entry = ttk.Entry(self.frame, textvariable=self.text, width=_WIDE_BOX_CHARS if setting.kind == TEXT else _BOX_CHARS)
            self.hint = hint(self.entry, self.text, setting.about, setting.default_caption)
        self.entry.grid(row=0, column=1, sticky="w")
        ttk.Label(self.frame, text=setting.unit).grid(row=0, column=2, sticky="w", padx=(6, 0))
        self.default = ttk.Button(self.frame, text="Default", width=8, command=self.to_default)
        self.default.grid(row=0, column=3, sticky="e")
        self.refusal = ttk.Label(self.frame, style="Error.TLabel", justify="left")
        self.note = ttk.Label(self.frame, text=setting.about, foreground=_NOTE_FOREGROUND, justify="left")
        self.note.grid(row=2, column=0, columnspan=4, sticky="w", pady=(2, 0))
        if not self._words:
            for sequence in ("<Return>", "<KP_Enter>", "<FocusOut>"):
                self.entry.bind(sequence, lambda _event: self.settle())

    def _wheel_passes(self, event: tk.Event) -> str:
        self.frame.event_generate("<MouseWheel>", delta=event.delta)
        return "break"

    def _chosen(self) -> None:
        """A caption picked from the list; what it shows as picked (Tk marks it as selected text) let go."""
        self.entry.selection_clear()
        self.settle()

    def settle(self) -> None:
        """The box's text taken, or refused under it in words."""
        why = self._settled(self.setting, self._words.get(self.text.get(), self.text.get()))
        self.refusal.configure(text=why or "")
        if why:
            self.refusal.grid(row=1, column=0, columnspan=4, sticky="w")
        else:
            self.refusal.grid_remove()
        if not self._words:
            self.entry.configure(style="Error.TEntry" if why else "TEntry")

    def to_default(self) -> None:
        """The box blank, which is the default."""
        self.text.set("")
        self.settle()

    def show(self, value: str) -> None:
        """Show the value in force, "" for the default; a box in the wrong keeps what is typed in it."""
        if self._words:  # a list shows a word in any case, the default's in grey
            self.text.set(self.setting.caption(value or self.setting.default_text))
            self.entry.configure(style="TCombobox" if value else "Default.TCombobox")
        elif not self.refusal.winfo_manager():
            self.text.set(value)
        self.default.state(["!disabled"] if value or self.refusal.winfo_manager() else ["disabled"])

    def clear(self) -> None:
        """What was refused forgotten."""
        self.refusal.grid_remove()
        if not self._words:
            self.entry.configure(style="TEntry")

    def wrap(self, width: int) -> None:
        self.note.configure(wraplength=width)
        self.refusal.configure(wraplength=width)


class _Group:
    """A heading that folds what is under it; ``build`` makes that the first time it is unfolded."""

    def __init__(self, parent: ttk.Frame, title: str, build: Callable[[ttk.Frame], None], unfolded: bool, heading: str) -> None:
        self.title = title
        self._build: Callable[[ttk.Frame], None] | None = build
        self.unfolded = False
        self.heading = ttk.Label(parent, style=heading, cursor="hand2")
        self.heading.pack(fill="x", anchor="w", pady=(10, 0))
        self.body = ttk.Frame(parent, padding=(16, 0, 0, 0))
        self._place = ttk.Frame(parent)  # keeps the body's place while it is folded away
        self._place.pack(fill="x")
        self.heading.bind("<Button-1>", lambda _event: self.fold(self.unfolded))
        self.fold(not unfolded)

    def fold(self, folded: bool) -> None:
        self.unfolded = not folded
        self.heading.configure(text=f"{_FOLDED if folded else _UNFOLDED} {self.title}")
        if folded:
            self.body.pack_forget()
            return
        if self._build is not None:
            self._build(self.body)
            self._build = None
            window_zoom.adopt(self.body, pixels=False)  # its texts wrap at the width the window has
        self.body.pack(fill="x", before=self._place)


class SettingsWindow:
    """The window itself. ``variable`` holds the settings' text, ``change`` puts another in force, ``hint`` lays a grey value over a box, ``more`` opens the help, ``ask`` asks what a file holds, ``opened`` is told that Private data was opened (batch 57.1, ``gui_private``)."""

    def __init__(
        self, root: tk.Misc, geometry: str, variable: tk.StringVar, change: Callable[[str], None], hint: Callable, more: Callable[[], None],
        ask: Callable[[], None], opened: Callable[[], None],
    ) -> None:
        self.variable = variable
        self._change = change
        self.window = tk.Toplevel(root)
        self.window.title(f"RatesPlot: {SETTINGS_LABEL}")
        self.window.geometry(geometry)
        self.window.columnconfigure(0, weight=1)
        self.window.rowconfigure(0, weight=1)
        style = ttk.Style(root)
        style.configure("Settings.TLabel", font=("TkDefaultFont", 10, "bold"))
        style.configure("Greyed.TLabel", foreground=_GREYED_FOREGROUND)
        style.map("Default.TCombobox", foreground=[("readonly", _GREYED_FOREGROUND)])
        background = style.lookup("TFrame", "background") or None
        self.canvas = tk.Canvas(self.window, highlightthickness=0, borderwidth=0, background=background, width=1)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        bar = ttk.Scrollbar(self.window, orient="vertical", command=self.canvas.yview)
        bar.grid(row=0, column=1, sticky="ns")
        self.canvas.configure(yscrollcommand=bar.set)
        self.panel = ttk.Frame(self.canvas, padding=(12, 8))
        # Its width given from the start, not the one its texts ask for: they wrap by it (``_build_fixed``).
        inside = self.canvas.create_window(0, 0, window=self.panel, anchor="nw", width=SIZE_PX[0])
        self._width = SIZE_PX[0] - _WRAP_MARGIN_PX  # what a text wraps at
        self._notes: list[ttk.Label] = []
        self.rows: dict[str, _Row] = {}
        self.groups: dict[str, _Group] = {}

        self._note(self.panel, SETTINGS_INTRO)
        for title, members in groups().items():
            self.groups[title] = _Group(self.panel, title, lambda body, members=members: self._build_rows(body, members, hint), True, "Settings.TLabel")
        # After them, folded (57.1): no setting, so "All defaults" and --settings leave it alone.
        self.private: PrivatePanel | None = None

        def build_private(body: ttk.Frame) -> None:
            self.private = PrivatePanel(body, self._width - 16, opened)

        self.groups[PRIVATE_LABEL] = _Group(self.panel, PRIVATE_LABEL, build_private, False, "Settings.TLabel")
        ttk.Label(self.panel, text=FIXED_HEADING, style="Settings.TLabel").pack(anchor="w", pady=(18, 0))
        self._note(self.panel, FIXED_INTRO)
        for group in FIXED:
            title = f"{group.title} ({len(group.rules)})"
            self.groups[group.title] = _Group(self.panel, title, lambda body, group=group: self._build_fixed(body, group), False, "Greyed.TLabel")

        foot = ttk.Frame(self.window, padding=8)
        foot.grid(row=1, column=0, columnspan=2, sticky="ew")
        self.all_defaults = ttk.Button(foot, text=ALL_DEFAULTS_LABEL, command=self.reset)
        self.all_defaults.pack(side="left")
        self.reader = ttk.Button(foot, text=READER_LABEL, command=ask)
        self.reader.pack(side="left", padx=(6, 0))
        ttk.Button(foot, text="Close", command=self.close).pack(side="right")
        ttk.Button(foot, text="More", command=more).pack(side="right", padx=(0, 6))

        def fit(_event: tk.Event | None = None) -> None:
            self.canvas.configure(scrollregion=(0, 0, self.canvas.winfo_width(), self.panel.winfo_reqheight()))

        def widen(event: tk.Event) -> None:
            self.canvas.itemconfigure(inside, width=event.width)
            self._wrap(event.width - _WRAP_MARGIN_PX)

        self.panel.bind("<Configure>", fit)
        self.canvas.bind("<Configure>", widen)
        # Every widget of the window passes its events on to the window itself.
        self.window.bind("<MouseWheel>", lambda event: self.canvas.yview_scroll(-1 if event.delta > 0 else 1, "units"))
        self.window.bind("<Control-MouseWheel>", lambda _event: None)  # everything larger or smaller (``window_zoom``), nothing scrolled
        self.window.bind("<Escape>", lambda _event: self.close())
        self.window.protocol("WM_DELETE_WINDOW", self.close)
        self.window.bind("<Destroy>", self._gone, add="+")
        window_zoom.adopt(self.window)
        self._trace = variable.trace_add("write", lambda *_args: self.show())
        self.show()

    @property
    def open(self) -> bool:
        """Whether it is still there."""
        return bool(self.window.winfo_exists())

    def _note(self, parent: ttk.Frame, text: str) -> None:
        label = ttk.Label(parent, text=text, foreground=_NOTE_FOREGROUND, justify="left", wraplength=self._width)
        label.pack(anchor="w", pady=(2, 0))
        self._notes.append(label)

    def _wrap(self, width: int) -> None:
        self._width = width
        for label in self._notes:
            label.configure(wraplength=width)
        for row in self.rows.values():
            row.wrap(width - 16)
        if self.private is not None:
            self.private.wrap(width - 16)

    def _build_rows(self, body: ttk.Frame, members: list[Setting], hint: Callable) -> None:
        for setting in members:
            row = _Row(body, setting, self._settle, hint)
            row.frame.pack(fill="x")
            row.wrap(self._width - 16)
            self.rows[setting.name] = row

    def _build_fixed(self, body: ttk.Frame, group: RuleGroup) -> None:
        self._note(body, group.why)
        table = ttk.Frame(body)
        table.pack(fill="x", pady=(2, 4))
        table.columnconfigure(0, weight=1)
        says, values, names = columns = [
            [ttk.Label(table, text=text, style="Greyed.TLabel", justify="left", **look) for text in texts]
            for texts, look in (
                ([rule.says for rule in group.rules], {}),
                ([rule.value_text for rule in group.rules], {"wraplength": window_zoom.px(self.window, _VALUE_PX)}),
                ([rule.where for rule in group.rules], {"font": ("TkFixedFont", 8)}),
            )
        ]
        for column, labels in enumerate(columns):
            for place, label in enumerate(labels):
                label.grid(row=place, column=column, sticky="w", padx=(_COLUMN_GAP_PX if column else 0, 0), pady=1)
        value, name = (max(label.winfo_reqwidth() for label in labels) for labels in (values, names))
        built = window_zoom.factor_of(self.window)
        fitted = 0

        def fit(event: tk.Event) -> None:
            """The descriptions wrapped in what the values and names leave; the names too where that is under the least."""
            nonlocal fitted
            if event.width == fitted:  # its height alone changed, by the wrapping
                return
            fitted = event.width
            since = window_zoom.factor_of(self.window) / built  # everything larger or smaller since: the two columns with it
            least = window_zoom.px(self.window, _LEAST_TEXT_PX)
            room = event.width - round(value * since) - 3 * _COLUMN_GAP_PX  # one more than there are: a wrapped line's last space counts in its label's width
            name_room = min(round(name * window_zoom.factor_of(self.window)), max(least, room - least))  # measured before its font was scaled
            for labels, width in ((says, max(least, room - name_room)), (names, name_room)):
                for label in labels:
                    label.configure(wraplength=width)

        table.bind("<Configure>", fit)

    def _settle(self, setting: Setting, typed: str) -> str | None:
        """Put what is typed for ``setting`` in force; why not, in words, where it can't be."""
        try:
            text = with_setting(self.variable.get(), setting.name, typed)
        except ValueError as refused:
            self.rows[setting.name].default.state(["!disabled"])
            return str(refused)
        if text != self.variable.get():
            self._change(text)
        else:
            self.window.after_idle(self.show)  # "84" typed for a default of 84: blank again
        return None

    def show(self) -> None:
        """Every row at the value in force, as the variable has it."""
        if not self.open:
            return
        changed = {name: row.setting.text(value) for name, value in settings_in(self.variable.get()) if (row := self.rows.get(name)) is not None}
        for name, row in self.rows.items():
            row.show(changed.get(name, ""))
        self.all_defaults.state(["!disabled"] if changed else ["disabled"])

    def reset(self) -> None:
        """Every setting back at its default."""
        for row in self.rows.values():
            row.clear()
        self._change("")
        self.show()

    def _gone(self, event: tk.Event) -> None:
        """The window is no more, by ``close`` or with the main one: its rows let go here, on Tk's own thread.

        Left to Python's collector, their variables could go on the thread
        that draws, which may not call Tk (seen in ``tools/verify_gui.py``).
        """
        if event.widget is self.window:
            self.rows.clear()

    def close(self) -> None:
        """Shut it; what is typed in a box and not yet taken is left."""
        self.variable.trace_remove("write", self._trace)
        self.window.destroy()

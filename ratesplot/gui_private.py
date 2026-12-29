"""The window's Private data (batch 57.1): its password in Settings, and the block of boxes it opens.

Terry, 2026-12-26: "inside the Settings have an option to access ‘Private data’ and a password box. If the password is
entered correctly, a new option is presented: ‘Change password to new value (optional):’ and a text box. The password is
only changed if the box gets filled in."

The rules are ``private_data``'s; here are the boxes alone. What is typed is masked, unless "Show" beside it is ticked;
it is handed over and wiped from the box, and never logged.
"""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from tkinter import ttk

from . import private_data
from .config import PRIVATE_INDEXES
from .private_data import PRIVATE_LABEL, PRIVATE_TOPIC  # noqa: F401  (the window reads them here)

CHANGE_LABEL = "Change password to new value (optional):"  # Terry's words
_MASK = "•"
_BOX_CHARS = 24
_NOTE_FOREGROUND = "#555555"
_REFUSED_FOREGROUND = "#b00020"
_SAID_FOREGROUND = "#2e6b2e"
PRIVATE_INTRO = (
    "Share-price indexes whose owners don't allow them to be published: "
    f"{', '.join(index.name for index in PRIVATE_INDEXES[:-1])} and {PRIVATE_INDEXES[-1].name}, by the day. For your own use, on this computer: "
    "they are read from FRED with your own key, never kept on the disk, and never written into a command line, a web address or the remembered settings.")
FIRST_NOTE = "No password is set yet: the one you type here becomes it. Only a hash of it is kept, from which it can't be read back."
OPEN_NOTE = "Open until this window closes: their boxes are in the block Private data, under Equities."
# The tip of each of the block's boxes, and of its ⓘ.
BOX_TIP = (
    "{name}'s chart: the index at each day's\nclose, in U.S. dollars and in the currencies\nof the nations ticked, at 100 on its first\nday; "
    "with Share prices compared on the\nCompare tab, a curve there too. For your\nown use: not in the command line, the web\naddress or what is remembered.")


class PrivatePanel:
    """What Settings shows of Private data: the password's box, and once it is given, the box that changes it. ``opened`` is called once, as it opens."""

    def __init__(self, parent: ttk.Frame, width: int, opened: Callable[[], None]) -> None:
        self._opened = opened
        self._width = width  # what its texts wrap at
        self.frame = ttk.Frame(parent)
        self.frame.pack(fill="x")
        self.typed = tk.StringVar(self.frame)
        self.shown = tk.BooleanVar(self.frame, value=False)
        self.said = tk.StringVar(self.frame)
        self.build()

    def build(self) -> None:
        """Lay it out for what is so now: no password set, one set, or open."""
        for child in self.frame.winfo_children():
            child.destroy()
        is_open, is_set = private_data.is_open(), private_data.password_is_set()
        self._notes = [ttk.Label(self.frame, text=text, foreground=_NOTE_FOREGROUND, justify="left", wraplength=self._width)
                       for text in (PRIVATE_INTRO, *((OPEN_NOTE,) if is_open else () if is_set else (FIRST_NOTE,)))]
        for label in self._notes:
            label.pack(anchor="w", pady=(2, 0))
        row = ttk.Frame(self.frame)
        row.pack(fill="x", pady=(4, 0))
        ttk.Label(row, text=CHANGE_LABEL if is_open else "Password:" if is_set else "New password:").pack(side="left")
        self.entry = ttk.Entry(row, textvariable=self.typed, width=_BOX_CHARS, show="" if self.shown.get() else _MASK)
        self.entry.pack(side="left", padx=(6, 0))
        self.entry.bind("<Return>", lambda _event: self.submit())
        self.button = ttk.Button(row, text="Change" if is_open else "Open" if is_set else "Set and open", command=self.submit)
        self.button.pack(side="left", padx=(6, 0))
        ttk.Checkbutton(row, text="Show", variable=self.shown, command=self._mask).pack(side="left", padx=(6, 0))
        self.message = ttk.Label(self.frame, textvariable=self.said, justify="left", wraplength=self._width)
        self.message.pack(anchor="w", pady=(2, 0))

    def wrap(self, width: int) -> None:
        """Its texts in ``width`` pixels."""
        self._width = width
        for label in (*self._notes, self.message):
            label.configure(wraplength=width)

    def _mask(self) -> None:
        self.entry.configure(show="" if self.shown.get() else _MASK)

    def _say(self, text: str, refused: bool) -> None:
        self.message.configure(foreground=_REFUSED_FOREGROUND if refused else _SAID_FOREGROUND)
        self.said.set(text)

    def submit(self) -> None:
        """Hand over what is typed, wiped from the box first: the password, the first one, or a new one."""
        typed = self.typed.get()
        self.typed.set("")
        if private_data.is_open():
            refused = private_data.change(typed)
            self._say(refused or ("The password is changed." if typed else "The box is blank: the password stays as it was."), refused is not None)
            return
        refused = private_data.give(typed)
        if refused is not None:
            self._say(refused, True)
            return
        self.shown.set(False)
        self.build()
        self._say("", False)
        self._opened()

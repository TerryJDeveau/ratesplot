"""Private data (batch 57.1): what may be drawn for its user alone, behind a password, in the window.

Terry, 2026-12-26: "inside the Settings have an option to access ‘Private data’ and a password box ... The password can
be saved in a hashed form, so that it can be used to confirm a match, but can’t be reversed from the hash. The private
data option, once selected and password checked, will open up the parts of the program that cannot be allowed to be
published for licensing reasons".

What is behind it: four share-price indexes by the day (``config.PRIVATE_INDEXES``), from FRED with the user's own key.
Their owners' notes on FRED forbid copying them without leave, and FRED's terms allow such series for a person's own,
non-commercial use alone (read 2026-12-28: "Copyrighted: Pre-approval required").

⚑ Where they may never be, and what sees to it:

* **The repository, its bake and its daily job.** No baked file, no code of theirs in a bake (``tools/check_private.py``
  reads both), and nothing written to this computer's disk either: FRED's terms forbid keeping its figures in an archive or
  a cache. They are read afresh in each window, held in its memory, and gone with it.
* **The web page.** The same terms forbid putting FRED's figures of this kind on any site, behind a password or not, so
  the page has no Private data at all: it calls ``never_here`` as it starts, and refuses to draw a config that names one.
* **A command line, an address, a cookie, the remembered settings.** All four are written from the choices
  (``options.Choices``), and a private index is no choice: it has no option, no switch and no field of the window's
  payloads. ``PlotConfig.private_indexes`` alone names those drawn, and the window alone fills it in.

The password guards what is drawn, on this computer, for as long as the window is open. It is kept as a hash (scrypt,
with a salt of its own) in the user's own folder, never in the clear and never in the repository. The person types it;
the program never shows or logs it. Forgotten: the file deleted, a new one is set. Nothing is lost with it, no figure
being kept behind it.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import time
import unicodedata
from pathlib import Path

import pandas as pd

from . import http
from .config import COMPANY_CODES, FRED_KEY_VARIABLE, PRIVATE_INDEXES, Nation
from .fx import units_per_usd_history

PRIVATE_LABEL = "Private data"
PRIVATE_TOPIC = "private-data"  # the help page (docs/help/private-data.md)
PASSWORD_FILE = "private_data.json"
# The hash's cost: 64 MB of memory and 0.4 s a try on Buddug (measured 2026-12-26), so that guessing from the file is slow.
SCRYPT_COST = 2**16
SCRYPT_BLOCK = 8
SCRYPT_PARALLEL = 1
_SALT_BYTES = 16
_HASH_BYTES = 32
# Wrong tries in a row, and how long the box then takes no other.
WRONG_TRIES = 5
WAIT_SECONDS = 60.0

_open = False
_never = False  # in the page's process
_wrong = 0
_wait_until = 0.0  # time.monotonic()


class PrivateDataShut(RuntimeError):
    """A private figure asked for where Private data is not open: a fault of the program's, never the user's."""


class NoKeyForPrivateData(RuntimeError):
    """The private indexes are read with the user's own FRED key, and there is none."""


def never_here() -> None:
    """Private data can't be opened in this process: the web page's, as it starts."""
    global _never, _open
    _never, _open = True, False


def is_open() -> bool:
    """Whether the password has been given in this window."""
    return _open


def shut() -> None:
    """As when the window opened: shut, no wrong try counted (the checks')."""
    global _open, _wrong, _wait_until
    _open, _wrong, _wait_until = False, 0, 0.0


# ---------------------------------------------------------------------------
# The password
# ---------------------------------------------------------------------------


def password_path() -> Path:
    """The hash's file: in the user's own ratesplot folder, beside the window's remembered settings."""
    from .frontend import _state_dir  # not at the top: the front end's module imports the drawing's, which imports this one

    return _state_dir() / PASSWORD_FILE


def password_is_set() -> bool:
    """Whether there is a password to be asked for: its file is there, whatever it holds."""
    return password_path().exists()


def _hashed(password: str, salt: bytes, cost: int, block: int, parallel: int) -> bytes:
    """``password``'s hash. Its letters composed first (NFKC), so that "é" is the same typed as one character or as two."""
    return hashlib.scrypt(
        unicodedata.normalize("NFKC", password).encode("utf-8"), salt=salt, n=cost, r=block, p=parallel,
        maxmem=2 * 128 * cost * block * parallel, dklen=_HASH_BYTES)


def _keep(password: str) -> None:
    """Write ``password``'s hash with a new salt, in place of any other's, through a temporary file."""
    salt = secrets.token_bytes(_SALT_BYTES)
    path = password_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    kept = {
        "about": "RatesPlot, Private data: the password's hash (scrypt). Forgotten? Delete this file and set a new one.",
        "salt": salt.hex(), "cost": SCRYPT_COST, "block": SCRYPT_BLOCK, "parallel": SCRYPT_PARALLEL,
        "hash": _hashed(password, salt, SCRYPT_COST, SCRYPT_BLOCK, SCRYPT_PARALLEL).hex(),
    }
    temporary = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    temporary.write_text(json.dumps(kept, indent=1), encoding="utf-8")
    os.replace(temporary, path)


def _matches(password: str) -> bool:
    """Whether ``password`` is the one kept; ValueError, in words, for a file that can't be read."""
    path = password_path()
    try:
        kept = json.loads(path.read_text(encoding="utf-8"))
        salt, wanted = bytes.fromhex(kept["salt"]), bytes.fromhex(kept["hash"])
        found = _hashed(password, salt, int(kept["cost"]), int(kept["block"]), int(kept["parallel"]))
    except (OSError, ValueError, KeyError, TypeError, OverflowError, MemoryError) as unread:
        raise ValueError(f"The password's file can't be read ({type(unread).__name__}). Delete it to set a new password: {path}") from unread
    return hmac.compare_digest(found, wanted)


def give(password: str) -> str | None:
    """Open Private data with ``password``, or, where none is set yet, set it as the first; why not, in words, or None once open."""
    global _open, _wrong, _wait_until
    if _never:
        return "Private data is not on the web page."
    left = _wait_until - time.monotonic()
    if left > 0:
        return f"{WRONG_TRIES} wrong passwords: wait {left:.0f} s."
    if not password:
        return "Type the password first."
    if not password_is_set():
        try:
            _keep(password)
        except OSError as refused:
            return f"The password can't be kept: {refused}"
    else:
        try:
            matched = _matches(password)
        except ValueError as unread:
            return str(unread)
        if not matched:
            _wrong += 1
            if _wrong < WRONG_TRIES:
                return "That is not the password."
            _wrong, _wait_until = 0, time.monotonic() + WAIT_SECONDS
            return f"That is not the password. {WRONG_TRIES} wrong ones: wait {WAIT_SECONDS:.0f} s."
    _open, _wrong = True, 0
    return None


def change(password: str) -> str | None:
    """Put ``password`` in place of the one kept, Private data being open; why not, in words, or None."""
    if not _open:
        return "Private data is not open."
    if not password:
        return None  # "The password is only changed if the box gets filled in."
    try:
        _keep(password)
    except OSError as refused:
        return f"The password can't be kept: {refused}"
    return None


# ---------------------------------------------------------------------------
# The indexes
# ---------------------------------------------------------------------------


def notice(indexes: tuple[Nation, ...]) -> str:
    """The owners' notices of ``indexes``, for a chart or a file that holds them: "S&P 500, Dow Jones: © S&P Dow Jones Indices LLC. Private data, for personal use only"."""
    by_owner: dict[str, list[str]] = {}
    for index in indexes:
        by_owner.setdefault(index.owner, []).append(index.name)
    owned = "; ".join(f"{', '.join(names)}: © {owner}" for owner, names in by_owner.items())
    return f"{owned.removesuffix('.')}. Private data, for personal use only"


def index_values(index: Nation, until: pd.Timestamp | None = None) -> pd.Series:
    """One of ``PRIVATE_INDEXES`` at each day's close, from FRED with the user's own key; ``until``, the chart's End: nothing after it. Never from a copy on disk."""
    if not _open:
        raise PrivateDataShut(f"{index.name} is private data, which is not open here")
    if http.fred_api_key() is None:
        raise NoKeyForPrivateData(f"{index.name} is read from FRED with your own key, and there is none (the variable {FRED_KEY_VARIABLE})")
    frame = http.fetch_fred_unkept(index.private)
    values = pd.Series(pd.to_numeric(frame[index.private], errors="coerce").to_numpy(), index=pd.DatetimeIndex(pd.to_datetime(frame.iloc[:, 0]))).dropna()
    return values if until is None else values.loc[values.index <= until]


def in_currency(index: Nation, currency: str, until: pd.Timestamp | None = None) -> pd.Series:
    """One of ``PRIVATE_INDEXES`` for a holder counting in ``currency`` (a code; a commodity's too): in U.S. dollars as published, else each day's times that day's rate, the latest by then; in a company, known at the quarters' ends alone (14.0), the last close by each."""
    values = index_values(index, until)
    if currency == index.currency or values.empty:
        return values
    rates = units_per_usd_history(currency, until).dropna().sort_index()
    if currency in COMPANY_CODES:
        return (values.reindex(rates.index, method="ffill", tolerance=pd.Timedelta(days=5)) * rates).dropna()
    return (values * rates.reindex(values.index, method="ffill")).dropna()


def named_privately(word: str) -> Nation | None:
    """The private index a word of a command line means ("sp500", "dow"), or None: such a line is refused in words, no line naming one."""
    word = word.strip().lower()
    return next((index for index in PRIVATE_INDEXES if word in index.codes), None)

"""How a source that the bake alone may ask is asked (batch 14.3): the Reserve Bank of India's pages (``rbi_data``, decision 264), those of China's Ministry of Finance (``mofcn_data``, decision 271) and the Government of Alberta's (``alberta_data``, 56.10).

Terry's yes to the first two was to the daily job alone, a few pages a run, never a
chart being drawn. So its reader is imported by the bake (``bake``) and the
harnesses, never by a module that draws, and asks through an ``Asker``: one
request at a time, ``spacing`` seconds between two, so many a run at most;
what is left is asked by the next run. A refusal (``http.REFUSALS``) is taken
as no: nothing more is asked in the run.
"""
from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass, field

from .http import SourceRefused

SPACING_SECONDS = 8
REQUESTS_A_RUN = 6


class Budget(Exception):
    """This run has made its requests (``Asker.requests_a_run``): the rest waits for the next."""


class NotYet(Exception):
    """The source has not published the next figures yet: nothing to read, and no failure."""


@dataclass
class Asker:
    """The run's requests of one source: spaced, counted, and none after a refusal."""

    get: Callable[[str], bytes]
    pause: Callable[[float], None] = time.sleep
    requests_a_run: int = REQUESTS_A_RUN
    spacing: float = SPACING_SECONDS
    asked: list[str] = field(default_factory=list)
    refused: str | None = None
    _last: float | None = None

    def left(self) -> int:
        return 0 if self.refused else self.requests_a_run - len(self.asked)

    def __call__(self, url: str) -> bytes:
        if self.refused:
            raise SourceRefused(self.refused)
        if not self.left():
            raise Budget(f"left for the next run ({self.requests_a_run} requests made)")
        if self._last is not None:
            self.pause(max(0.0, self._last + self.spacing - time.monotonic()))
        self.asked.append(url)
        try:
            return self.get(url)
        except SourceRefused as exc:
            self.refused = str(exc)
            raise
        finally:
            self._last = time.monotonic()

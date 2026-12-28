"""The metals' prices of the moment (54.13 and 54.14, 10.0; platinum's and palladium's 56.2 (c)): CNBC's feed, then gold-api.com.

Apart from ``metals``, whose daily and older prices they follow, so that
``latest`` can read them too (``latest.quote_state``, for the automatic
refresh). U.S. dollars per troy ounce. CNBC's is the feed the yields' quotes
come from (``XAU=`` and so on); gold-api.com needs no key, and stood 0.1 % below
it when both were measured (2026-12-23; platinum 1.5 % above, palladium 0.5 % below, 2026-12-28). Its own terms ask for no more than 6
requests a second; it is asked only for a metal CNBC gives no price of.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

import pandas as pd

from .config import (
    CNBC_QUOTE_URL,
    GOLD_API_URL,
    LATEST_QUOTE_TIMEOUT_SECONDS,
    MARKET_TIMEZONE,
    METAL_CODES,
    METAL_NAMES,
    METAL_QUOTE_SYMBOLS,
)
from .http import downloads_of, latest_get


@dataclass(frozen=True)
class MetalQuote:
    """A metal's price of the moment: U.S. dollars per troy ounce, when it was taken (in the markets' time zone), and from whom."""

    price: float
    when: pd.Timestamp
    source: str

    @property
    def day(self) -> pd.Timestamp:
        """The day it is drawn on: Toronto's, as the yields' quotes are dated."""
        return self.when.tz_localize(None).normalize()


def _cnbc_quotes(metals: tuple[str, ...]) -> dict[str, MetalQuote]:
    """CNBC's prices of ``metals``, one request; a metal it gives no usable price of is left out."""
    params = {
        "symbols": "|".join(METAL_QUOTE_SYMBOLS[metal] for metal in metals), "requestMethod": "itv", "noform": "1",
        "partnerId": "2", "fund": "1", "exthrs": "1", "output": "json", "events": "1",
    }
    answer = latest_get(CNBC_QUOTE_URL, params, cached=False, timeout=LATEST_QUOTE_TIMEOUT_SECONDS).json()
    quotes = answer["FormattedQuoteResult"]["FormattedQuote"]
    by_symbol = {quote.get("symbol"): quote for quote in ([quotes] if isinstance(quotes, dict) else quotes)}
    found = {}
    for metal in metals:
        try:
            quote = by_symbol[METAL_QUOTE_SYMBOLS[metal]]
            found[metal] = MetalQuote(
                float(str(quote["last"]).replace(",", "")), pd.Timestamp(quote["last_time"]).tz_convert(MARKET_TIMEZONE), "CNBC")
        except (KeyError, TypeError, ValueError):
            continue
    return found


def _gold_api_quote(metal: str) -> MetalQuote:
    """gold-api.com's price of ``metal``."""
    answer = latest_get(GOLD_API_URL.format(metal=metal), cached=False, timeout=LATEST_QUOTE_TIMEOUT_SECONDS).json()
    if answer.get("symbol") != metal or answer.get("currency") != "USD":
        raise ValueError(f"expected {metal} in USD, found {answer.get('symbol')} in {answer.get('currency')}")
    return MetalQuote(float(answer["price"]), pd.Timestamp(answer["updatedAt"]).tz_convert(MARKET_TIMEZONE), "gold-api.com")


def quotes_of_the_moment(metals: Iterable[str]) -> dict[str, MetalQuote]:
    """The price of the moment of each of ``metals``: CNBC's, in one request, and gold-api.com's for any it does not give; one neither gives is left out, with a warning.

    Not cached, as the yields' quotes are not (``latest.fetch_quotes``).
    """
    wanted = tuple(metal for metal in METAL_CODES if metal in set(metals))
    if not wanted:
        return {}
    found: dict[str, MetalQuote] = {}
    why = "it gives none"
    try:
        with downloads_of("the metals' prices of the moment, CNBC (--cur)"):
            found = _cnbc_quotes(wanted)
    except Exception as exc:  # noqa: BLE001 - any failure: the second source
        why = str(exc) or type(exc).__name__
    for metal in wanted:
        if metal in found:
            continue
        try:
            with downloads_of(f"{METAL_NAMES[metal].lower()}'s price of the moment, gold-api.com (--cur)"):
                found[metal] = _gold_api_quote(metal)
        except Exception as exc:  # noqa: BLE001 - an extra: the line ends at the last daily price
            print(f"  Warning: no price of the moment of {METAL_NAMES[metal].lower()} (CNBC: {why}; gold-api.com: {exc}); its line ends at the last daily price.")
    return found

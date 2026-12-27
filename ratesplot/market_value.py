"""Public debt at market value, its bonds at the day's prices, beside the debt at face value (batch 54.55, decision 294).

The Bank for International Settlements (BIS) publishes general government's
debt, loans and debt securities, at face ("nominal") value and at market
value, quarterly, and FRED carries both, billions of each currency, each
quarter dated by its first day: ``Q..GANXDCA`` and ``Q..GAMXDCA``.

* ``with_market_value``: the aggregate debts chosen of sixteen nations
  (``BIS_MARKET_VALUE``), the BIS's market value beside each one's own debt at
  face value, which is the BIS's within 0.03 % at 2026-Q2. Canada's
  (``cdn_data.fetch_cdn_debt``) is its own table's and the U.S.'
  (``us_data.fetch_us_macro``) the Dallas Fed's, both charts' debts being
  wider than the BIS's (by 22 and 18 %), so that its market value beside them
  would show the difference of coverage, not of price. Japan's and Australia's
  are theirs since batch 54.37.
* ``market_over_face``: market value over face value in percent, for the
  comparison (``--compare:gap``), from the BIS's own pair for every nation that
  has both (``BIS_FACE_AND_MARKET``), counted alike: never from the nations'
  charts' two lines.

Two of the BIS's market values have quarters with no figure of their own,
which are left out (``_WHOLE_QUARTERS``; measured 2026-12-26):

* The UK's repeats its face value to 1986 and, from 1987 to 1996, in every
  quarter but the first of each year (within 0.002 %): so the figures of March
  from 1987, and every quarter from 1997-Q1.
* Switzerland's to 1999 lie on straight lines between the year ends, as its
  face value's do to 2007 (``ch_data.DEBT_QUARTERS_FROM``): so the year ends
  from 1995, and every quarter from 2000-Q1.

Copyright: the BIS's, which allows its figures to be reproduced for
non-commercial purposes (its terms read 2026-12-23).
"""

from __future__ import annotations

from collections.abc import Callable, Iterable

import pandas as pd

from .config import BILLION, DATE_COLUMN, PlotConfig, nation_by_key
from .http import downloads_of
from .us_data import fred_ahead, fred_quarter_ends

# The nations whose box "Market value" is the BIS's: FRED's series, and its first figure drawn.
BIS_MARKET_VALUE = {
    "uk": ("QGBGAMXDCA", pd.Timestamp("1987-03-31")),
    "de": ("QDEGAMXDCA", pd.Timestamp("1998-12-31")),
    "fr": ("QFRGAMXDCA", pd.Timestamp("1998-12-31")),
    "pt": ("QPTGAMXDCA", pd.Timestamp("1995-03-31")),
    "it": ("QITGAMXDCA", pd.Timestamp("1995-03-31")),
    "es": ("QESGAMXDCA", pd.Timestamp("1995-03-31")),
    "nl": ("QNLGAMXDCA", pd.Timestamp("1998-12-31")),
    "fi": ("QFIGAMXDCA", pd.Timestamp("1998-12-31")),
    "ie": ("QIEGAMXDCA", pd.Timestamp("1998-12-31")),
    "dk": ("QDKGAMXDCA", pd.Timestamp("1995-03-31")),
    "no": ("QNOGAMXDCA", pd.Timestamp("1995-12-31")),
    "ch": ("QCHGAMXDCA", pd.Timestamp("1995-12-31")),
    "se": ("QSEGAMXDCA", pd.Timestamp("1996-03-31")),
    "pl": ("QPLGAMXDCA", pd.Timestamp("1998-12-31")),
    "cz": ("QCZGAMXDCA", pd.Timestamp("1998-12-31")),
    "hu": ("QHUGAMXDCA", pd.Timestamp("1969-12-31")),
}
# The first figure at market value of the other two nations of batch 54.55, for the coverage warning (``market_value_earliest``):
# Statistics Canada's table's, and the first year's end with a figure of the states' and local governments' debt.
_OWN_EARLIEST = {
    "cdn": ("Statistics Canada 36-10-0467", pd.Timestamp("1990-03-31")),
    "us": ("the Dallas Fed's federal debt", pd.Timestamp("1945-12-31")),
}
# Every nation the BIS gives both of: its series at face value and at market value.
BIS_FACE_AND_MARKET = {
    "cdn": ("QCAGANXDCA", "QCAGAMXDCA"), "us": ("QUSGANXDCA", "QUSGAMXDCA"), "uk": ("QGBGANXDCA", "QGBGAMXDCA"),
    "de": ("QDEGANXDCA", "QDEGAMXDCA"), "fr": ("QFRGANXDCA", "QFRGAMXDCA"), "pt": ("QPTGANXDCA", "QPTGAMXDCA"),
    "it": ("QITGANXDCA", "QITGAMXDCA"), "es": ("QESGANXDCA", "QESGAMXDCA"), "nl": ("QNLGANXDCA", "QNLGAMXDCA"),
    "jp": ("QJPGANXDCA", "QJPGAMXDCA"), "au": ("QAUGANXDCA", "QAUGAMXDCA"), "fi": ("QFIGANXDCA", "QFIGAMXDCA"),
    "ie": ("QIEGANXDCA", "QIEGAMXDCA"), "dk": ("QDKGANXDCA", "QDKGAMXDCA"), "no": ("QNOGANXDCA", "QNOGAMXDCA"),
    "ch": ("QCHGANXDCA", "QCHGAMXDCA"), "se": ("QSEGANXDCA", "QSEGAMXDCA"),
    "pl": ("QPLGANXDCA", "QPLGAMXDCA"), "cz": ("QCZGANXDCA", "QCZGAMXDCA"), "hu": ("QHUGANXDCA", "QHUGAMXDCA"),
}
# For the bake (``bake.fred_baked_codes``).
MARKET_VALUE_FRED_SERIES = tuple(sorted({code for pair in BIS_FACE_AND_MARKET.values() for code in pair}))
# The market values with quarters that have no figure of their own (the module's docstring): the first that has one, as the same
# quarter of each year after it does, and the quarter from which every one does.
_WHOLE_QUARTERS = {
    "uk": (pd.Timestamp("1987-03-31"), pd.Timestamp("1997-03-31")),
    "ch": (pd.Timestamp("1995-12-31"), pd.Timestamp("2000-03-31")),
}


def _own_figures(key: str, market: pd.Series) -> pd.Series:
    """The BIS's market value ``market`` of nation ``key`` without the quarters that have no figure of their own (``_WHOLE_QUARTERS``)."""
    if key not in _WHOLE_QUARTERS:
        return market
    first, whole_from = _WHOLE_QUARTERS[key]
    yearly = (market.index >= first) & (market.index.month == first.month)
    return market.loc[yearly | (market.index >= whole_from)]


@downloads_of("FRED debt at market value")
def bis_market_value(key: str) -> pd.Series:
    """General government's debt at market value of one nation of ``BIS_MARKET_VALUE``, in its currency, dated by the quarters' ends."""
    return _own_figures(key, fred_quarter_ends(BIS_MARKET_VALUE[key][0], BILLION))


def with_market_value(key: str, column: str, config: PlotConfig, face_value: Callable[[], pd.DataFrame | None]) -> pd.DataFrame | None:
    """The aggregate debts chosen of nation ``key`` (``--aggregate:LIST``): ``face_value()``, the nation's own reader's frame, and the BIS's market value as ``column``; None with neither.

    ``face_value`` is not called where the debt at face value is not chosen;
    its frame is returned as it is where the market value is not. A market
    value that cannot be read is left out, with a warning.
    """
    chosen = nation_by_key(key).view("debt_aggregates", config.debt_aggregates)
    frame = face_value() if any(item != "market" for item in chosen) else None
    if "market" not in chosen:
        return frame
    try:
        market = bis_market_value(key).rename(column).to_frame()
    except Exception as exc:
        print(f"  Warning: FRED {BIS_MARKET_VALUE[key][0]} ({nation_by_key(key).name}'s debt at market value) unavailable ({exc}); not drawn.")
        return frame
    return market if frame is None else pd.concat([frame, market], axis=1).sort_index()


def market_value_earliest(key: str, config: PlotConfig) -> dict[str, pd.Timestamp]:
    """The first figure of nation ``key``'s debt at market value, by name, for the coverage warning, where its chart draws it: batch 54.55's nations'."""
    nation = nation_by_key(key)
    if nation.view("components", config.components) or "market" not in nation.view("debt_aggregates", config.debt_aggregates):
        return {}
    if key in BIS_MARKET_VALUE:
        return {"Debt at market value (BIS)": BIS_MARKET_VALUE[key][1]}
    if key in _OWN_EARLIEST:
        source, first = _OWN_EARLIEST[key]
        return {f"Debt at market value ({source})": first}
    return {}


def gap_ahead(keys: Iterable[str]) -> None:
    """Ask FRED for the pairs of the nations ``keys`` together, before ``market_over_face`` reads them in turn (``us_data.fred_ahead``)."""
    fred_ahead([(code, True) for key in keys for code in BIS_FACE_AND_MARKET.get(key, ())])


@downloads_of("FRED debt at face and at market value")
def market_over_face(key: str) -> pd.Series:
    """How far the BIS's market value of nation ``key``'s debt lies above (or below, negative) its face value, in percent of the face value, at each quarter's end both have a figure for (``BIS_FACE_AND_MARKET``)."""
    face, market = (fred_quarter_ends(code, BILLION) for code in BIS_FACE_AND_MARKET[key])
    both = pd.concat({"face": face, "market": _own_figures(key, market)}, axis=1, join="inner").dropna().sort_index()
    return ((both["market"] / both["face"] - 1.0) * 100.0).rename_axis(DATE_COLUMN)

"""Denmark (batch 14.3, decision 212): its policy and overnight rates, from Statistics Denmark's data API; the rest of its chart is Eurostat's (``euro_data.DENMARK``).

Denmark is not in the euro area: it has a currency, the krone, and a central
bank, Danmarks Nationalbank, of its own, whose rates Statistics Denmark
publishes each business day in its table DNRENTD. The host, ``api.statbank.dk``
(Terry's decision 205, 2026-12-09), needs no key; its figures are under CC BY
4.0, the source named with the table's code. Asked with python-requests' own
headers (``config.DK_SESSION``), never varied. Measured 2026-12-10 from each
series' whole answer (``G:\\Research\\Claude\\ratesplot_b143dk\\look_rates.py``,
``bis_dk.py``, ``try_recent2.py``), in percent, business days alone:

* The policy rate (``policy_rates``): the Nationalbank's rate on certificates
  of deposit (``OIBNAA``) from 1992-04-01, its first day, equal to the BIS's
  Danish policy rate on every day both have; before it the discount rate
  (``ODKNAA``) from 1987-08-03, the table's first, equal to the BIS's too.
  The current-account rate, which the Nationalbank has called its leading
  rate since 2021-03-19, has equalled the certificates' since that day.
* The overnight rate (``overnight_rates``): DESTR (``DESNAA``), what banks
  paid on overnight deposits, from 2022-04-01; before it the Nationalbank's
  trial of it, pre-DESTR (``PDRNAA``), 2017-03-01 to 2022-03-31. The table
  gives 0.0000, not a blank, for each before its first day (DESTR back to
  1983) and for pre-DESTR on nine days of 2023, which are no figures:
  ``SERIES_DAYS``.

The table takes no start date: ``>=`` a day it does not list (a weekend, a day
not yet published) is refused ("Can't find value"), as a month not yet begun
is. So a recent part is asked as the table's last so many days (``_last_days``).
Any answer takes about 5 seconds, the whole of these series about a minute.
Every series is baked (``ratesplot/data/statbank/``); a drawing asks for the
last two months of the two rates still published, in one request, and reads the
two before them from their bake alone.
"""
from __future__ import annotations

import csv
import io

import pandas as pd

from .baked import frame_with_recent_part, read_series
from .config import DATE_COLUMN, RECENT_PART_UNREVISED, STATBANK_DATA_URL
from .http import dk_get

# The baked files, ``ratesplot/data/statbank/CODE.csv``, and the table of every series read.
STATBANK_BAKED_SOURCE = "statbank"
STATBANK_RATES_TABLE = "DNRENTD"
DISCOUNT_RATE = "ODKNAA"
CERTIFICATES_RATE = "OIBNAA"
PRE_DESTR = "PDRNAA"
DESTR = "DESNAA"
# The last day of pre-DESTR: DESTR took its place, so it has stopped.
PRE_DESTR_STOPPED = pd.Timestamp("2022-03-31")
# The series read, each with its first day and its last, or None where it goes on (a value outside them is the table's
# filling, not a figure).
SERIES_DAYS: dict[str, tuple[pd.Timestamp, pd.Timestamp | None]] = {
    DISCOUNT_RATE: (pd.Timestamp("1987-08-03"), None),
    CERTIFICATES_RATE: (pd.Timestamp("1992-04-01"), None),
    PRE_DESTR: (pd.Timestamp("2017-03-01"), PRE_DESTR_STOPPED),
    DESTR: (pd.Timestamp("2022-04-01"), None),
}
STATBANK_SERIES_READ = tuple(SERIES_DAYS)
# The two still published that a drawing asks for, in one request.
_LIVE_RATES = (CERTIFICATES_RATE, DESTR)
# The words of the table's query: Denmark, daily rates in percent.
_COUNTRY = "DK"
_DAILY_RATE = "E"
# A day without a figure.
_NO_VALUE = ".."
# How long to wait for an answer of the whole table (about 70 seconds, measured 2026-12-10).
_WHOLE_TIMEOUT_SECONDS = 300
# A recent part's days are counted up to the next ten, with this many to spare, so the same request serves a week or two.
_SPARE_DAYS = 5


def parse_statbank(text: str, codes: tuple[str, ...]) -> pd.DataFrame:
    """Return series ``codes`` of table DNRENTD from its CSV: a column each, every day dated by itself, in percent.

    A row a series and day: ``LAND;OPGOER;INSTRUMENT;TID;INDHOLD`` by code,
    in the query's order of the variables, the day as ``2026M12D09``, the
    value with a decimal point, ``..`` for none. A day outside a series' own
    (``SERIES_DAYS``), where the table gives 0, is left out, as is a day none
    of ``codes`` has a figure for. Another series, or a row that is not a
    daily rate, is an error.
    """
    rows = csv.DictReader(io.StringIO(text.lstrip("\ufeff")), delimiter=";")
    wanted = {"INSTRUMENT", "OPGOER", "TID", "INDHOLD"}
    if rows.fieldnames is None or not wanted <= set(rows.fieldnames):
        raise ValueError(f"expected Statistics Denmark's table {STATBANK_RATES_TABLE} as CSV, its columns {sorted(wanted)}, found {rows.fieldnames}")
    found: dict[str, dict[pd.Timestamp, float]] = {code: {} for code in codes}
    for row in rows:
        if row["INSTRUMENT"] not in found or row["OPGOER"] != _DAILY_RATE:
            raise ValueError(f"expected {', '.join(codes)} of table {STATBANK_RATES_TABLE}, daily rates, found {row['INSTRUMENT']} {row['OPGOER']}")
        if row["INDHOLD"] == _NO_VALUE:
            continue
        day = pd.to_datetime(row["TID"], format="%YM%mD%d")
        first, last = SERIES_DAYS[row["INSTRUMENT"]]
        if day >= first and (last is None or day <= last):
            found[row["INSTRUMENT"]][day] = float(row["INDHOLD"])
    frame = pd.DataFrame({code: pd.Series(values, dtype=float) for code, values in found.items()})
    frame.index = pd.DatetimeIndex(frame.index, name=DATE_COLUMN)
    return frame.sort_index()


def _last_days(start: pd.Timestamp) -> str:
    """The table's words for its last days back to ``start`` at least: "(-n+50)", its last fifty.

    The business days from ``start`` to today and a few to spare, up to the
    next ten. The table lists Danish business days, which are fewer.
    """
    days = len(pd.bdate_range(start, pd.Timestamp.today())) + _SPARE_DAYS
    return f"(-n+{-(-days // 10) * 10})"


def statbank_download(codes: tuple[str, ...], start: pd.Timestamp | None = None) -> pd.DataFrame:
    """Ask Statistics Denmark for series ``codes`` of its table DNRENTD (``parse_statbank``), from ``start`` (its last days, ``_last_days``) or whole."""
    params = {
        "lang": "en", "valuePresentation": "Code", "LAND": _COUNTRY, "OPGOER": _DAILY_RATE, "INSTRUMENT": ",".join(codes),
        "Tid": "*" if start is None else _last_days(start),
    }
    url = STATBANK_DATA_URL.format(table=STATBANK_RATES_TABLE)
    answer = dk_get(url, params, timeout=_WHOLE_TIMEOUT_SECONDS) if start is None else dk_get(url, params)
    frame = parse_statbank(answer.content.decode("utf-8-sig"), codes)
    return frame if start is None else frame.loc[frame.index >= start]


def _live_rates() -> pd.DataFrame:
    """The certificates' rate and DESTR: their bakes, then their last two months, from one request (``baked.frame_with_recent_part``): set or observed, not revised."""
    return frame_with_recent_part(
        STATBANK_BAKED_SOURCE, _LIVE_RATES, f"Statistics Denmark {STATBANK_RATES_TABLE}",
        lambda start: statbank_download(_LIVE_RATES, start), RECENT_PART_UNREVISED,
    )


def _from_bake(code: str) -> pd.Series:
    """A series whose days drawn are long past, from its bake alone, with no request; asked for whole if it is not baked."""
    baked = read_series(STATBANK_BAKED_SOURCE, code)
    return (statbank_download((code,))[code] if baked is None or baked.empty else baked).dropna()


def policy_rates() -> tuple[pd.Series, pd.Series]:
    """Return the Nationalbank's discount rate, to the day before its certificates of deposit began, and the certificates' rate from 1992-04-01."""
    certificates = _live_rates()[CERTIFICATES_RATE].dropna()
    discount = _from_bake(DISCOUNT_RATE)
    return discount.loc[discount.index < certificates.index[0]], certificates


def overnight_rates() -> tuple[pd.Series, pd.Series]:
    """Return pre-DESTR, to the day before DESTR began, and DESTR from 2022-04-01."""
    destr = _live_rates()[DESTR].dropna()
    trial = _from_bake(PRE_DESTR)
    return trial.loc[trial.index < destr.index[0]], destr

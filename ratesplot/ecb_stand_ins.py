"""The ECB's series from other sources, for the daily job on a day the ECB does not answer (54.33).

From 2026-12-17 to 12-22 the ECB's API failed the job on five days of six,
and the series asked after the failure (33 to 47 of 48) kept the day before's
values. Terry, 2026-12-22 (decision 237): "Use your judgement as to the most
effective means of acquiring the data in a timely manner, even a combination
of different tactics, look for other sources, etc."

The copies, each measured against the bake 2026-12-22:

* the mortgage rates and the yearly debt (flows MIR and GFS): DBnomics's copy
  of the ECB's own data, all 44 series in two requests of 1 to 4 s; its 10,521
  values the bake's, none missing on either side;
* €STR: FRED's ECBESTRVOLWGTTRMDMNRT, its 1,851 values the bake's, to the same day;
* the main refinancing rate: FRED's ECBMRRFR, which gives each day's rate, so
  the days it changed are read from it; 48 of the bake's 49 dates, the other
  announced but still to come.

A stand-in only adds values after the bake's last date (``_extended``): a
copy may be older than the bake (DBnomics's was made on 12-03 and 12-15),
so a value it gives otherwise is not known to be a revision; the ECB's own
next answer brings those. One that differs from the bake over their last
values in common is refused. A series that has stopped needs none: its bake
is whole. A drawing uses none of this: when the ECB does not answer, it draws
the bake, a day old at most.
"""

from __future__ import annotations

from collections.abc import Iterable

import pandas as pd

from .baked import read_series
from .config import DBNOMICS_SERIES_URL
from .de_data import ECB_BAKED_SOURCE, _period_end
from .http import de_get, fetch_fred_csv
from .rates import DE_EONIA, DE_ESTR, DE_POLICY_FIXED, DE_POLICY_MINIMUM_BID

# DBnomics gives the ECB's numbers without their multiplier: the debt's millions, the rates as they are.
_DBNOMICS_MULTIPLIERS = {"GFS": 1_000_000, "MIR": 1}
_FRED_COPIES = {".".join(DE_ESTR[:2]): "ECBESTRVOLWGTTRMDMNRT", ".".join(DE_POLICY_FIXED[:2]): "ECBMRRFR"}
_CHANGES_ONLY = (".".join(DE_POLICY_FIXED[:2]),)  # the ECB lists the days it changed, FRED every day
_STOPPED = (".".join(DE_EONIA[:2]), ".".join(DE_POLICY_MINIMUM_BID[:2]))
_COMPARED = 12  # the last values in common that must be equal


def _extended(code: str, held: pd.Series, copy: pd.Series) -> pd.Series:
    """``held`` (the bake) with the values ``copy`` has after its last date; ValueError if their last values in common differ."""
    held, copy = held.dropna(), copy.dropna().sort_index()
    shared = held.index.intersection(copy.index)[-_COMPARED:]
    differ = [day for day in shared if abs(held[day] - copy[day]) > 1e-9 * max(abs(held[day]), 1.0)]
    if len(shared) < min(_COMPARED, len(held) // 2) or len(differ) > 1:  # one: the last month, revised with the next
        raise ValueError(f"the copy of {code} differs from the bake on {len(differ)} of their last {len(shared)} dates in common; not used")
    return _with_newer(code, held, copy.loc[copy.index > held.index[-1]])


def _changes_extended(code: str, held: pd.Series, copy: pd.Series) -> pd.Series:
    """``held``, a rate on the days it changed, with the changes in ``copy`` (the rate on each day) after its last date; ValueError if they differ before it."""
    held, copy = held.dropna(), copy.dropna().sort_index()
    each_day = held.reindex(pd.date_range(held.index[0], max(held.index[-1], copy.index[-1]))).ffill()
    known = copy.loc[copy.index <= held.index[-1]]
    if known.empty or not known.eq(each_day.reindex(known.index)).all():
        raise ValueError(f"the copy of {code} differs from the bake; not used")
    newer = copy.loc[copy.index > held.index[-1]]
    return _with_newer(code, held, newer.loc[newer.ne(newer.shift(fill_value=held.iloc[-1]))])


def _with_newer(code: str, held: pd.Series, newer: pd.Series) -> pd.Series:
    return pd.concat([held, newer]).rename_axis(held.index.name).rename(held.name if held.name is not None else code)


def _dbnomics(codes: list[str]) -> dict[str, pd.Series]:
    """DBnomics's copy of the ECB's series ``codes`` (``FLOW.KEY``, of one flow), in the bake's units and dates."""
    flow = codes[0].split(".", 1)[0]
    ids = ",".join("ECB/" + code.replace(".", "/", 1) for code in codes)
    answer = de_get(DBNOMICS_SERIES_URL, {"series_ids": ids, "observations": "1", "limit": "1000"}).json()
    found = {}
    for series in answer["series"]["docs"]:
        values = pd.to_numeric(pd.Series(series["value"], index=pd.DatetimeIndex([_period_end(period) for period in series["period"]])), errors="coerce")
        found[f"{flow}.{series['series_code']}"] = values.dropna() * _DBNOMICS_MULTIPLIERS[flow]
    return found


def _fred(code: str, held: pd.Series) -> pd.Series:
    """FRED's copy of ``code``, its last months."""
    frame = fetch_fred_csv(_FRED_COPIES[code], since=held.index[-1] - pd.DateOffset(months=3))
    values = pd.to_numeric(frame.iloc[:, 1], errors="coerce")
    return pd.Series(values.to_numpy(), index=pd.DatetimeIndex(pd.to_datetime(frame.iloc[:, 0])))


def stand_ins(codes: Iterable[str]) -> dict[str, tuple[pd.Series, str] | Exception]:
    """Each of the ECB's series ``codes`` (``FLOW.KEY``) from its stand-in, and what that is; the failure where it has none, or it failed."""
    found: dict[str, tuple[pd.Series, str] | Exception] = {}
    flows: dict[str, list[str]] = {}
    for code in codes:
        flows.setdefault(code.split(".", 1)[0], []).append(code)
    for flow, wanted in flows.items():
        copies: dict[str, pd.Series] | Exception = {}
        if flow in _DBNOMICS_MULTIPLIERS:
            try:
                copies = _dbnomics(wanted)
            except Exception as failure:  # noqa: BLE001 - reported with each of its series
                copies = failure
        for code in wanted:
            held = read_series(ECB_BAKED_SOURCE, code)
            try:
                if held is None:
                    raise ValueError(f"{code} is not baked: a copy cannot be compared")
                if code in _STOPPED:
                    found[code] = held, "its bake, the series having stopped"
                elif code in _FRED_COPIES:
                    extended = _changes_extended if code in _CHANGES_ONLY else _extended
                    found[code] = extended(code, held, _fred(code, held)), f"FRED's {_FRED_COPIES[code]}"
                elif isinstance(copies, Exception):
                    raise copies
                elif code in copies:
                    found[code] = _extended(code, held, copies[code]), "DBnomics's copy of the ECB's"
                else:
                    raise ValueError(f"no copy of {code} is known")
            except Exception as failure:  # noqa: BLE001 - that series' own failure
                found[code] = failure
    return found

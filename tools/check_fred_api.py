"""FRED's API against the bake (batch 54.20, decision 232): the program's reader proved on every baked FRED series.

Each series in ``ratesplot/data/fred/`` is asked whole of FRED's API through
the program's own reader (``http.fetch_fred_csv``, with the user's key) and
compared with its bake, row for row over the bake's span: the same dates,
the same dates without a value, the same floats. Values after the bake's
last date are new, and only counted. A difference is listed with its dates:
a revision since the bake, perhaps, which the daily job takes as one.

``--cache DIR``: also against the graph CSV's answers kept by the regression
set in DIR (``regress_charts.py --cache``, one pickle per request), frame
for frame over each kept answer's span, the columns' types too.

``--notes``: each series' notes read from FRED's API, those that say
"Copyright" or "©" listed (FRED's terms: a third-party copyrighted series
used beyond personal use needs its owner's permission).

Needs a FRED API key of the user's own (``FRED_API_KEY``). Network: one
request a series, 0.55 s apart (FRED's limit, ``http.FRED_API_SPACING_SECONDS``),
about a minute; with --notes, as long again. Exit 1 if a series differs.

    python tools/check_fred_api.py [--cache out/cache_b143jp] [--notes]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import pickle
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ratesplot import baked, http  # noqa: E402
from ratesplot.config import DATE_COLUMN  # noqa: E402
from ratesplot.us_data import FRED_BAKED_SOURCE  # noqa: E402

FRED_SERIES_URL = "https://api.stlouisfed.org/fred/series"
# A difference smaller than this part of the value is in the float's last digits, as one source writes them (the API's
# "54.94911999999999" for the graph CSV's "54.94912"), not a revision.
DIGITS_ONLY = 1e-13


def baked_codes() -> list[str]:
    """Every series baked under ``ratesplot/data/fred/``."""
    return sorted(path.stem for path in (baked.DATA_FOLDER / FRED_BAKED_SOURCE).glob("*.csv"))


def same_over(bake: pd.Series, live: pd.Series) -> list[str]:
    """How ``live`` differs from ``bake`` over the bake's span (dates, dates without a value, values); empty if it does not."""
    last = bake.index[-1]
    live = live.loc[live.index <= last]
    problems = []
    missing, extra = bake.index.difference(live.index), live.index.difference(bake.index)
    if len(missing):
        problems.append(f"{len(missing)} dates of the bake not in the API's answer ({missing[0]:%Y-%m-%d} ...)")
    if len(extra):
        problems.append(f"{len(extra)} dates in the API's answer not in the bake ({extra[0]:%Y-%m-%d} ...)")
    both = bake.index.intersection(live.index)
    left, right = bake.loc[both], live.loc[both].astype(float)
    blank = left.isna() != right.isna()
    if blank.any():
        problems.append(f"{int(blank.sum())} dates blank in one only ({both[blank.to_numpy()][0]:%Y-%m-%d} ...)")
    valued = left.notna() & right.notna()
    differ = valued & (left != right)
    if differ.any():
        days = both[differ.to_numpy()]
        relative = float(((left - right).abs() / left.abs()).loc[days].max())
        problems.append(f"{len(days)} values differ, {days[0]:%Y-%m-%d} to {days[-1]:%Y-%m-%d} "
                        f"(first: bake {float(left.loc[days[0]])!r}, API {float(right.loc[days[0]])!r}; "
                        f"at most {relative:.1e} of the value{', the last digits only' if relative < DIGITS_ONLY else ''})")
    return problems


def against_kept(cache: Path, code: str, frame: pd.DataFrame) -> str | None:
    """How the API's ``frame`` differs from the graph CSV's whole answer kept in ``cache`` (over its span, types too); None if the same or none kept."""
    path = cache / (hashlib.sha1(repr(("fred", code)).encode()).hexdigest() + ".pkl")
    if not path.exists():
        return None
    kept = pickle.loads(path.read_bytes())
    last = kept[DATE_COLUMN].iloc[-1]
    part = frame.loc[frame[DATE_COLUMN] <= last].reset_index(drop=True)
    if part.equals(kept.reset_index(drop=True)):
        return "same"
    if list(part.dtypes) != list(kept.dtypes):
        return f"types differ: graph CSV {list(map(str, kept.dtypes))}, API {list(map(str, part.dtypes))}"
    return f"differs over the kept span (to {last:%Y-%m-%d}): {len(part)} rows against {len(kept)}"


def notes_of(code: str, key: str) -> str:
    """Series ``code``'s notes, from FRED's API (one request, paced as the reader's)."""
    pause = http._fred_api_last + http.FRED_API_SPACING_SECONDS - time.monotonic()
    if pause > 0:
        time.sleep(pause)
    http._fred_api_last = time.monotonic()
    query = urllib.parse.urlencode({"series_id": code, "api_key": key, "file_type": "json"})
    with urllib.request.urlopen(f"{FRED_SERIES_URL}?{query}", timeout=60) as response:
        found = json.loads(response.read()).get("seriess") or [{}]
    return found[0].get("notes") or ""


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--cache", type=Path, help="the regression set's cache of requests, for the graph CSV's answers")
    parser.add_argument("--notes", action="store_true", help="list the series whose notes say Copyright")
    args = parser.parse_args()
    key = http.fred_api_key()
    if key is None:
        print(f"No FRED API key: set the environment variable {http.FRED_KEY_VARIABLE}.")
        return 2
    codes = baked_codes()
    print(f"{len(codes)} baked FRED series, each asked whole of FRED's API")
    differing, newer, kept_same, kept_other = 0, 0, 0, []
    with http.drawing_downloads():
        for code in codes:
            bake = baked.read_series(FRED_BAKED_SOURCE, code)
            try:
                frame = http.fetch_fred_csv(code)
            except Exception as failure:  # noqa: BLE001 - reported, the others go on
                print(f"FAIL {code}: {type(failure).__name__}: {failure}")
                differing += 1
                continue
            live = frame.set_index(DATE_COLUMN)[code]
            problems = same_over(bake, live)
            added = int((live.index > bake.index[-1]).sum())
            newer += added
            print(f"{'ok  ' if not problems else 'DIFF'} {code}: {len(bake)} rows to {bake.index[-1]:%Y-%m-%d}"
                  f"{f', {added} newer' if added else ''}{''.join(f'; {each}' for each in problems)}")
            differing += bool(problems)
            if args.cache is not None:
                said = against_kept(args.cache, code, frame)
                if said == "same":
                    kept_same += 1
                elif said is not None:
                    kept_other.append(f"{code}: {said}")
    print(f"{len(codes) - differing} of {len(codes)} as baked over the bake's span; {newer} newer values")
    if args.cache is not None:
        print(f"Against the graph CSV's answers kept in {args.cache}: {kept_same} the same, frame for frame")
        for line in kept_other:
            print(f"  {line}")
    if args.notes:
        marked = []
        for code in codes:
            notes = notes_of(code, key)
            if "copyright" in notes.lower() or "©" in notes:
                where = max(notes.lower().find("copyright"), notes.find("©"))
                marked.append(f"{code}: ...{' '.join(notes[max(where - 80, 0): where + 160].split())}...")
        print(f"Notes saying Copyright: {len(marked)} of {len(codes)}")
        for line in marked:
            print(f"  {line}")
    return 1 if differing else 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Check the coverage warning's inputs (``plotting.inputs_earliest``), batch 50.5, decision 194.

The warning that a chart's Start comes before a curve's first figure named each nation's debt, GDP and interest even
when they were not drawn (--no-debt --no-gdp: France's and Japan's named both). So, for every nation, with no network:

* every name of its list is a yield's or names debt, GDP or interest (``plotting._COVERAGE_MEASURES``), so a new
  nation's input under another word would show here;
* the defaults (debt, GDP and interest drawn): its debt and GDP named;
* --no-debt --no-gdp --no-interest: no name of debt, GDP or interest, its yields kept;
* each measure alone: its names kept, the other two's left out;
* -r with --no-gdp: GDP kept, being the divisor;
* --own-revenue: the government's revenue named, being the divisor, and nowhere else (batch 58.1).

    python tools/check_coverage.py

Exit status 0 only if every check passes.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from ratesplot.cli import parse_args  # noqa: E402
from ratesplot.config import TRUE_NATIONS  # noqa: E402
from ratesplot.plotting import _COVERAGE_MEASURES, inputs_earliest  # noqa: E402

_WORDS = [word for word, _field in _COVERAGE_MEASURES]


def _named(name: str) -> set[str]:
    """The measures a name names, by the words before its bracket."""
    return {word for word in _WORDS if word in name.split(" (")[0].lower()}


def main() -> int:
    results: list[bool] = []

    def check(name: str, ok: bool, detail: object = "") -> None:
        results.append(bool(ok))
        if not ok:
            print(f"  FAIL {name}: {detail}")

    yields = "--yields:1m,3m,1y,2y,3y,5y,10y,20y,30y,r30"
    lines = {
        "every": [yields, "--debt", "--gdp", "--interest"],
        "none": [yields],
        "debt": [yields, "--debt"],
        "gdp": [yields, "--gdp"],
        "interest": [yields, "--interest"],
        "relative": [yields, "-r", "--debt", "--interest"],
        "own": [yields, "--own", "--debt", "--interest"],
    }
    nations = ",".join(nation.codes[0] for nation in TRUE_NATIONS)
    configs = {label: parse_args(["--nations:" + nations, "-s:1600", *tokens]) for label, tokens in lines.items()}
    for nation in TRUE_NATIONS:
        every = inputs_earliest(nation.key, configs["every"].for_nation(nation.key))
        named = set().union(*map(_named, every)) if every else set()
        check(f"{nation.name}, all three drawn: its debt and GDP named", {"debt", "gdp"} <= named, every)
        odd = [name for name in every if not _named(name) and "yield" not in name.lower()]
        check(f"{nation.name}: each name a yield's or a measure's", not odd, odd)
        for label in ("none", "debt", "gdp", "interest"):
            kept = inputs_earliest(nation.key, configs[label].for_nation(nation.key))
            drawn = set() if label == "none" else {label}
            wrong = [name for name in kept if _named(name) and not (_named(name) & drawn)]
            lost = [name for name in every if (not _named(name) or _named(name) & drawn) and name not in kept]
            check(f"{nation.name}, {label}: no measure not drawn named", not wrong, wrong)
            check(f"{nation.name}, {label}: the yields and the measures drawn kept", not lost, lost)
        relative = inputs_earliest(nation.key, configs["relative"].for_nation(nation.key))
        gdp = [name for name in every if "gdp" in _named(name)]
        check(f"{nation.name}, -r without --gdp: GDP kept, its divisor", all(name in relative for name in gdp), gdp)
        own = inputs_earliest(nation.key, configs["own"].for_nation(nation.key))
        check(f"{nation.name}, --own: its revenue named, its divisor, and not elsewhere", any("revenue" in name for name in own) and not any("revenue" in name for name in (*every, *relative)), own)

    print(f"[coverage] {sum(results)} of {len(results)} checks passed")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())

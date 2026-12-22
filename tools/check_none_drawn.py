#!/usr/bin/env python3
"""Check which charts warn that they draw no mortgage rate (batch 54.35, decision 241), with no network.

Terry, 2026-12-22, of Japan's and Australia's "Warning: no mortgage rate on the Japanese chart: none is drawn for it
(no source on a host the program asks)", written at every drawing once the mortgage rates were on by default (9.50):
"Quiet it". So, for each of the fifteen nations' charts:

* the factory settings (the line naming the nation alone): no chart warns of a mortgage rate;
* the mortgage rates named (--mortgages, --mo:LIST, a nation's own list): Japan and Australia warned, "none is drawn
  for it", the others not;
* a list naming none of a nation's terms (--mo:5, Canada's alone): every other nation with terms warned that none of
  its terms is chosen, as before.

The rates themselves are not read: ``rates.mortgage_rate`` and ``rates.with_followed`` stand in, and the policy rates,
inflation and the spreads are left out, so only what is drawn and what is said is checked.

    python tools/check_none_drawn.py

Exit status 0 only if every check passes.
"""
from __future__ import annotations

import contextlib
import io
import sys
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402

from ratesplot import rates  # noqa: E402
from ratesplot.cli import sort_tokens  # noqa: E402
from ratesplot.config import NATIONS  # noqa: E402
from ratesplot.options import config_from_choices, drawn_config  # noqa: E402

NONE_AT_ALL = {"jp", "au"}  # the nations with no mortgage rate on a host the program asks (54.19)
results: list[bool] = []


def check(name: str, ok: bool, detail: object = "") -> None:
    results.append(bool(ok))
    shown = f"  [{detail}]" if not ok or detail else ""
    print(f"{'ok  ' if ok else 'FAIL'} {name}{shown}", flush=True)


def said(line: list[str], key: str) -> tuple[str, int]:
    """What nation ``key``'s chart says of its mortgage rates for ``line``, and how many it would draw."""
    config = drawn_config(config_from_choices(*sort_tokens(line)[:2]), key)
    config = replace(config, policy_rates=False, inflation=False, spreads=False, end=pd.Timestamp("2026-12-01"))
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        curves = rates.rate_curves(key, pd.DataFrame(), config)
    return "\n".join(text for text in out.getvalue().splitlines() if "mortgage" in text), len(curves)


def main() -> int:
    real = rates.mortgage_rate, rates.with_followed
    # A curve with a value, begun before the End, in place of each band's download.
    rates.mortgage_rate = lambda term, country=None, margin=0.0: SimpleNamespace(
        values=pd.Series([1.0]), first=pd.Timestamp("2000-01-01"), label=f"{country} {term}")
    rates.with_followed = lambda country, term, curve, *_args: curve
    try:
        codes = {nation.key: nation.codes[0] for nation in NATIONS}
        factory = {key: said([f"--na:{code}"], key) for key, code in codes.items()}
        check("54.35: the factory settings, each of the fifteen nations: no warning of a mortgage rate",
              len(factory) == 15 and not any(text for text, _count in factory.values()),
              {key: text for key, (text, _count) in factory.items() if text})
        check("… one band drawn for each nation with one, none for Japan and Australia",
              all(count == (0 if key in NONE_AT_ALL else 1) for key, (_text, count) in factory.items()),
              {key: count for key, (_text, count) in factory.items()})
        for line in (["--mortgages"], ["--mortgages", "--policy", "--inflation", "--yield"], ["--mo:5"]):
            named = {key: said([f"--na:{code}", *line], key)[0] for key, code in codes.items()}
            warned = {key for key, text in named.items() if "Warning: no mortgage rate" in text}
            if line == ["--mo:5"]:
                want = {key for key in codes if key != "cdn"}
                check(f"{' '.join(line)}: every nation but Canada warned (Japan's and Australia's 'none is drawn', the "
                      "others' none of their terms chosen)", warned == want, sorted(warned ^ want))
                continue
            check(f"{' '.join(line)}: the mortgage rates named, Japan and Australia warned, no other nation",
                  warned == NONE_AT_ALL and all("none is drawn for it" in named[key] for key in NONE_AT_ALL),
                  {key: named[key] for key in warned | NONE_AT_ALL})
        own = said(["--na:jp", "--jp:mo:none"], "jp")[0]
        check("Japan's own list of none: nothing named, nothing said", own == "", own)
    finally:
        rates.mortgage_rate, rates.with_followed = real
    print(f"[none_drawn] {sum(results)} of {len(results)} checks passed")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())

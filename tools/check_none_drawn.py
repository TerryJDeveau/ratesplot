#!/usr/bin/env python3
"""Check which charts warn that they draw no mortgage rate or spread, name their price index, and leave out a yield they have no figure of (54.35, 54.26, 54.21, 59.3), with no network.

Terry, 2026-12-22, of Japan's and Australia's "Warning: no mortgage rate on the Japanese chart: none is drawn for it
(no source on a host the program asks)", written at every drawing once the mortgage rates were on by default (9.50):
"Quiet it". So, for each of the thirty nations' charts:

* the factory settings (the line naming the nation alone): no chart warns of a mortgage rate;
* the mortgage rates named (--mortgages, --mo:LIST, a nation's own list): Japan and Australia warned, "none is drawn
  for it", the others not;
* a list naming none of a nation's terms (--mo:5, Canada's alone): every other nation with terms warned that none of
  its terms is chosen, as before.

Then the spreads (54.26, decision 233: "no spread on the Italian chart: no spread chosen is of two of its yield terms
(10y)", on each nation with the 10-year alone, whenever spreads were chosen for others): --spreads with a pair no nation
has both terms of warns every nation with two market terms or more, and none with fewer. And --cpi:sa's note (54.21, the
UK's words on every chart without an adjusted index): each nation's own name, the ONS's words the UK's alone, and the
reason "Seas. adj." is greyed names the UK only where it is the only nation ticked.

Last, the yields (59.3; Terry, 2026-12-30: "Leave it out"): on made-up figures, one with none in the dates drawn is
neither drawn nor named, by any nation's own drawer, and comes back with its first figure. The United States' come as
one table, where the 1-month's column is blank before 2001-07 and was named all the same.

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

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402

from ratesplot import frontend, plotting, rates  # noqa: E402
from ratesplot.cli import sort_tokens  # noqa: E402
from ratesplot.config import (  # noqa: E402
    DATE_COLUMN, MADE_UP_TERMS, SEASONALLY_ADJUSTED_NATIONS, TRUE_NATIONS, YIELD_TERMS, PlotConfig, nation_by_key,
)
from ratesplot.options import config_from_choices, drawn_config  # noqa: E402

NONE_AT_ALL = {"jp", "au", "kr", "cn", "nz", "is", "eu"}  # the nations with no mortgage rate on a host the program asks (54.19)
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


def check_spreads(codes: dict[str, str]) -> None:
    """54.26: no warning of spreads for a nation that can have none."""
    terms = {nation.key: [term for term in nation.yield_terms if term not in MADE_UP_TERMS] for nation in TRUE_NATIONS}
    warned = {}
    for key in codes:
        # A list of none of its own pairs, as a list for every chart leaves it (Spain has no 2-year; none a 1-month 20-year pair of these).
        config = replace(drawn_config(config_from_choices(*sort_tokens([f"--na:{codes[key]}", "--spreads"])[:2]), key), spread_pairs=(("x", "y"),))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            curves = rates.yield_spreads(key, pd.DataFrame(), config)
        warned[key] = "Warning: no spread" in out.getvalue()
        if curves:
            warned[key] = None
    alone = {key for key, own in terms.items() if len(own) < 2}
    check("54.26: no spread chosen of its terms: warned, but not a nation with the 10-year alone (Italy, the Netherlands, "
          "Finland, Ireland, Denmark, Norway, South Korea, Poland, Czechia, the European Union)", alone == {"it", "nl", "fi", "ie", "dk", "no", "kr", "pl", "cz", "eu"}
          and warned == {key: key not in alone for key in codes}, warned)


def check_adjusted_note(codes: dict[str, str]) -> None:
    """54.21: the note of an index not seasonally adjusted names the chart's nation."""
    index = pd.Series([100.0, 101.0], index=pd.to_datetime(["2026-10-01", "2026-11-01"]), name="made up")
    real, plotting.consumer_prices = plotting.consumer_prices, lambda _key, adjusted=False: index
    notes = {}
    try:
        for key, code in codes.items():
            config = drawn_config(config_from_choices(*sort_tokens([f"--na:{code},ca", "--cpi:sa", "-s:2026-10-01", "--e:2026-11-15"])[:2]), key)
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                plotting._price_index(key, config)
            notes[key] = " ".join(line.strip() for line in out.getvalue().splitlines() if "seasonally adjusted" in line)
    finally:
        plotting.consumer_prices = real
    adjusted = set(SEASONALLY_ADJUSTED_NATIONS)
    check("54.21: --cpi:sa: no note on the Canadian, U.S. and German charts", all((not notes[key]) == (key in adjusted) for key in codes), notes)
    check("... the ONS's words on the UK's chart alone, each other's note its own nation's",
          {key for key, note in notes.items() if "ONS" in note or "UK" in note} == {"uk"}
          and all(f"on the {nation_by_key(key).adjective} chart" in note for key, note in notes.items() if key != "uk" and key not in adjusted), notes)
    boxes = {key: name for name, key in frontend.nation_boxes().items()}
    reasons = {}
    for ticked in (("uk",), ("fr",), ("uk", "fr"), ("uk", "de")):
        flags = {name: key in ticked for key, name in boxes.items()} | {"cpi": True}
        reasons[ticked] = frontend.idle_control_reasons(flags).get("cpi-adjustment", "")
    check("... Seas. adj.'s reason names the UK only where it alone is ticked; not greyed beside Germany",
          "the UK is the only" in reasons[("uk",)] and all("Canadian, U.S. and German charts only" in reasons[ticked] for ticked in (("fr",), ("uk", "fr")))
          and not reasons[("uk", "de")], reasons)


def check_blank_yields() -> None:
    """59.3: a yield with no figure in the dates drawn is no line, so the legend can't name it."""
    days = pd.date_range("1999-01-01", "2002-12-31", freq="D", name=DATE_COLUMN)
    wrong = {}
    for country in plotting.COUNTRIES:
        if country.key not in {nation.key for nation in TRUE_NATIONS}:
            continue
        chosen = tuple(term for term in nation_by_key(country.key).yield_terms if term not in MADE_UP_TERMS)
        terms = [YIELD_TERMS[term] for term in chosen]
        frame = pd.DataFrame({name: 5.0 for name in terms}, index=days)
        frame.loc[:"2001-07-30", terms[0]] = float("nan")
        config = replace(PlotConfig(), include_yield=True, yield_terms=chosen)
        table = frame.reset_index() if country.key == "us" else frame  # FRED's has its dates in a column
        named = {}
        for end in ("2001-07-30", "2001-07-31"):
            axes = Figure().subplots()
            lines = country.draw_yield_lines(axes, table, replace(config, start=pd.Timestamp("2000-01-01"), end=pd.Timestamp(end)))
            blank = sum(not np.isfinite(np.asarray(line.get_ydata(), dtype=float)).any() for line in axes.get_lines())
            named[end] = [line.get_label() for line in lines], blank
        labels = {end: [plotting.yield_label(name, country.key, pd.Timestamp("2000-01-01"), pd.Timestamp(end)) for name in terms] for end in named}
        if named != {"2001-07-30": (labels["2001-07-30"][1:], 0), "2001-07-31": (labels["2001-07-31"], 0)}:
            wrong[country.key] = named
    check("59.3: each nation's yield with no figure in the dates drawn: no line, so no name; with its first figure, both", not wrong, wrong or "")


def main() -> int:
    real = rates.mortgage_rate, rates.with_followed
    # A curve with a value, begun before the End, in place of each band's download.
    rates.mortgage_rate = lambda term, country=None, margin=0.0: SimpleNamespace(
        values=pd.Series([1.0]), first=pd.Timestamp("2000-01-01"), label=f"{country} {term}")
    rates.with_followed = lambda country, term, curve, *_args: curve
    try:
        codes = {nation.key: nation.codes[0] for nation in TRUE_NATIONS}
        factory = {key: said([f"--na:{code}"], key) for key, code in codes.items()}
        check("54.35: the factory settings, each of the thirty nations: no warning of a mortgage rate",
              len(factory) == 30 and not any(text for text, _count in factory.values()),
              {key: text for key, (text, _count) in factory.items() if text})
        check("… one band drawn for each nation with one, none for Japan, Australia, South Korea, China, New Zealand, Iceland and the European Union",
              all(count == (0 if key in NONE_AT_ALL else 1) for key, (_text, count) in factory.items()),
              {key: count for key, (_text, count) in factory.items()})
        for line in (["--mortgages"], ["--mortgages", "--policy", "--inflation", "--yield"], ["--mo:5"]):
            named = {key: said([f"--na:{code}", *line], key)[0] for key, code in codes.items()}
            warned = {key for key, text in named.items() if "Warning: no mortgage rate" in text}
            if line == ["--mo:5"]:
                want = {key for key in codes if key != "cdn"}
                check(f"{' '.join(line)}: every nation but Canada warned (Japan's, Australia's, South Korea's and China's 'none is "
                      "drawn', the others' none of their terms chosen)", warned == want, sorted(warned ^ want))
                continue
            check(f"{' '.join(line)}: the mortgage rates named, Japan, Australia, South Korea, China, New Zealand and Iceland warned, no other nation",
                  warned == NONE_AT_ALL and all("none is drawn for it" in named[key] for key in NONE_AT_ALL),
                  {key: named[key] for key in warned | NONE_AT_ALL})
        own = said(["--na:jp", "--jp:mo:none"], "jp")[0]
        check("Japan's own list of none: nothing named, nothing said", own == "", own)
    finally:
        rates.mortgage_rate, rates.with_followed = real
    check_spreads(codes)
    check_adjusted_note(codes)
    check_blank_yields()
    print(f"[none_drawn] {sum(results)} of {len(results)} checks passed")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())

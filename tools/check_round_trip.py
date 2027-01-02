#!/usr/bin/env python3
"""Check that the window's and the page's command line, and the web address the window writes, draw what the line they came from draws; offline, in seconds.

The window and the web page read a command line into their controls
(``frontend.starting_choices``) and write their controls back as a command
line (``options.command_line_tokens``): the one they show, and the page's
address. For each combination of nations and lists below, the written line
must draw the same charts (``options.drawn_config`` for each nation drawn)
as the line it came from. No data is fetched and nothing is drawn.

Found wanting on 2026-10-07: 91 of 192 combinations did not hold. A list of
which a nation could draw nothing (Canada's view of ``--yields:7,20``) was
read back as that nation's default; such a list was then written after a
nation's code, which the parser refuses; and a nation with its own default
(Germany's 2 5 10 30) had its list shortened to a removal counted from the
default for every chart. The last two were fixed first. The first was
Terry's to decide (2026-10-07: "plot no yields in that case, but issue a
warning message"): that nation's field now reads "none", as its chart draws
(``options.NONE_ITEM``), and every combination must hold.

Usage (from the project root)::

    python tools/check_round_trip.py                # --part 1/4 and so on, side by side

Exit code 1 if any combination does not hold.
"""

from __future__ import annotations

import argparse
import itertools
import sys
import urllib.parse
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]

import side_by_side  # noqa: E402

from ratesplot.cli import sort_tokens  # noqa: E402
from ratesplot.compare import COMPARE_KEY, compared_currency, compared_fx_reference  # noqa: E402
from ratesplot.config import NATIONS, WEB_PAGE_ADDRESS, compare_kind  # noqa: E402
from ratesplot.frontend import (  # noqa: E402
    NATION_OPTIONS, choice_values, choices_text, drawn_payloads, level_letters, level_text, starting_choices,
)
from ratesplot.options import ADDRESS_KEY, chart_link, command_line_tokens, config_from_choices, drawn_config, nation_choice  # noqa: E402

# The lists a nation may be left none of, and the flag that draws each.
_LISTS = {"yield_terms": "include_yield", "mortgage_terms": "mortgages", "spread_pairs": "spreads", "policy_terms": "policy_rates"}

# The nations drawn, and the lists and values given: for every chart, for
# one nation, both; lists some nation has none of; removals; limits.
NATION_SETS = ("", "-c", "-u", "-c -u", "--na:gb", "--na:de", "--na:ca,gb", "--na:us,de", "--na:ca,us,gb,de")
# The four curves, drawn by default until the factory settings (batch 54.19): what a measure, a limit or a master currency acts on.
FOUR = "--gdp --debt --interest --yield"
VALUES = (
    "", "--mo", "--sp", "--y:7,20", "--y:20", "--y:3m", "--y:1m,7", "--y:2,10", "--y:3m,10,30 --no-y:30", "--yields:3m,2,5,10,30",
    "--mo:30", "--mo:5", "--mo:svr", "--mo:1-5", "--mo:30,svr", "--mo:30,5",
    "--sp:10-3m", "--sp:20-5", "--sp:7-1m", "--sp:30-2", "--sp:7-1m,10-2", "--sp:10-2,10-3m,30-10",
    "--us:y:7 --y:20", "--cdn:y:2 --y:7", "--y:7,20 --uk:y:10", "--y:1,7 --cdn:y:3m --uk:y:5",
    "--us:no-y:30 --y:2,30", "--uk:no-y:20 --y:10,20", "--ger:no-y:2 --y:2,10 --us:y:1m",
    "--uk:mo:2f --mo:30", "--mo:15 --cdn:mo:prime --ger:mo:over10", "--y:20,30 --mo:svr,5-10",
    "--ger:sp:30-2 --sp:10-3m", "--sp:20-10 --cdn:sp:10-3m", "--sp:30-10 --us:sp:7-1m", "--y:7 --mo:15 --sp:7-1m",
    "--max:6 --us:max:8", f"{FOUR} --uk:top:5t --ger:top:4t", f"{FOUR} -r --uk:top:150%", "--d:fpm --y:7",
    # A nation's own list of none (2026-10-07), alone, with every nation's, and with a list for every chart.
    "--cdn:y:none", "--cdn:y:none --us:y:none", "--uk:y:none --y:7", "--ger:mo:none --mo", "--us:mo:none --mo:30,5",
    "--cdn:sp:none --sp:10-2", "--cdn:mo:none --us:mo:none --uk:mo:none --ger:mo:none --mo",
    # The prime margin (batch 9.4): for every chart, for one nation, with a list that leaves prime out.
    "--prime:0.5", "--cdn:prime:-0.25", "--us:prime:1 --mo:30,prime", "--mo:5 --prime:0.5", "--prime:0.5 --cdn:mo:5v",
    # A margin for every chart names its term on the charts that have it only: the UK keeps its own default (2026-10-21).
    "--nations:ca,gb --prime:0.5",
    # The UK tracker's margin (batch 9.5): for every chart, for the UK, with a list that leaves it out, beside --prime.
    "--nations:gb --tracker:1.25", "--nations:gb --uk:mo:svr,tracker --uk:tracker:0.5", "--nations:gb --mo:svr --tracker:1",
    "--nations:ca,gb --prime:0.5 --uk:tracker:2",
    # The policy terms (batch 9.1): for every chart, for one nation, a nation's own none.
    "--po", "--po:market", "--po:target,market", "--us:po:market", "--po:market --cdn:po:target,market",
    "--uk:po:none --po", "--po:target --ger:po:market --mo",
    # The aggregate debts (batch 10.4): for every chart, for the UK, both; with the levels and
    # without debt, where they draw nothing; with a measure.
    "--agg:gross,net", "--agg:net", "--uk:agg:net", "--uk:agg:gross,net --agg:net", "--agg:net --d:f",
    "--agg:net --no-debt", "--uk:agg:net -r",
    # Japan's and Australia's at market value (batch 54.37): for every chart, for one nation, beside the UK's net, with a level.
    "--nations:jp,au --debt --agg:market", "--nations:jp,au --debt --jp:agg:gross,market", "--nations:gb,jp --debt --agg:net,market",
    "--nations:ca,jp --debt --agg:market --aus:agg:market", "--nations:jp,au --aus:agg:market --d:f",
    # Fifteen more nations' (batch 54.55), the UK's three; and the two compared, with what acts on each and what doesn't.
    "--nations:gb --debt --uk:agg:gross,net,market", "--nations:us,de --debt --agg:gross,market -r", "--nations:ca,se --swe:agg:market --debt", "--nations:ch --ch:agg:market --debt --ch:d:f",
    "--com:market", "--com:market --compare-r", "--com:market --compare-p --compare-c", "--com:market --base-total", "--com:market --base:gb --ttm", "--com:market --reg:2 --no-da", "--com:market --master:cad",
    "--com:gap", "--com:gap --base:de", "--com:gap --base-total", "--com:gap --ttm", "--com:gap --compare-r", "--com:gap --reg:2", "--com:gap --no-pro --no-da",
    # The levels for one nation (batch 10.5): alone, beside those for every chart, by --interest, the UK's
    # "n" and its missing "p", with a curve given.
    "--cdn:d:fp", "--d:fp --uk:d:f", "--d:fn", "--us:i:f --d:fpm", "--ger:d:pm --uk:d:fn", "--d:p",
    "--cdn:d:fp --gdp", "--d:fp --cdn:i:f",
    # Top and Bottom in a currency (batch 18.3): for every chart, for one nation, a nation's own currency, two
    # currencies, per capita, a symbol typed.
    f"{FOUR} --top:USD20t", f"{FOUR} --top:EUR2t --bottom:EUR50b", f"{FOUR} --cdn:top:USD20t", f"{FOUR} --us:top:USD20t",
    f"{FOUR} --top:USD5t --bottom:CAD1t",
    f"{FOUR} -p --top:GBP100k", f"{FOUR} --uk:top:C$3t --ger:bottom:£40b",
    # The automatic refresh (batch 11.3): on, with its minutes, and greyed (its minutes then left off).
    "--au", "--au:10", "--au:10 --no-cur", "--au:10 -e:2026-09-01", "--au:15 --no-y --sp", "--au:20 --cdn:y:none",
    # The master currency (batch 30): each, a mark typed; with -r, -p and limits; with no amount drawn; its
    # nation not drawn (then left off the written line, as with one nation).
    f"{FOUR} --master:usd", f"{FOUR} --master:CAD", f"{FOUR} --master:£", f"{FOUR} --master:eur", f"{FOUR} --master:usd -r",
    f"{FOUR} --master:cad -p --top:USD100k",
    f"{FOUR} --master:gbp --us:top:40t --bottom:CAD1t", "--master:usd --no-gdp --no-debt --no-interest", "--master:eur --cdn:d:fp",
    # The inflation curve (batch 13.1): alone on the yield axis, beside the policy rate and every other rate,
    # and its "no" form.
    "--inf", "--inf --no-y", "--inf --po:target,market --mo --sp", "--no-inf --po",
    # Constant prices (batch 13.2): alone, with -p, with the master currency and a limit, greyed with no
    # right-axis curve, and its "no" form.
    f"{FOUR} --constant:own", "--na:us --debt:fn --con:own -p", "--constant:own --no-constant", "--na:ca --debt --constant:own", "--gdp --no-debt --no-interest --constant:own", "--na:us --debt --constant:own --com:debt --compare-con",  # 58.2
    f"{FOUR} --constant", f"{FOUR} --con -p", f"{FOUR} --con --master:usd --top:USD20t", "--con --no-gdp --no-debt --no-interest", "--no-con",
    # The price index (batch 13.4): unadjusted and adjusted, beside the amounts or alone, with --reg, and the
    # "no" forms; adjusted with the UK alone, which publishes none (then left off the written line), and beside it.
    "--cpi", "--cpi:sa", "--cpi --yield --reg", "--cpi:sa --no-gdp --no-debt --no-interest -p", "--no-cpi",
    "--cpi:sa --no-cpi", "--nations:gb --cpi:sa", "--nations:gb,de --cpi:sa",
    # The population (batch 13.5): beside the amounts or alone, with --reg and a tolerance (not idle with it or the
    # index alone on the right axis), under -p, and the "no" form; beside the index refused, and off again.
    "--population", "--pop --yield --reg", "--pop --no-gdp --no-debt --no-interest -p", "--pop --reg:2 --no-gdp --no-debt --no-interest",
    "--cpi --reg:2 --no-gdp --no-debt --no-interest", "--no-pop", "--cpi --pop", "--cpi:sa --no-cpi --pop",
    # The exchange rates (batch 14.2): alone, with --reg (not idle with them alone), beside the index or the
    # population, beside the amounts, with one nation (greyed, its tick written), and the "no" form.
    "--fx", "--fx --yield --reg", "--fx --cpi", "--fx --pop --reg:2", f"{FOUR} --fx",
    "--nations:ca --fx", "--fx --no-fx", "--no-fx", "--fx:real", "--fx:real --cpi", f"{FOUR} --fx:real", "--fx:real --no-fx",
    # The real yields (batch 13.3): among the terms, alone, one nation's own, one a nation lacks, a spread of
    # nominal less real (no box offers it, so a box of its own), and taken out.
    "--y:r10", "--y:10,r10", "--y:r5,r7,r10,r20,r30", "--us:y:r5,r30", "--cdn:y:r30 --y:10", "--uk:y:r20 --y:r10", "--ger:y:r7",
    "--sp:10y-r10", "--y:10,r10 --sp:10y-r10", "--y:10,r10 --no-y:r10", "--y:r30 --mo --po",
    # The settings (batch 55): one, several, the size with none typed and one typed, the Start blank and given, at its default, none.
    "--set:segment-months=120", "--settings:size=1600x1200,title-size=30 --reg", "--set:size=1600x1200 --dim:1200x900",
    "--set:size=1600x1200 --dim:2048x1536", "--set:start=2010", "--set:start=2010 -s:2015", "--set:title-size=24", "--set:none",
    f"{FOUR} --set:multiples-share=100,projection-days=31 --ttm",
    # --no-ver (batch 37.2): no control, but kept in the written line and the address; --ver changes neither.
    "--no-ver", "--no-ver --mo --us:y:2,10", "--ver",
    # Batch 38.2, the series rule: the whole set beside a rate or a list, a curve off with its list kept, the levels
    # beside the other curves, a list that is none, which names nothing; 38.1: --rem and --no-rem, written nowhere.
    f"{FOUR} --po", "--gdp --debt --interest --y:2,10", "--gdp --debt --interest --no-yield --y:2,10",
    "--gdp --no-yield --y:2,10 --po", "--gdp --no-debt --agg:net", f"{FOUR} --agg:net",
    "--gdp --interest --yield --d:fp", "--no-debt --i:fp --yield", f"{FOUR} --mo --sp --inf",
    f"{FOUR} --cpi", f"{FOUR} --pop", f"{FOUR} --cpi:sa",
    "--no-gdp --no-debt --no-interest --no-yield --us:po:none", f"{FOUR} --us:po:none",
    f"{FOUR} --prime:0.5", f"{FOUR} --uk:tracker:2",
    "--rem", "--no-rem", "--rem --po", "--no-rem --gdp --y:2,10",
    # The balance of payments (batch 23): each pair, beside the amounts or alone, under -r, -p and constant prices
    # (not idle with it alone on the right axis), with --reg and a limit; the pair kept while it is off; the "no" form.
    "--payments", "--pay:trade", "--pay:trade --yield --reg", "--pay --no-gdp --no-debt --no-interest -r", "--pay:tr -p --con",
    "--stocks", "--stocks --con", "--sto --debt --gdp --reg:2", "--na:ca,us --stocks --master:usd", "--na:ca,us --stocks --debt -r --master:usd", "--stocks --cpi:sa", "--no-stocks", f"{FOUR} --stocks --fx",  # 25
    "--listed", "--listed -r --top:300%", "--lis --debt --no-daily", "--listed -p --con", "--no-listed", "--listed --own --debt",  # 25.1
    "--pay --top:5t", "--pay -r --top:30%", "--no-pay", "--pay:trade --no-pay", f"{FOUR} --pay:trade",
    # Daily values (batch 42.2): off, on, with the measures and the extra axis; greyed with no smooth series, kept.
    "--no-da", "--da", f"{FOUR} --no-daily -r", f"{FOUR} --no-da -p --con", "--no-da --cpi --no-gdp --no-debt --no-interest",
    "--no-da --inf --no-y --no-gdp --no-debt --no-interest", "--no-da --no-gdp --no-debt --no-interest --po",
    # The factory settings (batch 54.19): each default switched off, alone and with others, a series off by default beside
    # one switched off, the lists of the defaults kept while they are off, the labels both ways, the automatic start and
    # an End alone, which moves the default Start; and the former defaults written out.
    "--no-po", "--no-inf", "--no-mo", "--no-po --no-inf --no-mo", "--no-yield --no-po --no-inf --no-mo", "--no-yield --no-mo --gdp",
    "--no-mo --mo:5", "--no-po --po:market", "--no-yield --y:2,10 --no-po", "--no-y:10 --y:2,10", "--mo --us:mo:15", "--us:mo:none",
    "--cdn:po:none", "--l", "--no-l", "--no-label --po", "--start:auto", "--s:auto --e:2020-06-01", "--e:2020-06-01", "--e:2026-01-04",
    "--s:2026-01-01", "--s:2025-01-01 --e:2025-12-31", "--no-label --start:auto --gdp --debt --interest --yields:1m,3m,1,3,10,30,r30",
    # The comparison (batch 26), drawn from choices of its own (``_compared``; here since 9.55): each kind of measure, a
    # base nation, the shares of the total, the TTM change, its own measure of amounts; and the master currency with the
    # comparison alone drawn in it, which the window and the page left out until 9.55, or drawn in no currency.
    "--com", "--com:r10 --base:de", "--com:10y-2y --ttm", "--com:cpi --base", "--com:pop --base-total", "--com:density", "--com:density --base:gb --ttm",
    "--com:debt --compare-r", "--com:debt -r --no-compare-r", "--com:gdp -p --con --gdp", "--com:trade --compare-c --base:gb",
    "--com:fx --master:cad", "--com:fx --base:gb --master:cad", "--com:debt --master:cad", "--com:debt --master:gbp -r --compare-p",
    "--com:interest --master:usd --base-total", "--com:gdp --base-total --compare-p --master:usd", "--com:debt --master:eur --ttm",
    "--com:cu --master:eur --base:us", "--com:10y --master:cad", f"{FOUR} --com:fx --master:gbp",
    # The TTM changes on the nations' charts (batch 54.17): alone, beside limits and segments they set aside, under -r,
    # with the master currency (greyed at the End's rate but for the balance of payments).
    "--ttm", f"{FOUR} --ttm --max:8 --top:5t --reg:2", f"{FOUR} --ttm --us:top:USD20t --cdn:min:1", f"{FOUR} --ttm -r", f"{FOUR} --ttm --master:usd",
    f"{FOUR} --pay --ttm --master:cad",
    # Each amount at its own date's exchange rate (batch 54.18): the nations' charts in a master currency, with a limit, at
    # constant prices and under --ttm; greyed with nothing converted, its tick written; the comparison's amounts, against a
    # base, as TTM changes, a balance.
    "--no-end-rates", "--end-rates", f"{FOUR} --no-end-rates", f"{FOUR} --master:usd --no-end-rates", f"{FOUR} --master:gbp --no-end-r --con --top:USD20t",
    f"{FOUR} --master:usd --no-end-rates --ttm", "--com:debt --no-end-rates", "--com:debt --no-end-rates --base:de",
    "--com:gdp --no-end-rates --ttm --master:cad", "--com:cu --no-end-rates --master:eur",
    # The segments' tolerance, the daily values and the projections with the comparison alone to act on (54.50): each kind of
    # measure, the default's own 0.3 typed, "auto"; and where the comparison fits none: a base, the total, a TTM change, a yield.
    "--com:fx --reg:3", "--com:fx --base:jp --reg:0.3", "--com:fx --base-total --reg:2", "--com:debt --reg:0.4", "--com:gdp --compare-p --reg:2",
    "--com:int --compare-r --reg:0.3", "--com:pop --reg:2 --no-da", "--com:density --reg:2 --no-pro", "--com:cpi --reg:5 --no-inf", "--com:fx --reg:auto",
    "--com:debt --compare-r --base-total --reg:2", "--com:debt --base-total --reg:2", "--com:debt --base:gb --reg:2", "--com:debt --base:xau --reg:2",
    "--com:pop --ttm --reg:2", "--com:10y --reg:2", "--com:trade --reg:2 --no-da --no-inf", "--com:inf --no-inf --no-da --no-pro", f"{FOUR} --com:fx --reg:3",
    # The exchange rates adjusted for inflation (54.54), compared.
    "--com:rfx", "--com:rfx --base:jp --reg:3", "--com:rfx --master:cad", "--com:rfx --fx:real --ttm", "--com:rfx --base:xau",
    # The commodities by name (56.1), alone, beside nations and beside the default ones, with "Also treat as currency" on and off.
    "--comm:gold", "--comm:gold,silver --treat", "--na:ca --comm:silver --fx", "--na:ca,us,gb --commodities:xau", "--na:us,xau,xag --com:fx --tre", "--C --comm:gold --com:fx --base:gold --no-treat --xau:top:5k",
    "--comm:wti,henryhub", "--na:ca --comm:brent --brt:top:200 --fx", "--comm:platinum,palladium", "--na:ca --comm:palladium --xpd:top:2k --fx", "--na:ca,us --comm:platinum --com:fx --base:xpd --treat", "--na:ca --comm:gold,platinum --debt --master:platinum", "--na:ca,us --comm:gasoline,diesel --com:fx --base:brent --treat",
    "--comm:wcs,aeco", "--na:ca --comm:aeco --aec:top:15 --fx", "--na:ca,us --comm:wcs --com:fx --base:aeco --treat", "--na:ca --comm:wcs --debt --master:wcs",
    "--comm:copper,japanlng", "--na:ca --comm:corn --maz:top:350 --fx", "--na:ca,us --comm:wheat,europegas --com:fx --base:copper --treat", "--na:ca --comm:rice,soybeans --debt --master:rice",
    # The share-price indexes (batch 57), alone, with nations and commodities, with a limit of their own, under a master, adjusted; compared.
    "--eq:ca", "--eq:ca,us,ea --treat", "--na:ca,us --equities:gb,ro --eqgb:top:500 --eqro:bottom:20", "--na:us --comm:gold --eq:us --treat --fx:real", "--na:ca,us,jp --eq:jp --master:usd",
    "--na:ca,us --com:shares", "--na:ca,us --eq:ch --com:shares --base:us", "--na:ca --eq:us --com:rshares --master:cad --reg:3", "--eq:eu --com:rshares --ttm", "--C --eq:ca --fx", "--na:ca,us --eq:ca --com:debt --compare-r",
    # The largest companies (14.0), alone, with the other blocks and their boxes, with a limit of their own, as a master, adjusted; compared.
    "--compan:nvda", "--compan:nvidia,brk,spacex --treat-c", "--na:ca,us --companies:goog,ant --goog:top:5t --ant:bottom:1b", "--na:us --comm:gold --eq:us --compan:msft --treat --treat-c --fx:real", "--na:us --compan:nvda --debt --master:nvda",
    # 14.1: what a company's chart draws.
    "--compan:nvda --share-price", "--compan:nvda,meta --no-market-value --earnings --revenue", "--na:ca,us --compan:tsm --share --earn --reve --master:cad --fx:real", "--na:us --compan:brk --no-mark", "--na:us --share --no-mark",
    "--compan:aapl,tsla --com:companies", "--na:ca,us --compan:lly --com:companies --base:ca", "--na:ca --compan:mu,amd --com:rcompanies --master:cad --reg:3", "--compan:jpm,wmt --com:companies --base-total", "--compan:jpm --com:companies --ttm", "--C --compan:asml --fx",
    "--na:ca,us --compan:nvda,tsm --com:fx --treat-c", "--na:ca,us --compan:avgo --com:debt --compare-r",
)


def round_trip(line: list[str]) -> tuple[list[str], list[str]] | None:
    """Return (the written line, the nations it draws otherwise), or None for a line the parser refuses.

    Written twice: from the fields as the window keeps them, and from the
    fields as the page rebuilds each list from its ticked boxes
    (``through_boxes``); both must draw what the line drew. Each is also
    written as the chart's web address, as the window writes it under its
    command line (batch 31.3, ``options.chart_link`` on
    ``config.WEB_PAGE_ADDRESS``), and read back as the page reads its
    address (``page_reads``), which must draw the same. The written line
    returned is the page's where they differ.
    """
    payloads, flags, unmatched, misspelled = sort_tokens(line)
    if unmatched or misspelled:
        return None
    try:
        config = config_from_choices(payloads, flags)
    except ValueError:
        return None
    (choice_payloads, choice_flags), _notes = starting_choices(config, payloads, flags, {})
    differ: list[str] = []
    for fields in (choice_payloads, through_boxes(choice_payloads)):
        written = command_line_tokens(fields, choice_flags)
        try:
            again = config_from_choices(*sort_tokens(written)[:2])
        except ValueError as exc:
            return written, [f"refused: {exc}"]
        linked, problems = page_reads(chart_link(WEB_PAGE_ADDRESS, written))
        if linked is None:
            return written, [f"its web address refused: {'; '.join(problems)}"]
        for read in (again, linked):
            differ += [
                nation.key for nation in NATIONS
                if (getattr(config, nation.show_field) != getattr(read, nation.show_field)
                    or (getattr(config, nation.show_field) and _drawn(config, nation.key) != _drawn(read, nation.key)))
                and nation.key not in differ
            ]
            if _compared(config) != _compared(read) and COMPARE_KEY not in differ:
                differ.append(COMPARE_KEY)
    return written, differ


def page_reads(link: str):
    """The PlotConfig the page draws for ``link``: its ``?chart=`` read as Streamlit gives the page its query, then as the page reads it.

    ``web._choices_from_line`` gives the controls, from which the page draws
    with its greyed fields set aside (``frontend.drawn_payloads``), as
    ``web._config_for`` does. (None, problems) where the page refuses it.
    """
    from ratesplot import web  # here: it brings Streamlit, which the rest of this check does without

    text = urllib.parse.parse_qs(urllib.parse.urlsplit(link).query, keep_blank_values=True)[ADDRESS_KEY][0]
    choices, problems = web._choices_from_line(text)
    if choices is None:
        return None, problems
    return config_from_choices(drawn_payloads(*choices), choices[1]), []


def through_boxes(payloads: dict[str, str]) -> dict[str, str]:
    """Return ``payloads`` with each nation's list as the page's boxes give it back: the items ticked, "none" for none.

    The levels too (batch 10.5): the letters of the nation's boxes ticked, a
    synonym as the box it ticks (the UK's "n" as "m").
    """
    boxed = dict(payloads)
    for option in NATION_OPTIONS:
        for nation in NATIONS:
            key = nation_choice(nation, option)
            if option.editor == "choices":
                boxed[key] = choices_text(option, choice_values(option, payloads[key], nation))
            elif option.editor == "levels":
                letters = level_letters(payloads[key], nation)
                boxed[key] = level_text([letter for letter, _caption in nation.level_boxes if letter in letters])
    return boxed


def _drawn(config, key: str):
    """``drawn_config`` for one nation, with each list whose curves are off set aside (it draws nothing either way)."""
    drawn = drawn_config(config, key)
    hidden = {field: None for field, flag in _LISTS.items() if not getattr(drawn, flag)}
    if not (drawn.has_macro_series or drawn.price_index or drawn.population or drawn.fx):
        hidden["regression_tolerance"] = None  # no curve of the nation's to fit; the comparison's own in ``_compared`` (54.50)
    if drawn.refresh_brings_nothing is not None:
        hidden["auto_refresh_minutes"] = None  # greyed, its minutes left off the written line (batch 11.3)
    if drawn.version is True:
        hidden["version"] = None  # --ver draws what no option draws, and is not written back (batch 37.2); --no-ver must be
    hidden["remember"] = None  # --rem and --no-rem draw nothing, and are never written back (batch 38.1)
    return replace(drawn, **hidden)


def _compared(config) -> tuple | None:
    """What the comparison chart is drawn from beside what the nations' charts share: its measure and base, what is drawn of it, its own measure of amounts, and the currency it is in; None without one."""
    if not config.show_compare:
        return None
    measure = config.compare_measure
    kind = compare_kind(measure)
    return (
        measure, config.base_nation, config.ttm_change,
        config.shares_of_total and config.compared_total_refusal is None,
        config.compare_units if kind in ("amount", "balance") else None,
        compared_fx_reference(config) if kind == "fx" else compared_currency(config) if config.compared_in_master else None,
        config.end_rates or config.end_rates_bring_nothing is not None,  # each date's rate, where an amount is converted (54.18)
        (config.regression, config.regression_tolerance) if config.compared_segments_fitted else None,  # the segments, where any is fitted (54.50)
        (config.daily, config.projections) if config.compared_smooth else None,  # a smooth series' two (54.50)
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--part", help="I/N: every Nth line from the Ith, for N runs side by side")
    args = parser.parse_args()
    checked, failed, refused = 0, 0, 0
    for nations, values in side_by_side.part_of(list(itertools.product(NATION_SETS, VALUES)), args.part):
        line = f"{nations} {values}".split()
        result = round_trip(line)
        if result is None:
            refused += 1
            continue
        checked += 1
        written, differ = result
        if differ:
            failed += 1
            print(f"FAIL {' '.join(line)}  ->  {' '.join(written)}  [{', '.join(differ)}]")
    print(f"[round trip] {checked - failed} of {checked} command lines come back drawing the same charts; {failed} FAIL ({refused} more the parser refuses)")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

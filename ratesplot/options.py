"""The table of command-line options: one declaration per option.

Every option is described once, in ``OPTIONS``: how it is recognised on the
command line, which ``PlotConfig`` field(s) it sets, how its value is parsed
and checked, and its line in ``--help``. ``cli.parse_args`` is driven entirely
by this table, the ``--help`` epilog is generated from it, and the GUI builds
its controls from it, so adding an option here adds it everywhere.

How a token is matched (``cli.match_token``). Leading dashes are optional
and case does not matter. A token spells an option when the word after the
dashes (and after ``no-``, for the options that have an off form) is a
leading part of one of the option's ``names``, at least ``shortest`` letters
long; hyphens inside a name may be left out (``--percapita``). So ``-r``,
``--rel`` and ``--ratio`` are all ``--relative``, and ``--reg`` is the
regression. Nothing is matched by its first letter alone any more (Terry,
2026-09-29: "--reg must never invoke -r"): ``--yes`` is not the yield curve,
``--dept`` is not debt, and ``--dimensions`` without a value is not debt.

* A ``KEY:VALUE`` token is matched against the ``VALUE`` options only, and
  any other token against the rest. A value given to an option that takes
  none (``-r:1``, ``--cur:1``) is an error, never another option that shares
  its first letter; so is a ``VALUE`` option named without a value.
* ``no-`` is accepted by ``FLAG`` and ``TOGGLE`` options, and before the
  value of a ``VALUE`` option that takes its list out of a field
  (``Option.removes``: ``--no-yields:30`` drops the 30-year yield).
* A token that spells two options is an error (``--m:5``: --min or --max).
  ``shortest`` keeps apart the names that share a first letter: "c" is
  Canada and "cur" the latest values, "r" the measure and "reg" the
  regression, "g" the GDP curve and "gui" (in full) the window.
* A nation's code in front (``--us:top:20t``, ``--cdn:no-y:30``) sets a
  value for that nation's chart only (``cli.match_prefixed``). Only the
  value options whose fields are all ``config.PER_NATION_FIELDS`` take one
  (``per_nation``), and only the exact codes ("ca", "cdn", "us"): a code is
  not a name, so no leading part of it is accepted. Such a choice is kept
  under the key "NATION:OPTION" ("us:top").

Anything unmatched goes to argparse, which prints ``--help`` or reports it
as unrecognised.

Value parsers raise ``ValueError`` with a user-facing message; ``cli`` turns
that into an argparse error (exit status 2).
"""

from __future__ import annotations

import calendar
import dataclasses
import re
import textwrap
import urllib.parse
from dataclasses import dataclass
from enum import Enum
from functools import cache, partial
from itertools import product
from typing import Callable, Mapping, Sequence

import pandas as pd

from .config import (
    REVENUE_MEASURES,
    AUTO_REGRESSION_TOLERANCE,
    COMPARE_MEASURES,
    COMPARE_OTHER_MEASURES,
    COMPARE_UNIT_FIELDS,
    COMPONENT_LETTERS,
    COMPONENT_SYNONYMS,
    CURRENCY_SYMBOLS,
    DEBT_AGGREGATES,
    DEBT_AGGREGATE_WORDS,
    DEFAULT_AUTO_REFRESH_MINUTES,
    DEFAULT_BASE_NATIONS,
    DEFAULT_COMPARE_MEASURES,
    DEFAULT_REGRESSION_TOLERANCE_PCT,
    DEFAULT_MORTGAGE_TERMS,
    DEFAULT_PAYMENTS_ITEMS,
    DEFAULT_TRACKER_MARGIN,
    DEFAULT_SPREADS,
    DEFAULT_START_FLOOR,
    DEFAULT_YIELD_TERMS,
    EARLIEST_DATA_START,
    EARLIEST_DATE,
    EUROPEAN_UNION_KEY,
    EUROSTAT_NATION_KEYS,
    FACTORY_START,
    MARKET_VALUE_ALONE,
    MAX_AUTO_REFRESH_MINUTES,
    MIN_AUTO_REFRESH_MINUTES,
    MAX_CANVAS_PX,
    MIN_CANVAS_PX,
    MIN_REGRESSION_TOLERANCE_PCT,
    MIN_WINDOW_DAYS,
    MORTGAGE_MARGINS,
    MORTGAGE_TERMS,
    NATION_UNIT_FIELDS,
    COMMODITIES,
    COMMODITY_UNITS,
    COMPANIES,
    COMMODITIES_MEASURE,
    COMMODITY_BASED,
    COMPANIES_MEASURE,
    EQUITIES,
    REAL_COMPANIES_MEASURE,
    PRICED,
    PRICED_KEYS,
    PRIVATE_INDEXES,
    REAL_COMMODITIES_MEASURE,
    REAL_SHARES_MEASURE,
    NATIONS,
    NOMINAL_YIELD_TERMS,
    PAYMENTS_ITEMS,
    PER_NATION_FIELDS,
    POLICY_TERMS,
    LESS_LATER_ROW,
    LESS_LATER_TERMS,
    LESS_TARGET_ROW,
    LESS_TARGET_TERMS,
    MADE_UP_TERMS,
    MARKET_YIELD_TERMS,
    REAL_YIELD_ROW,
    REAL_YIELD_TERMS,
    QUOTE_MAX_AGE_DAYS,
    REAL_FX_MEASURE,
    SEASONALLY_ADJUSTED_NATIONS,
    TRUE_NATIONS,
    YIELD_TERMS,
    Nation,
    PlotConfig,
    base_total_refusal,
    compare_kind,
    compared_units,
    default_start,
    nation_by_key,
)
from .export import FORMATS, format_of
from .settings import SETTINGS_LABEL, format_settings, parse_settings, settings_in

_DOLLAR_SUFFIX_MULTIPLIERS = {"t": 1e12, "b": 1e9, "m": 1e6, "k": 1e3}
_DEFAULT_DOLLAR_MULTIPLIER = 1e9

_DATE_SPEC = re.compile(r"^(\d{4})(?:[-/](\d{1,2})(?:[-/](\d{1,2}))?)?$")

# --start's help, from the floor (plotting.resolve_start); a floor before the
# data begin never applies, and the help then reads as before 2026-10-06.
_START_HELP = (
    f"first date (default {FACTORY_START:%Y-%m-%d} while no more\nthan 24 months back, then 1 January of\nlast year); "
    + (
        "auto: the first date on which\nevery chosen curve has data"
        if DEFAULT_START_FLOOR < EARLIEST_DATA_START
        else f"auto: {DEFAULT_START_FLOOR:%Y-%m-%d}, or the first date on\nwhich every chosen curve has data, if\nlater"
    )
)


# ---------------------------------------------------------------------------
# Value parsers (each raises ValueError with a user-facing message)
# ---------------------------------------------------------------------------


def parse_date_spec(spec: str, *, kind: str) -> pd.Timestamp:
    """Parse ``YYYY``, ``YYYY-MM`` or ``YYYY-MM-DD`` (``/`` also accepted) to a Timestamp.

    Omitted month/day default to 1. ``kind`` ("start"/"end") is used in messages.
    A date before ``config.EARLIEST_DATE`` (1600-01-01) is refused (batch 28.3):
    "1500" reached pandas' own words about nanoseconds before.
    """
    value = spec.strip()
    if not value:
        raise ValueError(f"empty {kind} date spec")

    match = _DATE_SPEC.match(value)
    if not match:
        raise ValueError(f"invalid {kind} date {spec!r}: expected YYYY, YYYY-MM or YYYY-MM-DD")

    year = int(match.group(1))
    month = int(match.group(2) or 1)
    day = int(match.group(3) or 1)
    if not 1 <= month <= 12:
        raise ValueError(f"invalid {kind} month {month}: must be 1–12")
    max_day = calendar.monthrange(year, month)[1]
    if not 1 <= day <= max_day:
        raise ValueError(f"invalid {kind} day {day} for {year}-{month:02d}: month has only {max_day} days")
    date = pd.Timestamp(year=year, month=month, day=day)
    if date < EARLIEST_DATE:
        raise ValueError(f"{kind} date {spec!r} is before {EARLIEST_DATE:%Y-%m-%d}, the earliest a chart shows")
    return date


# --start:auto (batch 54.19): the automatic start, the first date on which every chosen curve has data, no earlier than
# DEFAULT_START_FLOOR (plotting.resolve_start); None in PlotConfig.start.
AUTO_START = "auto"


def parse_start_spec(spec: str) -> pd.Timestamp | None:
    """Parse a Start: a date as ``parse_date_spec`` takes it, or ``auto`` (any case) for the automatic start (None)."""
    if spec.strip().lower() == AUTO_START:
        return None
    return parse_date_spec(spec, kind="start")


def parse_dimensions_spec(spec: str) -> tuple[int, int]:
    """Parse ``W``, ``xH`` or ``WxH`` into ``(width, height)`` pixels, assuming 4:3 if needed."""
    value = spec.strip().lower()
    if not value:
        raise ValueError("empty dimensions spec")

    if value.startswith("x"):
        if not value[1:].isdigit():
            raise ValueError(f"dimensions height must be digits only, got {spec!r}")
        height = int(value[1:])
        width = round(height * 4 / 3)
    elif "x" in value:
        width_text, height_text = value.split("x", 1)
        if not (width_text.isdigit() and height_text.isdigit()):
            raise ValueError(f"dimensions must be digits around 'x', got {spec!r}")
        width, height = int(width_text), int(height_text)
    else:
        if not value.isdigit():
            raise ValueError(f"dimensions width must be digits only, got {spec!r}")
        width = int(value)
        height = round(width * 3 / 4)

    if min(width, height) < MIN_CANVAS_PX:
        raise ValueError(f"canvas {width}x{height} px is below minimum size of {MIN_CANVAS_PX} px")
    if max(width, height) > MAX_CANVAS_PX:
        raise ValueError(f"canvas {width}x{height} px is above maximum size of {MAX_CANVAS_PX} px")
    return width, height


def parse_yield_bound(spec: str, *, kind: str) -> float:
    """Parse a yield-axis bound in percent, allowed range ``(-100, 100)``.

    Negative since 2026-10-06 (Terry): spreads (--spreads) go below zero
    when the curve inverts, and some yields have, so a zoom must reach there.
    """
    value = spec.strip()
    if not value:
        raise ValueError(f"empty {kind} yield bound")
    try:
        parsed = float(value)
    except ValueError:
        # Batch 28.1: "5%" was refused as not a number without saying why.
        raise ValueError(f"invalid {kind} yield bound {spec!r}: must be a decimal number, in percent without the % sign") from None
    if not -100 < parsed < 100:
        raise ValueError(f"{kind} yield bound must be above -100 and below 100, got {parsed}")
    return parsed


def parse_regression_tolerance(spec: str) -> float | None:
    """Parse the regression tolerance, a percentage of the right axis's height: ``1.5`` or ``1.5%``; ``auto`` is the default, None, each curve's own (54.43)."""
    value = spec.strip()
    if value.lower() == AUTO_REGRESSION_TOLERANCE:
        return None
    if value.endswith("%"):
        value = value[:-1].strip()
    if not value:
        raise ValueError("empty --reg tolerance: give a percentage of the axis height, e.g. --reg:1.5")
    try:
        parsed = float(value)
    except ValueError:
        raise ValueError(f"invalid --reg tolerance {spec!r}: must be a percentage of the axis height, e.g. 1.5") from None
    if not 0 < parsed <= 100:
        raise ValueError(f"--reg tolerance must be above 0 and at most 100 (% of the axis height), got {spec.strip()}")
    return parsed


def parse_auto_refresh_minutes(spec: str) -> int:
    """Parse the minutes between automatic refreshes (batch 11.3): a whole number, ``MIN_AUTO_REFRESH_MINUTES`` to ``MAX_AUTO_REFRESH_MINUTES``.

    Never more often than every 5 minutes (Terry, 2026-10-08, decision 23):
    a smaller number is refused, not raised to 5, as every value out of
    range is.
    """
    value = spec.strip()
    if not value.isdigit():
        raise ValueError(f"invalid --auto-refresh minutes {spec.strip()!r}: give a whole number of minutes, e.g. --au:10")
    minutes = int(value)
    if not MIN_AUTO_REFRESH_MINUTES <= minutes <= MAX_AUTO_REFRESH_MINUTES:
        raise ValueError(
            f"--auto-refresh minutes must be at least {MIN_AUTO_REFRESH_MINUTES} and at most "
            f"{MAX_AUTO_REFRESH_MINUTES} (a day), got {minutes}"
        )
    return minutes


# A margin's limits (config.MORTGAGE_MARGINS), in points either way: a margin
# the size of the rate itself is a typing error, not a mortgage.
MAX_MARGIN = 10.0


def parse_margin(spec: str, *, spelling: str, base: str, examples: tuple[str, str]) -> float:
    """Parse a margin, in points above (or, negative, below) ``base``: ``0.5``, ``-0.25``, ``+1``.

    ``spelling`` names the option in messages ("--prime"), ``examples`` two
    margins to suggest. A "+" written in the web page's address arrives as
    a space, which is ignored, so ``--prime:+0.5`` there means 0.5 as on
    the command line.
    """
    value = spec.strip()
    first, second = examples
    if not value:
        raise ValueError(f"empty {spelling} margin: give points above or below {base}, e.g. {spelling}:{first} or {spelling}:{second}")
    try:
        parsed = float(value)
    except ValueError:
        raise ValueError(f"invalid {spelling} margin {value!r}: give points above or below {base}, e.g. {first} or {second}") from None
    if not -MAX_MARGIN <= parsed <= MAX_MARGIN:
        raise ValueError(f"{spelling} margin must be within {MAX_MARGIN:g} points of {base}, got {value}")
    return parsed + 0.0  # -0 is 0


# The prime margin (batch 9.4), in points above or below the prime rate.
parse_prime_margin = partial(parse_margin, spelling="--prime", base="the prime rate", examples=("0.5", "-0.25"))
# The UK tracker's margin (batch 9.5), in points above (or below) Bank Rate.
parse_tracker_margin = partial(parse_margin, spelling="--tracker", base="Bank Rate", examples=("1.75", "1"))


_TERM_SPEC = re.compile(r"^([rti]?)(\d+)\s*([my]?)$")


def parse_term(spec: str, *, kind: str, market: bool = False) -> str:
    """Parse one yield term, ``3m``, ``2``, ``5y``, ``10``, a real yield's ``r10`` or a made-up real rate's ``t10`` or ``i10``, to its key in ``YIELD_TERMS`` ("3m", "2y", "r10", "t10" …).

    Years unless ``m`` (months) is given; a real yield and a made-up real rate
    (the nominal yield less the inflation target, batch 51.4 (b), or less later
    inflation, 51.6) are in years only, their ``y`` left off the key. ``kind``
    names the option in messages; ``market``, a spread's leg (--spreads', the
    comparison's, batch 54.5 (b)), lists the market's terms alone in them.
    """
    match = _TERM_SPEC.match(spec.strip().lower())
    key = None
    if match:
        kind_letter, count, unit = match.groups()
        key = f"{int(count)}{unit or 'y'}" if not kind_letter else f"{kind_letter}{int(count)}" if unit != "m" else None
    if key not in YIELD_TERMS:
        # A spread is of market yields alone (batch 51.4 (b)): its message lists no made-up real rate.
        terms = ", ".join(MARKET_YIELD_TERMS if market else YIELD_TERMS)
        raise ValueError(f"invalid {kind} term {spec.strip()!r}: use {terms} (y may be left out)")
    return key


# A nation's own list that draws none of its items (Terry, 2026-10-07: a list
# for every chart leaving a nation none of its terms draws none of them, with
# a warning). Written so in that nation's field, its boxes all unticked, and
# after its code (--cdn:yields:none); a list for every chart cannot be "none"
# (``config_from_choices``): its curves have their own --no- switch.
NONE_ITEM = "none"


def _is_none(spec: str) -> bool:
    """True for the list that names no item (``NONE_ITEM``)."""
    return spec.strip().lower() == NONE_ITEM


def parse_terms(spec: str, *, kind: str) -> tuple[str, ...]:
    """Parse a comma-separated list of yield terms into ``YIELD_TERMS`` keys, in that order (repeats are harmless); "none" is none."""
    if _is_none(spec):
        return ()
    items = [item for item in spec.split(",") if item.strip()]
    if not items:
        raise ValueError(f"empty {kind} list: name terms such as 3m,2,10")
    chosen = {parse_term(item, kind=kind) for item in items}
    return tuple(term for term in YIELD_TERMS if term in chosen)


def format_terms(values: tuple, _config: PlotConfig) -> str:
    """Format yield terms as the command line writes them: ``3m,2y,5y,10y,30y``; none as "none"."""
    return ",".join(values[0]) or NONE_ITEM


def parse_mortgage_terms(spec: str) -> tuple[str, ...]:
    """Parse ``--mortgages:LIST``: terms of ``MORTGAGE_TERMS`` (30 15 U.S.; 5 3 1 5v Canada; prime Canada, U.S. and South Africa; 2f 3f 5f UK and Switzerland, whose 10f; svr tracker UK; 1-5 5-10 over10 var Germany, France, Portugal, Italy, Spain, the Netherlands, Finland, Ireland, Denmark, Sweden, Poland, Czechia, Hungary and Romania, Ireland and Sweden without over10, Poland and Romania without 5-10 too; 1-3 3-5 over5 var Norway; var Switzerland; new India and Brazil), in that order.

    A "y" after the years is accepted ("30y"), and repeats are harmless; "none" is none.
    """
    if _is_none(spec):
        return ()
    items = [item.strip().lower() for item in spec.split(",") if item.strip()]
    if not items:
        raise ValueError("empty --mortgages list: name terms such as 30,5")
    chosen = set()
    for item in items:
        term = item[:-1] if item.endswith("y") else item.replace("yv", "v")
        if term not in MORTGAGE_TERMS:
            raise ValueError(
                f"invalid --mortgages term {item!r}: use 30 or 15 (U.S.), 5, 3, 1 or 5v (Canada, 5v the "
                "5-year variable), prime (Canada, the U.S. and South Africa: the banks' prime rate), 2f, 3f or 5f "
                "(the UK and Switzerland, fixed for 2, 3 or 5 years), 10f (Switzerland, fixed for 10), svr or "
                "tracker (UK, svr the standard variable rate; tracker Bank Rate "
                "plus a margin), 1-5, 5-10 or over10 "
                "(Germany, France, Portugal, Italy, Spain, the Netherlands, Finland, Ireland, Denmark, Sweden, Poland, Czechia, Hungary and "
                "Romania, fixed for over 1 to 5, over 5 to 10, or over 10 years, Ireland and Sweden none over 10, Poland and Romania none "
                "over 5), 1-3, 3-5 or over5 (Norway, fixed for 1 to 3, 3 to 5, "
                "or over 5 years), new (India and Brazil, every new housing loan), or var "
                "(the same nations' variable rate or fixed up to a year, Norway's up to 3 months, and Switzerland's variable rate)"
            )
        chosen.add(term)
    return tuple(term for term in MORTGAGE_TERMS if term in chosen)


def parse_payments_items(spec: str) -> tuple[str, ...]:
    """Parse ``--payments:LIST``: ``current`` (the current account's credits and debits) or ``trade`` (exports and imports), one at a time.

    Batch 23 (decision 61): the two pairs are drawn one at a time, so a list
    naming both is refused, as is "none" (``--no-payments`` draws none). A
    leading part of an item's name spells it ("cur", "tr"), as an option's
    name is spelled.
    """
    items = [item.strip().lower() for item in spec.split(",") if item.strip()]
    if not items or _is_none(spec):
        raise ValueError(f"--payments:{spec.strip()} names no pair: use current or trade (--no-payments draws none)")
    chosen = []
    for item in items:
        matches = [name for name in PAYMENTS_ITEMS if name.startswith(item)]
        if len(matches) != 1:
            raise ValueError(f"invalid --payments item {item!r}: use current (the current account) or trade (goods and services)")
        chosen.append(matches[0])
    if len(set(chosen)) > 1:
        raise ValueError("--payments draws one pair at a time: current or trade, not both")
    return (chosen[0],)


# The leading parts one measure alone began with until another was added, still that one's, so that a line written before
# draws what it drew: the debt's until batch 54.6 added "density", the mortgage rates' and GDP's until batch 54.55 added
# "market" and "gap", the companies' until 56.3 added "commodities".
_COMPARE_PARTS_KEPT = {
    "d": "debt", "de": "debt", "m": "mortgage", "g": "gdp", "co": COMPANIES_MEASURE, "com": COMPANIES_MEASURE,
    "rc": REAL_COMPANIES_MEASURE, "rco": REAL_COMPANIES_MEASURE, "rcom": REAL_COMPANIES_MEASURE,
}


def parse_compare_measure(spec: str) -> tuple[str, ...]:
    """Parse ``--compare:MEASURE`` (batch 26): one measure of ``config.COMPARE_MEASURES``, a yield term or a name.

    A yield term as --yields writes it ("10y", "r10"; "10" for "10y" too), a
    spread as --spreads writes one ("10y-2y", "10-3m"; batch 54.5 (b)), or a
    leading part of a name ("pol", "inf", "pop"), as an option's name is
    spelled. One at a time, as the balance of payments' pairs are: a list of
    two is refused, as is "none" (--no-compare draws no comparison).
    """
    items = [item.strip().lower() for item in spec.split(",") if item.strip()]
    if not items or _is_none(spec):
        raise ValueError(f"--compare:{spec.strip()} names no measure (--no-compare draws no comparison chart)")
    chosen = []
    for item in items:
        if "-" in item:
            first, second = parse_spread_pair(item, kind="--compare", what="--compare spread")
            chosen.append(f"{first}-{second}")
            continue
        term = f"{item}y" if item.isdigit() else item
        # A real yield or a made-up real rate with its y (r10y, t10y, i10y) as --yields reads it (batch 54.5).
        match = _TERM_SPEC.match(item)
        if match and match.group(1) and match.group(3) == "y":
            term = f"{match.group(1)}{int(match.group(2))}"
        matches = [term] if term in COMPARE_MEASURES else [name for name in COMPARE_OTHER_MEASURES if name.startswith(item)]
        if item in _COMPARE_PARTS_KEPT:
            matches = [_COMPARE_PARTS_KEPT[item]]
        if len(matches) != 1:
            raise ValueError(
                f"invalid --compare measure {item!r}: use a yield term (10y, 2y, r10, t10, i10 ...), "
                f"a spread (10y-2y, 10y-3m ...), or {', '.join(COMPARE_OTHER_MEASURES)}"
            )
        chosen.append(matches[0])
    if len(set(chosen)) > 1:
        raise ValueError("--compare draws one measure at a time")
    return (chosen[0],)


def parse_base_nation(spec: str) -> tuple[str, ...]:
    """Parse ``--base:NATION`` (batch 26.3): one nation's code, as --nations takes it (ca, cdn or can, us or usa, gb, uk or gbr, de, ger or deu, fr or fra, pt or prt, it or ita, es or esp, nl or nld, jp or jpn, au or aus, fi or fin, ie or irl, dk or dnk, no or nor, kr, kor or rok, in or ind, cn or chn, mx or mex, za or zaf, br or bra, ch or che, se or swe, nz or nzl, is or isl, pl or pol, cz or cze, hu or hun, ro or rou, eu or eu27), or a commodity's (xau or gold, xag or silver; 54.13), to its key.

    One at a time: a list of two is refused, as is "none" (--no-base draws
    the comparison without a base).
    """
    codes = [item.strip().lower() for item in spec.split(",") if item.strip()]
    if not codes or _is_none(spec):
        raise ValueError(f"--base:{spec.strip()} names no nation (--no-base draws the comparison without a base)")
    keys = parse_nations(spec)
    if len(keys) > 1:
        raise ValueError("--base takes one nation at a time")
    if nation_by_key(keys[0]).company:  # 14.0: the exchange rates compared are quoted in one by the master
        raise ValueError(f"--base:{spec.strip()}: {nation_by_key(keys[0]).name} is no base; --master:{nation_by_key(keys[0]).currency} quotes the exchange rates compared in it")
    if nation_by_key(keys[0]).shares_of:  # batch 57: an index is no currency, and none of a nation's figures
        raise ValueError(f"--base:{spec.strip()}: {nation_by_key(keys[0]).name} is no base; name the nation ({nation_by_key(nation_by_key(keys[0]).shares_of).codes[0]})")
    return keys


def format_base_nation(values: tuple, _config: PlotConfig) -> str:
    """Format the base nation as the command line writes it: its first code, as --nations writes it ("ca", "gb")."""
    return ",".join(nation_by_key(key).codes[0] for key in values[0])


def parse_policy_terms(spec: str) -> tuple[str, ...]:
    """Parse ``--policy:LIST``: ``target`` (the central bank's official rate) and ``market`` (the overnight market's), in that order.

    Repeats are harmless; "none" is none (a nation's own list).
    """
    if _is_none(spec):
        return ()
    items = [item.strip().lower() for item in spec.split(",") if item.strip()]
    if not items:
        raise ValueError("empty --policy list: name target, market or both")
    unknown = [item for item in items if item not in POLICY_TERMS]
    if unknown:
        raise ValueError(
            f"invalid --policy term {unknown[0]!r}: use target (the central bank's official rate) "
            "or market (the overnight market's rate around it), or both"
        )
    return tuple(term for term in POLICY_TERMS if term in items)


def parse_debt_aggregates(spec: str) -> tuple[str, ...]:
    """Parse ``--aggregate:LIST``: ``gross`` (general government gross debt), ``net`` (the UK's public sector net debt), ``market`` (the gross debt at market value, of the nations that have one published, batches 54.37 and 54.55), ``imf`` (China's by the IMF's estimate, decision 272), ``public`` (Mexico's public sector's, decision 274), ``general`` (South Africa's general government's, whose ``gross`` is the national government's) and ``bcb`` (Brazil's by its central bank's measure, whose ``gross`` is the BIS's), in that order.

    Repeats are harmless. Never none, not even a nation's own: drawing no
    debt is --no-debt's job (batch 10.4).
    """
    items = [item.strip().lower() for item in spec.split(",") if item.strip()]
    if not items or _is_none(spec):
        raise ValueError("--aggregate names gross, net, market, imf, public, general, bcb or several; to draw no debt use --no-debt")
    unknown = [item for item in items if item not in DEBT_AGGREGATES]
    if unknown:
        raise ValueError(
            f"invalid --aggregate debt {unknown[0]!r}: use gross (general government gross debt, South Africa's the national government's), "
            "net (the UK's public sector net debt, ex banks), market (at market value, where it is published), "
            "imf (China's by the IMF's estimate), public (Mexico's public sector's, with Pemex), general (South "
            "Africa's general government's, every liability) or bcb (Brazil's by its central bank's measure), or several"
        )
    return tuple(item for item in DEBT_AGGREGATES if item in items)


def parse_spreads(spec: str) -> tuple[tuple[str, str], ...]:
    """Parse ``--spreads:LIST``: pairs of yield terms such as ``10y-2y,10-3m``, each the first less the second.

    Kept in the order given (it sets their colours); a repeated pair is drawn once; "none" is none.
    """
    if _is_none(spec):
        return ()
    items = [item.strip() for item in spec.split(",") if item.strip()]
    if not items:
        raise ValueError("empty --spreads list: name pairs such as 10y-2y,10y-3m")
    pairs: list[tuple[str, str]] = []
    for item in items:
        pair = parse_spread_pair(item, kind="--spreads", what="--spreads pair")
        if pair not in pairs:
            pairs.append(pair)
    return tuple(pairs)


def parse_spread_pair(item: str, *, kind: str, what: str) -> tuple[str, str]:
    """Parse one spread, two market terms joined by "-" (``10y-2y``, ``10-3m``, ``10y-r10``), to its pair of ``YIELD_TERMS`` keys.

    As --spreads takes each of its pairs, and --compare its spread (batch 54.5 (b)): ``kind`` names the option in a
    term's message ("--spreads"), ``what`` the pair in the others' ("--spreads pair", "--compare spread").
    """
    legs = item.split("-")
    if len(legs) != 2:
        raise ValueError(f"invalid {what} {item!r}: write two terms joined by '-', e.g. 10y-2y")
    pair = (parse_term(legs[0], kind=kind, market=True), parse_term(legs[1], kind=kind, market=True))
    made_up = [term for term in pair if term in MADE_UP_TERMS]
    if made_up:
        # Batch 51.4 (b): the nominal yield less a constant target, or (51.6) less an average of later inflation;
        # against its nominal term it is the target, or that average, itself.
        less = "the inflation target" if made_up[0] in LESS_TARGET_TERMS else "later inflation"
        raise ValueError(
            f"invalid {what} {item!r}: {made_up[0]} is a yield less {less}, not a market's "
            "yield; a spread is of two market yields (nominal or real)"
        )
    if pair[0] == pair[1]:
        raise ValueError(f"invalid {what} {item!r}: the two terms must differ")
    return pair


def parse_nations(spec: str) -> tuple[str, ...]:
    """Parse ``--nations:LIST``: nations' codes (ca, cdn or can, us or usa, gb, uk or gbr, de, ger or deu, fr or fra, pt or prt, it or ita, es or esp, nl or nld, jp or jpn, au or aus, fi or fin, ie or irl, dk or dnk, no or nor, kr, kor or rok, in or ind, cn or chn, mx or mex, za or zaf, br or bra, ch or che, se or swe, nz or nzl, is or isl, pl or pol, cz or cze, hu or hun, ro or rou, eu or eu27), and the commodities' (xau or gold, xag or silver; 54.14), to their keys
    in ``NATIONS`` order."""
    codes = [item.strip().lower() for item in spec.split(",") if item.strip()]
    if not codes:
        raise ValueError("empty --nations list: name nations' codes such as ca,us")
    known = {code: nation.key for nation in NATIONS for code in nation.codes}
    unknown = [code for code in codes if code not in known]
    if unknown:
        listed = ", ".join(code for nation in NATIONS if not nation.shares_of and not nation.company for code in nation.codes)
        raise ValueError(f"--nations:{spec.strip()}: {unknown[0]} is not a nation's code (codes: {listed})")
    return tuple(nation.key for nation in NATIONS if nation.key in {known[code] for code in codes})


def commodity_word(nation: Nation) -> str:
    """A commodity's name as ``--commodities:LIST`` writes it: the last of its codes ("gold")."""
    return nation.codes[-1]


def _monthly_price(word: str, key: str, label: str, whose: str, unit: str = "tonne") -> Option:
    """The switch of a commodity priced by the month (56.2 (d)): its ``--commodities`` word, its key in ``NATIONS``, its box's label, its name in a sentence and its unit."""
    return Option(
        word, Kind.SWITCH, (f"show_{key}",), "country", f"--commodities:{word}",
        f"{whose}'s chart, its price a {unit} in each\ncurrency, by the month (only when named);\nwith --compare:fx, a curve on that chart too",
        names=(word,), shortest=3, label=label, command_line=False, panel="commodities", topic="monthly-prices",
    )


def parse_commodities(spec: str) -> tuple[str, ...]:
    """Parse ``--commodities:LIST`` (56.1): commodities by name (gold, copper; corn is maize) or code (xau, cpr), any of ``COMMODITIES``' codes, to their keys in ``NATIONS`` order."""
    names = [item.strip().lower() for item in spec.split(",") if item.strip()]
    listed = ", ".join(commodity_word(nation) for nation in COMMODITIES)
    if not names:
        raise ValueError(f"empty --commodities list: name one or more of {listed}")
    known = {code: nation.key for nation in COMMODITIES for code in nation.codes}
    for name in names:
        if name not in known:
            nation = next((nation for nation in TRUE_NATIONS if name in nation.codes), None)
            raise ValueError(f"--commodities:{spec.strip()}: " + (
                f"{name} is a nation's code (--nations:{name})" if nation is not None else f"{name} is not one of the commodities ({listed})"))
    return tuple(nation.key for nation in COMMODITIES if nation.key in {known[name] for name in names})


def equity_word(nation: Nation) -> str:
    """A share-price index's word as ``--equities:LIST`` writes it: its nation's first code ("ca"), "ea" the euro area's."""
    return nation.codes[0].removeprefix("eq")


def parse_equities(spec: str) -> tuple[str, ...]:
    """Parse ``--equities:LIST`` (batch 57): share-price indexes by their nations' codes as --nations takes them (ca, cdn or can, us ...), "ea" (or eu) the euro area's, or by their own (eqca); keys in the nations' order."""
    names = [item.strip().lower() for item in spec.split(",") if item.strip()]
    listed = ", ".join(equity_word(nation) for nation in EQUITIES)
    if not names:
        raise ValueError(f"empty --equities list: name one or more of {listed}")
    of = {nation.key: nation.codes for nation in TRUE_NATIONS}
    known = {code: nation.key for nation in EQUITIES for code in (equity_word(nation), *nation.codes, *of[nation.shares_of])}
    for name in names:
        private = next((index for index in PRIVATE_INDEXES if name in index.codes), None)
        if private is not None:  # batch 57.1: no line names one, and one typed by hand is told why
            raise ValueError(f"--equities:{spec.strip()}: the {private.name} is private data, drawn in the window alone once it is opened in Settings; leave it out of the line")
        if name not in known:
            raise ValueError(f"--equities:{spec.strip()}: {name} is not the code of a nation with a share-price index ({listed})")
    return tuple(nation.key for nation in EQUITIES if nation.key in {known[name] for name in names})


def parse_companies(spec: str) -> tuple[str, ...]:
    """Parse ``--companies:LIST`` (14.0): companies by their shares' symbols or names (nvda or nvidia, goog, googl or alphabet ...), as keys in their boxes' order."""
    names = [item.strip().lower() for item in spec.split(",") if item.strip()]
    listed = ", ".join(company.codes[0] for company in COMPANIES)
    if not names:
        raise ValueError(f"empty --companies list: name one or more of {listed}")
    known = {code: company.key for company in COMPANIES for code in company.codes}
    for name in names:
        if name not in known:
            raise ValueError(f"--companies:{spec.strip()}: {name} is not one of the companies it draws ({listed})")
    return tuple(company.key for company in COMPANIES if company.key in {known[name] for name in names})


def parse_save_file(spec: str) -> str:
    """Parse ``--save:FILE`` (batch 11.1): a file name whose extension names a format ``export`` writes."""
    path = spec.strip()
    if not path:
        raise ValueError("--save needs a file name: --save:rates.png")
    if format_of(path) is None:
        raise ValueError(f"--save:{path}: the file's extension names its format, one of {', '.join(FORMATS)}")
    return path


def parse_file_name(spec: str) -> str:
    """Parse ``--about-file:FILE`` (batch 55): the name of a file that is there; what is in it is ``file_reader``'s to say."""
    path = spec.strip()
    if not path:
        raise ValueError("--about-file needs a file name: --about-file:rates_us.png")
    return path


def format_spreads(values: tuple, _config: PlotConfig) -> str:
    """Format spread pairs as the command line writes them: ``10y-2y,10y-3m,30y-10y``; none as "none"."""
    return ",".join(f"{first}-{second}" for first, second in values[0]) or NONE_ITEM


def is_percent_bound(spec: str) -> bool:
    """True when a right-axis bound is written as a percentage (``150%``), as ``-r`` requires."""
    return spec.strip().endswith("%")


# The marks an amount may be given in another currency with (batch 18.3,
# decision 41: "--top:US$20t; C$, US$, £, €; the spelling settled when
# built"): each currency's ISO 4217 code, which is what the program writes,
# and its symbol. The code, since a bare "$" on a command line is a variable
# to PowerShell and bash (--top:US$20t reaches the program as --top:US there);
# the symbols are accepted as typed. Letters in either case.
CURRENCY_MARKS = {
    **{code: code for code in CURRENCY_SYMBOLS},
    "US$": "USD", "C$": "CAD", CURRENCY_SYMBOLS["GBP"]: "GBP", CURRENCY_SYMBOLS["EUR"]: "EUR",
    CURRENCY_SYMBOLS["JPY"]: "JPY",  # the yen (batch 14.3)
    CURRENCY_SYMBOLS["AUD"]: "AUD",  # the Australian dollar, A$ (batch 14.3)
    CURRENCY_SYMBOLS["DKK"]: "DKK",  # the Danish krone, DKr (batch 14.3, decision 212)
    CURRENCY_SYMBOLS["NOK"]: "NOK",  # the Norwegian krone, NKr (batch 14.3, decision 215)
    CURRENCY_SYMBOLS["KRW"]: "KRW",  # the won, ₩ (batch 14.3, decision 260)
    CURRENCY_SYMBOLS["INR"]: "INR",  # the rupee, ₹ (batch 14.3, decision 264)
    CURRENCY_SYMBOLS["CNY"]: "CNY",  # the yuan, CN¥ (batch 14.3, decision 271)
    CURRENCY_SYMBOLS["MXN"]: "MXN",  # the peso, MX$ (batch 14.3)
    CURRENCY_SYMBOLS["ZAR"]: "ZAR",  # the rand, R (batch 14.3)
    CURRENCY_SYMBOLS["BRL"]: "BRL",  # the real, R$ (batch 14.3): the rand's mark begins it, so the longest is tried first
    CURRENCY_SYMBOLS["CHF"]: "CHF",  # the Swiss franc (batch 14.3), whose mark is its code
    CURRENCY_SYMBOLS["SEK"]: "SEK",  # the Swedish krona, SKr (batch 14.3)
    CURRENCY_SYMBOLS["NZD"]: "NZD",  # the New Zealand dollar, NZ$ (batch 14.3)
    CURRENCY_SYMBOLS["ISK"]: "ISK",  # the Icelandic króna, IKr (batch 14.3)
    CURRENCY_SYMBOLS["PLN"]: "PLN",  # the Polish złoty, zł (batch 14.3)
    CURRENCY_SYMBOLS["CZK"]: "CZK",  # the Czech koruna, Kč (batch 14.3)
    CURRENCY_SYMBOLS["HUF"]: "HUF",  # the Hungarian forint, Ft (batch 14.3)
    CURRENCY_SYMBOLS["RON"]: "RON",  # the Romanian leu, lei (batch 14.3)
    **{word.upper(): nation.currency for nation in (*COMMODITIES, *COMPANIES) for word in nation.codes},  # gold and silver, by name too (54.14), the others and the companies (14.0)
}


def _currency_mark(spec: str) -> tuple[str | None, str]:
    """Split an amount's currency mark off its front: ``"USD20t"`` -> ``("USD", "20t")``; none -> ``(None, spec)``."""
    for mark in sorted(CURRENCY_MARKS, key=len, reverse=True):  # "US$" before a mark it might begin
        if spec.upper().startswith(mark.upper()):
            return CURRENCY_MARKS[mark], spec[len(mark):].strip()
    return None, spec


def parse_master_currency(spec: str) -> str:
    """Parse ``--master:CODE`` (batch 30): a currency's ISO code or its mark (``CURRENCY_MARKS``: CAD, USD, GBP, EUR, JPY, AUD, DKK, NOK, KRW, INR, CNY, MXN, ZAR, BRL, CHF, SEK, NZD, ISK, PLN, CZK, HUF, RON; C$, US$, £, €, ¥, A$, DKr, NKr, ₩, ₹, CN¥, MX$, R, R$, SKr, NZ$, IKr, zł, Kč, Ft, lei), or a commodity's code or name (XAU or gold, CPR or copper; 54.14, 56.2), in either case; return its code."""
    value = spec.strip()
    currency, rest = _currency_mark(value)
    if currency is not None and not rest:
        return currency
    if value.startswith("$"):
        raise ValueError(f"--master:{value}: say whose dollars, USD, CAD or AUD")
    raise ValueError(f"--master:{value} names no currency: use CAD, USD, GBP, EUR, JPY, AUD, DKK, NOK, KRW, INR, CNY, MXN, ZAR, BRL, CHF, SEK, NZD, ISK, PLN, CZK, HUF or RON (or C$, US$, £, €, ¥, A$, DKr, NKr, ₩, ₹, CN¥, MX$, R, R$, SKr, NZ$, IKr, zł, Kč, Ft, lei), or a commodity: {', '.join(nation.currency for nation in COMMODITIES)} ({', '.join(commodity_word(nation) for nation in COMMODITIES)}), or a company: {', '.join(company.currency for company in COMPANIES)}")


# --cpi:sa (batch 13.4): the one value the price index's adjustment takes.
CPI_ADJUSTED = "sa"


def parse_cpi_adjustment(spec: str) -> bool:
    """Parse ``--cpi:sa``, the price index seasonally adjusted (batch 13.4): True; any other value is refused."""
    if spec.strip().lower() != CPI_ADJUSTED:
        raise ValueError(
            f"--cpi:{spec.strip()}: the only value is {CPI_ADJUSTED}, the index seasonally adjusted; "
            "--cpi alone draws it not seasonally adjusted"
        )
    return True


def format_cpi_adjustment(values: tuple, _config: PlotConfig) -> str:
    """Format the price index's adjustment as ``parse_cpi_adjustment`` takes it: "sa", or blank when not seasonally adjusted."""
    return CPI_ADJUSTED if values[0] else ""


# --constant:own (58.2): the one value the amounts' adjustment takes.
OWN_PRICES = "own"


def parse_own_prices(spec: str) -> bool:
    """Parse ``--constant:own``, U.S. debt and interest at the prices each level of government pays (58.2): True; any other value is refused."""
    if spec.strip().lower() != OWN_PRICES:
        raise ValueError(
            f"--constant:{spec.strip()}: the only value is {OWN_PRICES}, U.S. debt and interest at the prices each level of government pays; "
            "--constant alone puts every amount at consumer prices"
        )
    return True


def format_own_prices(values: tuple, _config: PlotConfig) -> str:
    """Format the amounts' adjustment as ``parse_own_prices`` takes it: "own", or blank at consumer prices."""
    return OWN_PRICES if values[0] else ""


# --fx:real (54.54): the one value the exchange rates' adjustment takes.
FX_ADJUSTED = "real"


def parse_fx_adjustment(spec: str) -> bool:
    """Parse ``--fx:real``, the exchange rates adjusted for inflation (54.54): True; any other value is refused."""
    if spec.strip().lower() != FX_ADJUSTED:
        raise ValueError(
            f"--fx:{spec.strip()}: the only value is {FX_ADJUSTED}, the exchange rates adjusted for inflation; "
            "--fx alone draws them as quoted"
        )
    return True


def format_fx_adjustment(values: tuple, _config: PlotConfig) -> str:
    """Format the exchange rates' adjustment as ``parse_fx_adjustment`` takes it: "real", or blank as quoted."""
    return FX_ADJUSTED if values[0] else ""


def format_master_currency(values: tuple, _config: PlotConfig) -> str:
    """Format the master currency as its code, which ``parse_master_currency`` takes; blank for none."""
    return values[0] or ""


def parse_macro_bound(spec: str, *, kind: str) -> tuple[float, str | None]:
    """Parse a right-axis bound: an amount, or with a ``%`` sign a percentage (for ``-r``); return it and its currency.

    An amount: ``k/m/b/t`` suffixes scale, unsuffixed means billions, in the
    chart's own currency, or in the one its mark names (``USD20t``,
    ``C$5t``; ``CURRENCY_MARKS``; batch 18.3), returned as its ISO code: the
    chart converts it when it is drawn. A percentage is returned as the
    number of percent (``150%`` -> 150.0), with no currency. Which of the
    two the chart needs is checked in ``config_from_choices``, once ``-r``
    is known.
    """
    value = spec.strip().lower()
    if not value:
        raise ValueError(f"empty {kind} limit")
    currency, value = _currency_mark(value)
    if not value:  # what PowerShell leaves of R$120t without quotes
        raise ValueError(f"{kind} limit {spec.strip()!r}: an amount must follow the currency")
    if value.startswith("$"):
        raise ValueError(f"{kind} limit {spec.strip()!r}: say whose dollars, USD{value[1:]} or CAD{value[1:]}")

    if value.endswith("%"):
        if currency is not None:
            raise ValueError(f"{kind} limit {spec.strip()!r}: a percentage of GDP takes no currency")
        try:
            parsed = float(value[:-1].strip())
        except ValueError:
            raise ValueError(f"invalid {kind} percentage {spec!r}: must be a positive decimal value") from None
        if parsed <= 0:
            raise ValueError(f"{kind} percentage must be positive, got {parsed}")
        return parsed, None

    multiplier = _DOLLAR_SUFFIX_MULTIPLIERS.get(value[-1])
    if multiplier is not None:
        value = value[:-1].strip()
    else:
        multiplier = _DEFAULT_DOLLAR_MULTIPLIER

    try:
        parsed = float(value)
    except ValueError:
        raise ValueError(f"invalid {kind} dollar limit {spec!r}: must be a positive decimal value") from None
    if parsed <= 0:
        raise ValueError(f"{kind} dollar limit must be positive, got {parsed}")
    return parsed * multiplier, currency


def parse_price_bound(spec: str, *, kind: str, above_zero: bool = True) -> float:
    """Parse a commodity's Top or Bottom (54.14), or a share index's or a company's: a price as its axis writes it, ``5000`` or ``5k``, or a company's market value, ``5t``, with no currency and no percentage.

    A plain number is itself, not billions as an amount's is
    (``parse_macro_bound``): the axis holds each currency's price of an ounce.
    ``above_zero`` unless it may be a company's earnings alone, which can be a loss (14.1).
    """
    value = spec.strip().lower().replace(",", "")
    multiplier = _DOLLAR_SUFFIX_MULTIPLIERS.get(value[-1:])
    try:
        parsed = float(value[:-1].strip() if multiplier is not None else value) * (multiplier or 1.0)
    except ValueError:
        raise ValueError(f"invalid {kind} price limit {spec!r}: a number as its axis writes it, such as 5000 or 5T") from None
    if above_zero and parsed <= 0:
        raise ValueError(f"{kind} price limit must be positive, got {parsed:g}")
    return parsed


# ---------------------------------------------------------------------------
# Value formatters: field value(s) -> text the matching parser accepts
# ---------------------------------------------------------------------------
# Used to fill the GUI's text fields from a PlotConfig. Each receives the
# option's field values as a tuple, and the whole config (a right-axis bound
# is a percentage under -r), and returns "" for "not set".


def format_date(values: tuple, _config: PlotConfig) -> str:
    """Format a date field as ``YYYY-MM-DD``; ``auto`` for the automatic start (None), no longer the default since batch 54.19."""
    return AUTO_START if values[0] is None else f"{values[0]:%Y-%m-%d}"


def format_dimensions(values: tuple, _config: PlotConfig) -> str:
    """Format ``(width_px, height_px)`` as ``WxH``."""
    return f"{values[0]}x{values[1]}"


def format_yield_bound(values: tuple, _config: PlotConfig) -> str:
    """Format a yield bound in percent; blank when unset."""
    return "" if values[0] is None else f"{values[0]:g}"


def format_dollar_bound(values: tuple) -> str:
    """Format a dollar bound with the largest k/m/b/t suffix that keeps it ≥ 1; blank when unset."""
    value = values[0]
    if value is None:
        return ""
    for suffix, multiplier in _DOLLAR_SUFFIX_MULTIPLIERS.items():  # t, b, m, k: largest first
        if value >= multiplier:
            return f"{value / multiplier:g}{suffix}"
    return f"{value / _DOLLAR_SUFFIX_MULTIPLIERS['k']:g}k"


def format_macro_bound(values: tuple, config: PlotConfig) -> str:
    """Format a right-axis bound, ``(amount, currency)``: a percentage under -r, otherwise the amount after its currency's code, if any (``USD20t``); blank when unset."""
    if values[0] is None:
        return ""
    if config.in_percent:
        return f"{values[0]:g}%"
    currency = values[1] if len(values) > 1 else None
    return (currency or "") + format_dollar_bound(values)


def format_regression_tolerance(values: tuple, _config: PlotConfig) -> str:
    """Format the regression tolerance in percent (the window's label gives the unit); blank when unset."""
    return "" if values[0] is None else f"{values[0]:g}"


def format_auto_refresh_minutes(values: tuple, _config: PlotConfig) -> str:
    """Format the minutes between automatic refreshes; blank when unset (the default, shown in grey)."""
    return "" if values[0] is None else str(values[0])


def field_default(name: str) -> object:
    """Return the default of the PlotConfig field ``name`` (one with a plain default, not a factory)."""
    return next(field.default for field in dataclasses.fields(PlotConfig) if field.name == name)


def format_margin(values: tuple, _config: PlotConfig, *, field: str) -> str:
    """Format a margin (the PlotConfig ``field``) in points; blank at its default (shown in grey)."""
    return "" if values[0] == field_default(field) else f"{values[0]:g}"


# ---------------------------------------------------------------------------
# Checks that involve more than one option
# ---------------------------------------------------------------------------
# Each receives the field values gathered so far (PlotConfig defaults plus
# everything parsed up to this option) and raises ValueError if they conflict.


def check_date_range(values: Mapping[str, object]) -> None:
    """Reject reversed ranges and windows shorter than seven days.

    Without --start there is nothing to check yet: the automatic start is
    found from the data, and always leaves the minimum window
    (``plotting.resolve_start``).
    """
    start, end = values["start"], values["end"]
    if start is None:
        return
    if end < start:
        raise ValueError(f"end date {end.date()} is before start date {start.date()}")
    if (end - start).days < MIN_WINDOW_DAYS:
        raise ValueError(f"end date {end.date()} is less than {MIN_WINDOW_DAYS} days after start date {start.date()}")


def check_yield_bounds(values: Mapping[str, object]) -> None:
    """Require min < max when both yield bounds are given."""
    low, high = values["yield_ymin"], values["yield_ymax"]
    if low is not None and high is not None and low >= high:
        raise ValueError(f"yield min ({low}) must be less than max ({high})")


def check_macro_bounds(values: Mapping[str, object]) -> None:
    """Require bottom < top when both right-axis bounds are given.

    The message gives no numbers: parsed, they are dollars (5e+12 for "5t")
    or percentages, which is known only once the flags are; the fields and
    the command line show what was typed. Two in different currencies are
    compared once converted, when the chart is drawn (``plotting``; batch 18.3).
    """
    top, bottom = values["macro_top"], values["macro_bottom"]
    same_currency = values["macro_top_currency"] == values["macro_bottom_currency"]
    if top is not None and bottom is not None and same_currency and bottom >= top:
        raise ValueError("bottom limit must be less than top limit")


def parse_components(spec: str, *, kind: str) -> str:
    """Parse ``--debt:``/``--interest:`` sub-option letters into ``COMPONENT_LETTERS`` order.

    Any of f, n, p, m in any order and combination; "s" (state) means "p";
    repeats are harmless. ``kind`` names the option in messages.
    """
    value = spec.strip().lower()
    if not value:
        raise ValueError(f"empty --{kind} sub-options: use letters from f, n, p (or s), m")
    unknown = sorted(set(value) - set(COMPONENT_LETTERS) - set(COMPONENT_SYNONYMS))
    if unknown:
        # A size written the old way ("--d:1100", "--d:x600") gets pointed at --dim.
        hint = "; the canvas size is --dim:WxH" if kind == "debt" and re.match(r"x?\d", value) else ""
        raise ValueError(
            f"invalid --{kind} sub-option {spec!r}: use letters f federal, n non-federal, "
            f"p or s provincial/state, m municipal{hint}"
        )
    letters = {COMPONENT_SYNONYMS.get(letter, letter) for letter in value}
    return "".join(letter for letter in COMPONENT_LETTERS if letter in letters)


def format_components(values: tuple, _config: PlotConfig) -> str:
    """Format the component letters (already in canonical order); blank for the aggregates."""
    return values[0]


def check_single_measure(values: Mapping[str, object]) -> None:
    """Reject -r with -p or --constant: a curve is either a share of GDP or an amount, per person or at constant prices or both."""
    if values["relative"] and values["per_capita"]:
        raise ValueError("-r (% of GDP) and -p (per capita) cannot be combined; choose one")
    if values["relative"] and values["constant_prices"]:
        raise ValueError("-r (% of GDP) and --constant cannot be combined: a share of GDP is free of inflation already")
    if values["own_revenue"]:
        if values["relative"]:
            raise ValueError("-r (% of GDP) and --own-revenue (% of own revenue) cannot be combined; choose one")
        if values["per_capita"]:
            raise ValueError("--own-revenue (% of own revenue) and -p (per capita) cannot be combined; choose one")
        if values["constant_prices"]:
            raise ValueError("--own-revenue (% of own revenue) and --constant cannot be combined: a share of revenue is free of inflation already")


def check_compare_units(values: Mapping[str, object]) -> None:
    """Reject the comparison's own % of GDP with its own per capita or constant prices (batch 51.2), as ``check_single_measure`` does the nations'.

    Only the comparison's own, given: one of them given leaves the rest to follow (``config.compared_units``).
    """
    relative, per_capita, constant, own_revenue = (values[field] for field in COMPARE_UNIT_FIELDS)
    if own_revenue and (relative or per_capita or constant):
        other = "--compare-relative (% of GDP)" if relative else "--compare-per-capita" if per_capita else "--compare-constant"
        raise ValueError(f"--compare-own-revenue (% of own revenue) and {other} cannot be combined; choose one")
    if relative and per_capita:
        raise ValueError("--compare-relative (% of GDP) and --compare-per-capita cannot be combined; choose one")
    if relative and constant:
        raise ValueError(
            "--compare-relative (% of GDP) and --compare-constant cannot be combined: a share of GDP is free of inflation already"
        )


def check_base(values: Mapping[str, object]) -> None:
    """Reject --base with --base-total (batch 54.3): the comparison is drawn against one nation or as shares of the nations' total."""
    if values["base"] and values["base_total"]:
        raise ValueError(
            "--base (against one nation) and --base-total (shares of the nations' total) cannot be combined; choose one"
        )


# The comparison's two bases (batch 54.3, decision 216): ticking one unticks the other, in the window and on the page.
BASES = ("base", "base-total")


def excluded_bases(name: str) -> tuple[str, ...]:
    """The base that ticking ``name`` unticks (batch 54.3): "Base nation" and "Base = total of tab nations" exclude each other; none for any other box."""
    return tuple(other for other in BASES if other != name) if name in BASES else ()


# The comparison's own measure of amounts (batch 51.2), by option name, in the order of ``COMPARE_UNIT_FIELDS``, and
# the nations' option each stands apart from.
COMPARE_UNITS = ("compare-relative", "compare-per-capita", "compare-constant", "compare-own-revenue")  # by the places of ``config.Units``
NATION_UNITS = ("relative", "per-capita", "constant", "own-revenue")
# Those that are percentages, each excluding every other measure.
_PERCENT_UNITS = ("relative", "own-revenue")


def excluded_measures(name: str) -> tuple[str, ...]:
    """The measures that ticking ``name`` unticks in the window and on the page: the "units" group's tick boxes, or the comparison's own (batch 51.2).

    -r excludes the others (``check_single_measure``), and so does % of own
    revenue (batch 58.1); per capita and
    constant prices combine (batch 13.2: real debt per person). The
    comparison's own four likewise among themselves (``check_compare_units``).
    """
    if name in COMPARE_UNITS:
        return tuple(COMPARE_UNITS[NATION_UNITS.index(other)] for other in excluded_measures(NATION_UNITS[COMPARE_UNITS.index(name)]))
    measures = tuple(option.name for option in options_in("units") if option.kind is not Kind.VALUE and option.name != name)
    return measures if name in _PERCENT_UNITS else tuple(other for other in measures if other in _PERCENT_UNITS)


# The right side's kinds of unit (batch 14.1; Terry, 2026-10-13: "up to two kinds of unit at once, each on an axis of
# its own"): the amounts (debt, GDP, interest, the listed companies' value and the balance of payments, in one currency, or in % of GDP under -r),
# the consumer price index's points (13.4), the population's persons (13.5), the share prices' index (25) and the exchange
# rates (14.2), however many currencies they draw. The amounts keep the axis next to the chart; a second kind takes an axis of its own
# outside it (``plotting.draw_country``).
RIGHT_AXIS_KINDS = 2
# The boxes that draw an amount on the right axis (``PlotConfig.has_macro_series``), and those that draw a curve on an
# extra axis, nearest the chart first (``plotting._extra_curves``), with their fields and switches.
AMOUNT_BOXES = ("debt", "gdp", "interest", "listed", "payments")
EXTRA_BOXES = ("cpi", "population", "stocks", "fx")
_EXTRA_FIELDS = {"cpi": "price_index", "population": "population", "stocks": "share_prices", "fx": "fx"}
# How many of the kinds named to leave out, by how many there are too many.
_LEAVE_OUT = {1: "one", 2: "two", 3: "three"}


def right_axis_kinds(values: Mapping[str, object]) -> list[str]:
    """The kinds of unit these values draw on the right, nearest the chart first: "amounts", then "cpi", "population", "stocks" and "fx" (batch 14.1, 14.2, 25).

    --fx counts wherever it is chosen, even with one currency ticked, where it
    draws nothing: the window's boxes keep the rule without the nations.
    """
    amounts = any(values[field] for field in ("include_debt", "include_gdp", "include_interest", "include_listed", "payments"))
    extras = [name for name in EXTRA_BOXES if values[_EXTRA_FIELDS[name]]]
    return ["amounts"] * amounts + extras


def check_right_axis_kinds(values: Mapping[str, object]) -> None:
    """Reject a third kind of unit on the right (batch 14.1): two of the price index, the population, the share prices (25) and the exchange rates (14.2) beside an amount, or three of them.

    Before 14.1 the index and the population were refused together whatever else was drawn (decision 43).
    """
    kinds = right_axis_kinds(values)
    if len(kinds) <= RIGHT_AXIS_KINDS:
        return
    switches = [f"--{name}" for name in kinds if name != "amounts"]
    rule = ("the right side holds two kinds of unit at once, each on an axis of its own; "
            f"leave {_LEAVE_OUT[len(kinds) - RIGHT_AXIS_KINDS]} out")
    named = f"{', '.join(switches[:-1])} and {switches[-1]}"
    if "amounts" not in kinds:
        raise ValueError(f"{named} cannot all be drawn: {rule}")
    both = "both " if len(switches) == 2 else ""
    raise ValueError(f"{named} cannot {both}be drawn beside debt, GDP, interest, --listed or --payments: {rule}")


def excluded_curves(name: str, ticked: Mapping[str, bool]) -> tuple[str, ...]:
    """The boxes that ticking ``name`` unticks in the window and on the page, ``ticked`` being every box as the click left it: two kinds of unit on the right at most (``check_right_axis_kinds``, batch 14.1).

    Each ticked box of the extra axes but ``name``, the outermost first, as
    many as take the right side past two kinds. So the price index or the
    population ticked beside an amount unticks the other of the two, as
    before 14.1 (decision 43); with no amount drawn two are kept, each on an
    axis of its own; an amount ticked while two are drawn unticks the outer of
    them; and a third ticked with no amount unticks the outer of the other two
    (the exchange rates being the outermost kind, batch 14.2).
    """
    extras = [box for box in EXTRA_BOXES if ticked.get(box)]
    amounts = any(ticked.get(box) for box in AMOUNT_BOXES)
    excess = len(extras) + amounts - RIGHT_AXIS_KINDS
    if not ticked.get(name) or excess <= 0 or name not in EXTRA_BOXES + AMOUNT_BOXES:
        return ()
    return tuple(reversed([box for box in extras if box != name]))[:excess]


def check_macro_bound_units(payloads: Mapping[str, str], values: Mapping[str, object]) -> None:
    """Require right-axis bounds as percentages under -r, and in dollars otherwise.

    Run once the flags are known: the same text means different things in
    the two measures, so it is rejected rather than reinterpreted. Not with
    no right-axis curve, where the bounds change nothing (``idle_options``):
    -r has no effect then either, and its percentages were valid before -r
    lost its effect there (2026-10-13).
    """
    if "top" in idle_options(values["include_debt"], values["include_gdp"], values["include_interest"], listed=values["include_listed"], payments=values["payments"]):
        return
    for name in ("top", "bottom"):
        if name not in payloads:
            continue
        spec = payloads[name].strip()
        if values["relative"] and not is_percent_bound(spec):
            raise ValueError(f"with -r the --{name} limit is a percentage of GDP, e.g. --{name}:150%")
        if values["own_revenue"] and not is_percent_bound(spec):
            raise ValueError(f"with --own-revenue the --{name} limit is a percentage of revenue, e.g. --{name}:500%")
        if not (values["relative"] or values["own_revenue"]) and is_percent_bound(spec):
            raise ValueError(f"--{name}:{spec} is a percentage, which needs -r (as % of GDP) or --own-revenue, with debt or interest")


# ---------------------------------------------------------------------------
# The table
# ---------------------------------------------------------------------------


class Kind(Enum):
    FLAG = "flag"      # on/off with a "no-" form, sets its field directly (--cur, --reg, --gui)
    VALUE = "value"    # KEY:VALUE
    TOGGLE = "toggle"  # curve on/off with a "no-" form, under the curve rule
    SWITCH = "switch"  # on only; also an argparse store_true flag (``flag``), for usage and --help


@dataclass(frozen=True)
class Option:
    """One command-line option. See the module docstring for how a token is matched."""

    name: str  # canonical name, used by the GUI and in messages
    kind: Kind
    fields: tuple[str, ...]  # PlotConfig field(s) the option sets
    group: str  # key into GROUPS, for the help listing
    usage: str  # left-hand column of the help listing: the spellings
    help: str  # right-hand column; "\n" starts a continuation line
    names: tuple[str, ...] = ()  # lower case; any leading part of one spells the option
    shortest: int = 1  # the fewest letters a spelling may have
    parse: Callable[[str], object] | None = None  # VALUE: payload -> value (a tuple if several fields)
    check: Callable[[Mapping[str, object]], None] | None = None  # VALUE: run after this option is parsed
    turns_on: str | None = None  # VALUE: the FLAG option that giving this value turns on (--reg:TOL is --reg)
    # VALUE: spelled after "no-" (--no-yields:LIST); its list is taken out of
    # its field (the default, or what the option before it in the table gave).
    removes: bool = False
    flag: str | None = None  # SWITCH: the argparse flag
    # False: not on the command line at all (no spelling matches it, no
    # argparse flag, not in --help); the window and the page still show its
    # control. The nations other than Canada and the U.S. (Terry, 2026-10-07:
    # "--usa and --canada ... are allowed as base-level CLI switches ...
    # other national base-level CLI options (such as --uk, --ger, --deu, etc.)
    # should not be allowed"): those are chosen with --nations:LIST only.
    command_line: bool = True
    flag_help: str | None = None  # SWITCH: argparse's own one-line help
    # GUI. ``label`` is the caption beside the control. ``format`` turns the
    # field value(s) back into text a parser accepts, given the rest of the
    # config (VALUE only). Options with ``in_gui=False`` get no control: they
    # choose the interface rather than shape the chart.
    label: str = ""
    format: Callable[[tuple, PlotConfig], str] | None = None
    in_gui: bool = True
    # GUI editor for a VALUE option: None = a plain text field; "date" = text
    # field plus calendar button; "size" = width and height boxes with an
    # aspect-ratio lock (for a "WxH" option such as the canvas size);
    # "choices" = a tick box per item of a list (``choices``).
    editor: str | None = None
    # GUI editor "choices": the tick boxes offered, in rows, each row a caption
    # ("" for none) and its (value, box caption) pairs. The values are the
    # items of the option's list as ``format`` writes them ("10y", "5v",
    # "10y-2y"); a value given on the command line that is not offered gets a
    # box of its own (``frontend.choice_rows``). Terry, 2026-10-06: tick boxes
    # show what can be chosen.
    choices: tuple[tuple[str, tuple[tuple[str, str], ...]], ...] = ()
    # GUI editor "choices": more boxes of the same list, as rows of ``choices``, that stand in another block of the column (a key
    # of ``frontend.CONTROL_BLOCKS``), and that block (56.1: the base nation's gold and silver).
    choices_apart: tuple[tuple[str, tuple[tuple[str, str], ...]], ...] = ()
    apart_in: str | None = None
    # GUI: the block of the control column the control is shown in (a key of
    # ``frontend.CONTROL_BLOCKS``), when not its help group's. --help keeps
    # its sections; the window and the page arrange the blocks as Terry
    # asked on 2026-10-08 (batch 7): the yields, spreads, policy rate and
    # mortgages ticked in one block, the regression segments in a block of
    # their own under the measure, the latest data with the line labels.
    panel: str | None = None
    # Its long help (batch 29.1, decision 76): a topic, whose text is
    # docs/help/TOPIC.md in the repository, opened by More beside the short
    # text (``help``) in the window's ⓘ panel and the page's "?" tip. ""
    # where there is nothing more to say. Several options may share a topic.
    topic: str = ""
    # GUI editor "choices": True when one item at a time is drawn (the balance
    # of payments' pairs, batch 23): ticking a box unticks the others
    # (``frontend.choices_ticked``), and its parser refuses a list of two.
    one_at_a_time: bool = False


# The tick boxes of the list options (Option.choices). Yield terms: the five
# drawn by default, then the others in term order (each nation's panel offers
# those it has: Canada all but the 20-year since batch 9.3, the U.S. all of
# them since 13.6). Mortgage terms by country. Spreads: the usual pairs (the defaults first); any other pair
# named on the command line gets a box of its own.
# Since batch 50.2 (decision 189) the nominal terms in their order, four to a row (the bills, the short bonds,
# the long ones): the defaults, seven with r30, no longer make a first row of five (before: the five defaults,
# then a row "more").
_YIELD_CHOICES = (
    ("", tuple((term, term) for term in NOMINAL_YIELD_TERMS[:4])),
    ("", tuple((term, term) for term in NOMINAL_YIELD_TERMS[4:8])),
    ("", tuple((term, term) for term in NOMINAL_YIELD_TERMS[8:])),
    (REAL_YIELD_ROW, tuple((term, term) for term in REAL_YIELD_TERMS)),
    # Batch 51.4 (b): the made-up real rates, under the real yields, each nation offering those it has.
    (LESS_TARGET_ROW, tuple((term, term) for term in LESS_TARGET_TERMS)),
    # Batch 51.6: the second made-up real rate, every nation's nominal terms of 5 to 30 years.
    (LESS_LATER_ROW, tuple((term, term) for term in LESS_LATER_TERMS)),
)
_MORTGAGE_CHOICES = (
    # The 15-year Mexico's too (batch 14.3), one row, so that the U.S. panel's two boxes stay side by side.
    ("U.S.", (("30", "30y"), ("15", "15y"))),
    ("Canada", (("5", "5y"), ("3", "3y"), ("1", "1y"), ("5v", "5y var."))),
    # Three nations' (batch 9.4; South Africa's one term, 14.3), on a row of its own so that each nation's
    # panel has its box once, with the margin's field beside it.
    ("Canada, U.S. and South Africa", (("prime", "prime"),)),
    # Without "fixed", as the legends are (batch 10.1).
    # The UK's fixed terms Switzerland's too, and its 10-year (batch 14.3).
    ("UK and Switzerland", (("2f", "2y"), ("3f", "3y"), ("5f", "5y"), ("10f", "10y"), ("svr", "SVR"))),
    # On a row of its own, as the prime rate is, with its margin's field (batch 9.5).
    ("UK, plus a margin", (("tracker", "tracker"),)),
    # The euro area's nations' bands (Germany's, batch 4; France's, Portugal's, Italy's, Spain's, the Netherlands',
    # Finland's and Ireland's, 14.3; Ireland's the first two), Denmark's, and Sweden's, the first two, Czechia's and Hungary's, Poland's and
    # Romania's, the first alone; a nation's panel shows no caption.
    ("Euro area, Denmark, Sweden, Poland, Czechia, Hungary and Romania", (("1-5", "1–5y"), ("5-10", "5–10y"), ("over10", "over 10y"))),
    # Norway's own bands (decision 215), fixed for 1 to 3, 3 to 5 and over 5 years.
    ("Norway", (("1-3", "1–3y"), ("3-5", "3–5y"), ("over5", "over 5y"))),
    # India's one rate, of every new housing loan (decision 264), and Brazil's (batch 14.3).
    ("India and Brazil", (("new", "new loans"),)),
    # Their variable rate (Portugal's, 14.3; Germany's and France's, 9.8; Italy's, 9.9; Spain's, 9.11; the
    # Netherlands', 9.12; Finland's, 9.32; Ireland's, 9.33; Denmark's, 9.34; Norway's floating rate, decision 215), on a
    # row of its own: each panel shows it under the three bands above. Switzerland's variable rate too, Sweden's, Poland's, Czechia's,
    # Hungary's and Romania's (batch 14.3).
    ("Euro area, Denmark, Norway, Switzerland, Sweden, Poland, Czechia, Hungary and Romania, variable", (("var", "variable"),)),
)
# Every nation has both policy terms (batch 9.1).
_POLICY_CHOICES = (("", tuple((term, term) for term in POLICY_TERMS)),)
# The balance of payments' two pairs (batch 23), one at a time (``Option.one_at_a_time``).
_PAYMENTS_CHOICES = (("", (("current", "current account"), ("trade", "trade"))),)
_SPREAD_CHOICES = (
    ("", tuple((f"{a}-{b}", f"{a}–{b}") for a, b in DEFAULT_SPREADS)),
    # 10y-3m and 30y-10y, defaults with 10y-2y until batch 50.2 (decision 189), offered first.
    ("", tuple((f"{a}-{b}", f"{a}–{b}") for a, b in (("10y", "3m"), ("30y", "10y"), ("2y", "3m"), ("5y", "2y"), ("30y", "2y")))),
    # The UK's own until it had a 2-year (batch 3 to 50.4); the U.S. has them too.
    ("", tuple((f"{a}-{b}", f"{a}–{b}") for a, b in (("10y", "5y"), ("20y", "10y"), ("20y", "5y")))),
)
# The spreads the Compare tab's boxes offer (batch 54.5 (b)): each pair a nation's list offers, those of
# ``_SPREAD_CHOICES`` in their order, then a nation's own default none of them is (Spain's 10y-3y, batch 51.3), then a
# box of a nation's own (``Nation.own_boxes``: Spain's 5y-3y, decision 227).
_COMPARE_SPREADS = tuple(dict.fromkeys(
    [tuple(value.split("-")) for _caption, boxes in _SPREAD_CHOICES for value, _box in boxes]
    + [pair for nation in NATIONS for field, pairs in nation.own_defaults if field == "spread_pairs" for pair in pairs]
    + [tuple(value.split("-")) for nation in NATIONS for field, values in nation.own_boxes if field == "spread_pairs"
       for value in values]
))
# The aggregate debts (batch 10.4), one to a row: only the panels of the
# nations with two show them (Terry, 2026-10-13: "a pair of tick boxes"): the
# UK's gross and net, seventeen nations' at face value and at market value
# (batches 54.37 and 54.55; their gross box's caption in ``frontend._nation_box``),
# China's official debt and the IMF's estimate (decision 272), Mexico's general
# government's and its public sector's (decision 274), South Africa's national
# government's and its general government's, Brazil's by the BIS's measure and by
# its central bank's (batch 14.3).
_AGGREGATE_CHOICES = (
    ("", (("gross", "Gross (general government)"),)),
    ("", (("net", "Net (public sector, ex banks)"),)),
    ("", (("market", "Market value"),)),
    ("", (("imf", "IMF estimate"),)),
    ("", (("public", "Public sector"),)),
    ("", (("general", "General government"),)),
    ("", (("bcb", "Central bank's measure"),)),
)
# The comparison chart's measures (batch 26), one at a time. The boxes share
# their columns across the rows, and the block may be no wider in one column
# than the column's default (the regression block's two columns): eleven
# terms on one row doubled the column's width. So the yield terms five to a
# row at most, as their own boxes are (``_YIELD_CHOICES``), and no row
# captioned at its left: a caption's column alone took 45 px. Batch 26.2
# (Terry, 2026-11-12, decision 147): "Say “Bond yields” in that block", "a
# similar heading for the “r5” etc. choices so it is clear what they
# represent", and the amounts named in full, "TTM interest paid on public
# debt" and "Public debt". A row with no boxes is a heading over the rows
# after it (``frontend.choice_rows``); a third, "Other measures", keeps the
# real yields' heading from seeming to cover the rest. A row of one box spans
# the block in the window, so a long name widens no column of the terms'.
# Batch 51.2 (Terry's item 6 of 2026-12-01, decision 198: the boxes spread over the column): each heading's boxes in
# one row, which flows on its own, as many to a row as the column's width gives them (the window's
# ``gui._ChoicesEditor`` in its grouped form, a ``_Flow`` for each; the page's row a wrapping container), so that no
# group's long name widens another's columns or the column. The terms in their order, as the nations' are. Before it,
# one grid for all: the terms five, three and three to a row, the other measures one to a row (batch 47.4: a row of
# two shared its grid columns with the terms, and "Current account balance" widened the window's column; verify_gui's
# 31.2, Refresh 273 px, Reset 274).
_COMPARE_CHOICES = (
    ("Bond yields", ()),
    ("", tuple((term, term) for term in NOMINAL_YIELD_TERMS)),
    ("Real bond yields (inflation-linked)", ()),
    ("", tuple((term, term) for term in REAL_YIELD_TERMS)),
    # Batch 54.5 (Terry, 2026-12-15, decision 216): the made-up real rates, each under a heading saying what it is.
    ("Bond yields less inflation target", ()),
    ("", tuple((term, term) for term in LESS_TARGET_TERMS)),
    ("Bond yields less later inflation", ()),
    ("", tuple((term, term) for term in LESS_LATER_TERMS)),
    # Batch 54.5 (b) (decision 216): the spreads, each pair a nation's list offers (``_COMPARE_SPREADS``); a pair typed
    # on the command line is a box of a row "other" (``frontend.choice_rows``).
    ("Bond yield spreads", ()),
    ("", tuple((f"{a}-{b}", f"{a}–{b}") for a, b in _COMPARE_SPREADS)),
    ("Other measures", ()),
    ("", (
        ("policy", "Policy rate"), ("mortgage", "Mortgage rate"), ("inflation", "Inflation"),
        ("cpi", "Consumer price index"), ("debt", "Public debt"),
        ("market", "Debt at market value"), ("gap", "Market over face value"),  # batch 54.55
        ("gdp", "TTM GDP"),
        ("interest", "TTM interest paid on public debt"), ("listed", "Listed companies' value"),  # 25.1
        ("population", "Population"),
        ("density", "Population density"),  # batch 54.6
    )),
    # Batch 54.1; under a heading of their own since 54.54 (Terry, 2026-12-25: "a separate sub-option under ‘Exchange
    # rates’ is more appropriate just for human friendliness"), one measure of ten boxes having no place for a box under it.
    ("Exchange rates", ()),
    ("", (("fx", "As quoted"), (REAL_FX_MEASURE, "Inflation adjusted"))),
    # 56.3: the commodities' own prices, the same way.
    ("Commodity prices", ()),
    ("", ((COMMODITIES_MEASURE, "As quoted"), (REAL_COMMODITIES_MEASURE, "Inflation adjusted"))),
    # Batch 57: the share-price indexes, the same way.
    ("Share prices", ()),
    ("", (("shares", "As published"), (REAL_SHARES_MEASURE, "Inflation adjusted"))),
    # 14.0: the companies' market values, the same way.
    ("Companies' market values", ()),
    ("", ((COMPANIES_MEASURE, "As traded"), (REAL_COMPANIES_MEASURE, "Inflation adjusted"))),
    # Batch 47.4: the balance of payments' two balances under a heading of their own, as the nations' charts offer the pair.
    ("Balance of payments", ()),
    ("", (("current", "Current account balance"), ("trade", "Trade balance"))),
)
# The base nation's boxes (batch 26.3; Terry, 2026-11-12: "a copy of the
# national option boxes"), one at a time, each written by its first code.
# In rows: Canada and the U.S., Europe's nations, then the others (Japan,
# Australia, South Korea, India, China, Mexico, South Africa, Brazil, New Zealand). The longest row sets the window's column width through the
# comparison's block: Australia's box (9.22) in one row with Europe's had
# widened it 75 px, and an eighth European's (Finland, 14.3) would by 80, so
# Europe's nations go on to other rows after seven, those by name: the boxes stand in columns, and Denmark's
# (decision 212) after Ireland's, under France's, would widen its column, and the window's, by 17 px. They stand four to a
# row since Sweden's (14.3), a sixth, which put Switzerland's under Spain's and widened the window's column by 24 px. The European
# Union, no nation, has a row of its own after theirs (14.3): among them by name its box stood second and Switzerland's fourth, and
# both widened the column. With Poland's, Czechia's, Hungary's and Romania's (14.3) Norway's stands third in its row and makes
# the column 760 px, 3 more; ⚠ from 770 the refresh's block takes a third column, its minutes under their box (2026-12-27). The others stand
# two to a row (decision 264), Japan and Australia, then South Korea and India, China and Mexico, South Africa and Brazil, and New Zealand: a fourth in one row would put "South
# Korea" third in it, not last, where it widened the column by 28 px (decision 260).
_EUROPEAN_KEYS = ("uk", "de", *EUROSTAT_NATION_KEYS, "ch", "is")
_EUROPEANS_A_ROW = 7
_MORE_EUROPEANS_A_ROW = 4
_OTHERS_A_ROW = 2
_EUROPEANS = [nation for nation in NATIONS if nation.key in _EUROPEAN_KEYS and nation.key != EUROPEAN_UNION_KEY]
_EUROPEANS[_EUROPEANS_A_ROW:] = sorted(_EUROPEANS[_EUROPEANS_A_ROW:], key=lambda nation: nation.name)
_OTHERS = [nation for nation in TRUE_NATIONS[2:] if nation.key not in _EUROPEAN_KEYS]
_BASE_CHOICES = tuple(
    ("", tuple((nation.codes[0], nation.name) for nation in row))
    for row in (NATIONS[:2],
                _EUROPEANS[:_EUROPEANS_A_ROW],
                *(_EUROPEANS[first : first + _MORE_EUROPEANS_A_ROW] for first in range(_EUROPEANS_A_ROW, len(_EUROPEANS), _MORE_EUROPEANS_A_ROW)),
                [nation for nation in NATIONS if nation.key == EUROPEAN_UNION_KEY],
                *(_OTHERS[first : first + _OTHERS_A_ROW] for first in range(0, len(_OTHERS), _OTHERS_A_ROW)))
    if row
)
# The commodities', in a block of their own after the nations' (56.1; Terry, 2026-12-26), one choice with them still. Gold and
# silver (54.13; Terry, 2026-12-17: "two additional ‘base nation’ options should be present: Gold and Silver (meaning one troy
# oz in each case)"), greyed unless the measure is the exchange rates or the commodities' prices (``base_items_idle_reasons``). Each a row's cell, as many
# to a row as fit.
_BASE_COMMODITIES = (("", tuple((nation.codes[0], f"{nation.name} ({COMMODITY_UNITS[nation.currency].box})") for nation in COMMODITIES)),)

# Help-listing sections, in display order: key -> heading (and any notes).
# The GUI titles its panels with the heading up to the first " (" or ":".
GROUPS: dict[str, str] = {
    "country": "Country selection:",
    # 56.1 (Terry, 2026-12-26): "their own parallel block called ‘Commodities’".
    "commodities": (
        "Commodities (a chart of each one's price in the currencies ticked, after the\n"
        'nations\'):'
    ),
    # Batch 57 (Terry, 2026-12-26): "a third parallel block ... much like the ‘Commodities’ block, but for ‘Equities’".
    "equities": (
        "Equities (a chart of each nation's share prices, by the month, in the\n"
        'currencies ticked, after the commodities\'):'
    ),
    # 14.0 (Terry, 2026-12-26 and 29): the largest companies, a fourth block of the kind.
    "companies": (
        "Companies (a chart of each one's market value, by the quarter, in U.S. dollars\n"
        "and the currencies ticked, after the share prices'; and of a share's price,\n"
        "earnings and revenue):"
    ),
    "compare": (
        'Comparison chart (a prototype; one measure, a curve for each nation\n'
        'ticked, on a chart after theirs; at least "com"):'
    ),
    "curves": (
        "Curve selection (naming any series, one of these or a rate, the price index\n"
        "or the population below, shows *only* the series named; ``--no-`` forms hide\n"
        "those drawn by default, the 10-year yield, the policy rate, inflation and the\n"
        "mortgage rates):"
    ),
    "rates": (
        'Rates on the yield axis (policy, inflation and mortgages drawn by default,\n'
        'spreads when named; at least "po", "inf", "mo", "sp"):'
    ),
    "extra": (
        "The consumer price index, the population, share prices or exchange rates,\n"
        "each on an axis of its own (two kinds of unit on the right at most, the\n"
        "amounts one of them; each only when named, as a series is; at least \"cp\",\n"
        '"pop", "sto", "fx"):'
    ),
    # Terry's words (2026-11-17, batch 47.1): the balance of payments has been
    # one of the amounts -r, -p and --constant act on since batch 23.
    "units": "Measure of debt, GDP, interest paid, and BOP:",
    # Batch 54.17: what acts on every chart, the nations' and the comparison alike.
    "general": 'General options, on every chart (at least "ttm", "end-r"):',
    "labels": "Line labels and regression segments (--reg needs at least \"reg\"):",
    "dates": "Date window (YYYY, YYYY-MM or YYYY-MM-DD; '/' also accepted):",
    "latest": "Latest data (at least \"cur\"; --auto-refresh \"au\"):",
    "canvas": "Final canvas size in pixels (4:3 assumed when only one dimension is given):",
    "yield": "Yield-axis limits (percent):",
    "dollar": (
        "Right-axis limits (suffixes k/m/b/t; unsuffixed values are billions;\n"
        "with -r, percentages such as 150%):"
    ),
    # Batch 55: the program's own rules, in a window and on a page of their own.
    "settings": 'The program\'s own rules, each with a default and bounds (at least "set"):',
    "interface": 'Interface (--gui spelled in full; --save at least "sa", --hover "ho"):',
}

# The block of the control column that holds what a company's chart draws (14.1), a key of ``frontend.CONTROL_BLOCKS``.
COMPANY_CURVES_BLOCK = "company-curves"

OPTIONS: tuple[Option, ...] = (
    # Country selection: argparse store_true flags; no flag at all means both.
    # Each nation's topic (batch 29.2c, decision 79) is a page of its own
    # that links to the curves' pages rather than repeating them.
    Option(
        "cdn", Kind.SWITCH, ("show_cdn",), "country", "--C / -C / --canada / --cdn", "Canadian chart only",
        names=("canada", "cdn"), flag="--C", flag_help="Canadian chart only", label="Canada", topic="canada",
    ),
    Option(
        "us", Kind.SWITCH, ("show_us",), "country", "--U / -U / --us / --usa", "U.S. chart only",
        names=("us", "usa"), flag="--U", flag_help="U.S. chart only", label="United States", topic="united-states",
    ),
    # The other nations (batch 3 the UK, batch 4 Germany): drawn only when
    # named, and named only by --nations:LIST (Terry, 2026-10-07; batch 3 had
    # --uk / --gb, batch 4's draft --ger). Switches still, so the window and
    # the page have a tick box for each; ``command_line=False`` keeps them off
    # the command line, which writes them as --nations:LIST
    # (``command_line_tokens``). Their names are kept for that tick box's
    # key and for messages; ``switch_of`` relates a nation to its switch.
    Option(
        "uk", Kind.SWITCH, ("show_uk",), "country", "--nations:gb",
        "the UK's chart (only when named; with\n-c or -u, those too)",
        names=("uk", "gb"), shortest=2, label="United Kingdom", command_line=False, topic="united-kingdom",
    ),
    Option(
        "germany", Kind.SWITCH, ("show_de",), "country", "--nations:de",
        "Germany's chart (only when named; with\n-c or -u, those too)",
        names=("germany",), shortest=3, label="Germany", command_line=False, topic="germany",
    ),
    # Batch 14.3: France, as Germany.
    Option(
        "france", Kind.SWITCH, ("show_fr",), "country", "--nations:fr",
        "France's chart (only when named; with\n-c or -u, those too)",
        names=("france",), shortest=3, label="France", command_line=False, topic="france",
    ),
    # Batch 14.3: Portugal, as France.
    Option(
        "portugal", Kind.SWITCH, ("show_pt",), "country", "--nations:pt",
        "Portugal's chart (only when named; with\n-c or -u, those too)",
        names=("portugal",), shortest=3, label="Portugal", command_line=False, topic="portugal",
    ),
    # Batch 14.3: Italy, as France.
    Option(
        "italy", Kind.SWITCH, ("show_it",), "country", "--nations:it",
        "Italy's chart (only when named; with\n-c or -u, those too)",
        names=("italy",), shortest=3, label="Italy", command_line=False, topic="italy",
    ),
    # Batch 14.3: Spain, as France.
    Option(
        "spain", Kind.SWITCH, ("show_es",), "country", "--nations:es",
        "Spain's chart (only when named; with\n-c or -u, those too)",
        names=("spain",), shortest=3, label="Spain", command_line=False, topic="spain",
    ),
    # Batch 14.3: the Netherlands, as France.
    Option(
        "netherlands", Kind.SWITCH, ("show_nl",), "country", "--nations:nl",
        "the Netherlands' chart (only when\nnamed; with -c or -u, those too)",
        names=("netherlands",), shortest=3, label="Netherlands", command_line=False, topic="netherlands",
    ),
    # Batch 14.3: Japan (decision 188), on readers of its own (jp_data).
    Option(
        "japan", Kind.SWITCH, ("show_jp",), "country", "--nations:jp",
        "Japan's chart (only when named; with\n-c or -u, those too)",
        names=("japan",), shortest=3, label="Japan", command_line=False, topic="japan",
    ),
    # Batch 14.3: Australia (decision 195), on readers of its own (au_data).
    Option(
        "australia", Kind.SWITCH, ("show_au",), "country", "--nations:au",
        "Australia's chart (only when named;\nwith -c or -u, those too)",
        names=("australia",), shortest=3, label="Australia", command_line=False, topic="australia",
    ),
    # Batch 14.3: Finland (decision 210), as France.
    Option(
        "finland", Kind.SWITCH, ("show_fi",), "country", "--nations:fi",
        "Finland's chart (only when named; with\n-c or -u, those too)",
        names=("finland",), shortest=3, label="Finland", command_line=False, topic="finland",
    ),
    # Batch 14.3: Ireland (decision 211), as France.
    Option(
        "ireland", Kind.SWITCH, ("show_ie",), "country", "--nations:ie",
        "Ireland's chart (only when named; with\n-c or -u, those too)",
        names=("ireland",), shortest=3, label="Ireland", command_line=False, topic="ireland",
    ),
    # Batch 14.3: Denmark (decision 212), as France, with its own krone and policy rate.
    Option(
        "denmark", Kind.SWITCH, ("show_dk",), "country", "--nations:dk",
        "Denmark's chart (only when named; with\n-c or -u, those too)",
        names=("denmark",), shortest=3, label="Denmark", command_line=False, topic="denmark",
    ),
    # Batch 14.3: Norway (decision 215), as Denmark, its policy rate the BIS's, its mortgage rates Statistics Norway's.
    Option(
        "norway", Kind.SWITCH, ("show_no",), "country", "--nations:no",
        "Norway's chart (only when named; with\n-c or -u, those too)",
        names=("norway",), shortest=3, label="Norway", command_line=False, topic="norway",
    ),
    # Batch 14.3: South Korea (decision 260), on readers of its own (kr_data).
    Option(
        "south-korea", Kind.SWITCH, ("show_kr",), "country", "--nations:kr",
        "South Korea's chart (only when named;\nwith -c or -u, those too)",
        names=("south-korea",), shortest=3, label="South Korea", command_line=False, topic="south-korea",
    ),
    # Batch 14.3: India (decision 264), on readers of its own (in_data).
    Option(
        "india", Kind.SWITCH, ("show_in",), "country", "--nations:in",
        "India's chart (only when named; with\n-c or -u, those too)",
        names=("india",), shortest=3, label="India", command_line=False, topic="india",
    ),
    # Batch 14.3: China (decision 271), on readers of its own (cn_data).
    Option(
        "china", Kind.SWITCH, ("show_cn",), "country", "--nations:cn",
        "China's chart (only when named; with\n-c or -u, those too)",
        names=("china",), shortest=3, label="China", command_line=False, topic="china",
    ),
    # Batch 14.3: Mexico, on readers of its own (mx_data).
    Option(
        "mexico", Kind.SWITCH, ("show_mx",), "country", "--nations:mx",
        "Mexico's chart (only when named; with\n-c or -u, those too)",
        names=("mexico",), shortest=3, label="Mexico", command_line=False, topic="mexico",
    ),
    # Batch 14.3: South Africa, on readers of its own (za_data). "--sou", South Korea's before it, is either's now, so refused.
    Option(
        "south-africa", Kind.SWITCH, ("show_za",), "country", "--nations:za",
        "South Africa's chart (only when named;\nwith -c or -u, those too)",
        names=("south-africa",), shortest=3, label="South Africa", command_line=False, topic="south-africa",
    ),
    # Batch 14.3: Brazil, on readers of its own (br_data).
    Option(
        "brazil", Kind.SWITCH, ("show_br",), "country", "--nations:br",
        "Brazil's chart (only when named; with\n-c or -u, those too)",
        names=("brazil",), shortest=3, label="Brazil", command_line=False, topic="brazil",
    ),
    # Batch 14.3: Switzerland, on readers of its own (ch_data).
    Option(
        "switzerland", Kind.SWITCH, ("show_ch",), "country", "--nations:ch",
        "Switzerland's chart (only when named; with\n-c or -u, those too)",
        names=("switzerland",), shortest=3, label="Switzerland", command_line=False, topic="switzerland",
    ),
    # Batch 14.3: Sweden, as Denmark, its yields and its policy rate the Riksbank's (se_data).
    Option(
        "sweden", Kind.SWITCH, ("show_se",), "country", "--nations:se",
        "Sweden's chart (only when named; with\n-c or -u, those too)",
        names=("sweden",), shortest=3, label="Sweden", command_line=False, topic="sweden",
    ),
    # Batch 14.3: New Zealand, on readers of its own (nz_data). At least --new-, "new" being India's and Brazil's mortgage term.
    Option(
        "new_zealand", Kind.SWITCH, ("show_nz",), "country", "--nations:nz",
        "New Zealand's chart (only when named; with\n-c or -u, those too)",
        names=("new-zealand",), shortest=3, label="New Zealand", command_line=False, topic="new-zealand",
    ),
    # Batch 14.3: Iceland, on readers of its own (is_data).
    Option(
        "iceland", Kind.SWITCH, ("show_is",), "country", "--nations:is",
        "Iceland's chart (only when named; with\n-c or -u, those too)",
        names=("iceland",), shortest=3, label="Iceland", command_line=False, topic="iceland",
    ),
    # Batch 14.3: Poland, as Denmark, its overnight rate its central bank's (ce_data), as the three after it. At least --pola, --pol being --policy.
    Option(
        "poland", Kind.SWITCH, ("show_pl",), "country", "--nations:pl",
        "Poland's chart (only when named; with\n-c or -u, those too)",
        names=("poland",), shortest=3, label="Poland", command_line=False, topic="poland",
    ),
    # Batch 14.3: Czechia, the same.
    Option(
        "czechia", Kind.SWITCH, ("show_cz",), "country", "--nations:cz",
        "Czechia's chart (only when named; with\n-c or -u, those too)",
        names=("czechia",), shortest=3, label="Czechia", command_line=False, topic="czechia",
    ),
    # Batch 14.3: Hungary, the same, its yields its debt agency's.
    Option(
        "hungary", Kind.SWITCH, ("show_hu",), "country", "--nations:hu",
        "Hungary's chart (only when named; with\n-c or -u, those too)",
        names=("hungary",), shortest=3, label="Hungary", command_line=False, topic="hungary",
    ),
    # Batch 14.3: Romania, the same, its yields its central bank's fixing's.
    Option(
        "romania", Kind.SWITCH, ("show_ro",), "country", "--nations:ro",
        "Romania's chart (only when named; with\n-c or -u, those too)",
        names=("romania",), shortest=3, label="Romania", command_line=False, topic="romania",
    ),
    # Batch 14.3: the European Union, its 27 members as one, on the euro nations' code (euro_data).
    Option(
        "european_union", Kind.SWITCH, ("show_eu",), "country", "--nations:eu",
        "the European Union's chart, its 27\nmembers as one (only when named; with\n-c or -u, those too)",
        names=("european-union",), shortest=3, label="European Union", command_line=False, topic="european-union",
    ),
    # 54.14 (Terry, 2026-12-18): gold and silver, boxes like the nations', and chosen together with them, so in their group; in
    # a block of their own since 56.1, live whether the exchange rates are drawn or not. Another commodity (56.2) is an entry of
    # ``config.NATIONS`` and one here.
    Option(
        "gold", Kind.SWITCH, ("show_xau",), "country", "--commodities:gold",
        "gold's chart, its price in each currency\n(only when named); with --compare:fx, a\ncurve on that chart too",
        names=("gold",), shortest=3, label="Gold", command_line=False, panel="commodities", topic="gold-and-silver",
    ),
    Option(
        "silver", Kind.SWITCH, ("show_xag",), "country", "--commodities:silver",
        "silver's chart, its price in each currency\n(only when named); with --compare:fx, a\ncurve on that chart too",
        names=("silver",), shortest=3, label="Silver", command_line=False, panel="commodities", topic="gold-and-silver",
    ),
    # 56.2 (c) (11.6): two metals more.
    Option(
        "platinum", Kind.SWITCH, ("show_xpt",), "country", "--commodities:platinum",
        "platinum's chart, its price in each\ncurrency (only when named); with\n--compare:fx, a curve on that chart too",
        names=("platinum",), shortest=3, label="Platinum", command_line=False, panel="commodities", topic="gold-and-silver",
    ),
    Option(
        "palladium", Kind.SWITCH, ("show_xpd",), "country", "--commodities:palladium",
        "palladium's chart, its price in each\ncurrency (only when named); with\n--compare:fx, a curve on that chart too",
        names=("palladium",), shortest=3, label="Palladium", command_line=False, panel="commodities", topic="gold-and-silver",
    ),
    # 56.2 (11.3, 11.5), in Terry's order (56.6): copper, energy (the EIA's by the day, Alberta's two and the World Bank's two gases by the month), the grains and soybeans.
    Option(
        "copper", Kind.SWITCH, ("show_cpr",), "country", "--commodities:copper",
        "copper's chart, its price a tonne in each\ncurrency, by the month (only when named);\nwith --compare:fx, a curve on that chart too",
        names=("copper",), shortest=3, label="Copper", command_line=False, panel="commodities", topic="monthly-prices",
    ),
    # 56.2 (d), 14.12: the other base metals and iron ore.
    *(_monthly_price(*row) for row in (
        ("aluminium", "alu", "Aluminium", "aluminium"),
        ("nickel", "nkl", "Nickel", "nickel"),
        ("zinc", "znc", "Zinc", "zinc"),
        ("lead", "led", "Lead", "lead"),
        ("tin", "tin", "Tin", "tin"),
        ("ironore", "iro", "Iron ore", "iron ore"),
    )),
    Option(
        "wti", Kind.SWITCH, ("show_wti",), "country", "--commodities:wti",
        "WTI crude oil's chart, its price a barrel\nin each currency (only when named); with\n--compare:fx, a curve on that chart too",
        names=("wti",), shortest=3, label="WTI crude oil", command_line=False, panel="commodities", topic="energy-prices",
    ),
    Option(
        "brent", Kind.SWITCH, ("show_brt",), "country", "--commodities:brent",
        "Brent crude oil's chart, its price a\nbarrel in each currency (only when\nnamed); with --compare:fx, a curve on\nthat chart too",
        names=("brent",), shortest=3, label="Brent crude oil", command_line=False, panel="commodities", topic="energy-prices",
    ),
    # Alberta's oil and gas (56.10), by the month.
    Option(
        "wcs", Kind.SWITCH, ("show_wcs",), "country", "--commodities:wcs",
        "WCS crude oil's chart, its price a barrel\nin each currency, by the month (only when\nnamed); with --compare:fx, a curve on that\nchart too",
        names=("wcs",), shortest=3, label="WCS crude oil", command_line=False, panel="commodities", topic="monthly-prices",
    ),
    Option(
        "gasoline", Kind.SWITCH, ("show_gsl",), "country", "--commodities:gasoline",
        "New York Harbor gasoline's chart, its\nprice a U.S. gallon in each currency\n(only when named); with --compare:fx, a\ncurve on that chart too",
        names=("gasoline",), shortest=3, label="NYH gasoline", command_line=False, panel="commodities", topic="energy-prices",
    ),
    Option(
        "diesel", Kind.SWITCH, ("show_dsl",), "country", "--commodities:diesel",
        "New York Harbor diesel's chart, its price\na U.S. gallon in each currency (only when\nnamed); with --compare:fx, a curve on\nthat chart too",
        names=("diesel",), shortest=3, label="NYH diesel", command_line=False, panel="commodities", topic="energy-prices",
    ),
    Option(
        "henryhub", Kind.SWITCH, ("show_hhg",), "country", "--commodities:henryhub",
        "the Henry Hub's natural gas's chart, its\nprice a million Btu in each currency (only\nwhen named); with --compare:fx, a curve on\nthat chart too",
        names=("henryhub",), shortest=3, label="Henry Hub NG", command_line=False, panel="commodities", topic="energy-prices",
    ),
    Option(
        "aeco", Kind.SWITCH, ("show_aec",), "country", "--commodities:aeco",
        "AECO natural gas's chart, its price a\nmillion Btu in each currency, by the month\n(only when named); with --compare:fx, a\ncurve on that chart too",
        names=("aeco",), shortest=3, label="AECO NG", command_line=False, panel="commodities", topic="monthly-prices",
    ),
    Option(
        "europegas", Kind.SWITCH, ("show_eug",), "country", "--commodities:europegas",
        "Europe's natural gas's chart, its price a\nmillion Btu in each currency, by the month\n(only when named); with --compare:fx, a\ncurve on that chart too",
        names=("europegas",), shortest=3, label="Europe NG", command_line=False, panel="commodities", topic="monthly-prices",
    ),
    Option(
        "japanlng", Kind.SWITCH, ("show_lng",), "country", "--commodities:japanlng",
        "Japan's liquefied natural gas's chart, its\nimport price a million Btu in each\ncurrency, by the month (only when named);\nwith --compare:fx, a curve on that chart too",
        names=("japanlng",), shortest=3, label="Japan LNG", command_line=False, panel="commodities", topic="monthly-prices",
    ),
    _monthly_price("coal", "coa", "Coal", "coal"),
    Option(
        "wheat", Kind.SWITCH, ("show_wht",), "country", "--commodities:wheat",
        "wheat's chart, its price a tonne in each\ncurrency, by the month (only when named);\nwith --compare:fx, a curve on that chart too",
        names=("wheat",), shortest=3, label="Wheat", command_line=False, panel="commodities", topic="monthly-prices",
    ),
    Option(
        "rice", Kind.SWITCH, ("show_ric",), "country", "--commodities:rice",
        "rice's chart, its price a tonne in each\ncurrency, by the month (only when named);\nwith --compare:fx, a curve on that chart too",
        names=("rice",), shortest=3, label="Rice", command_line=False, panel="commodities", topic="monthly-prices",
    ),
    Option(
        "soybeans", Kind.SWITCH, ("show_soy",), "country", "--commodities:soybeans",
        "soybeans' chart, their price a tonne in\neach currency, by the month (only when\nnamed); with --compare:fx, a curve on\nthat chart too",
        names=("soybeans",), shortest=3, label="Soybeans", command_line=False, panel="commodities", topic="monthly-prices",
    ),
    Option(
        "maize", Kind.SWITCH, ("show_maz",), "country", "--commodities:maize",
        "maize's (corn's) chart, its price a tonne\nin each currency, by the month (only when\nnamed); with --compare:fx, a curve on\nthat chart too",
        names=("maize",), shortest=3, label="Maize", command_line=False, panel="commodities", topic="monthly-prices",
    ),
    # By the kilogram (14.12).
    *(_monthly_price(*row) for row in (
        ("coffee", "cof", "Coffee", "coffee", "kilogram"),
        ("cocoa", "coc", "Cocoa", "cocoa", "kilogram"),
        ("sugar", "sug", "Sugar", "sugar", "kilogram"),
        ("cotton", "ctn", "Cotton", "cotton", "kilogram"),
        ("beef", "bee", "Beef", "beef", "kilogram"),
    )),
    # Batch 57 (Terry, 2026-12-26: "Initially, it would just have the major indexes"; "start with the national indexes alone"):
    # the nations' share-price indexes, a block of their own after the commodities', chosen and reset with the nations as they are.
    *(Option(
        f"shares-{nation.codes[0].removeprefix('eq')}", Kind.SWITCH, (nation.show_field,), "country", f"--equities:{nation.codes[0].removeprefix('eq')}",
        f"the chart of {nation.name}, the OECD's index\nby the month, in its own currency and in\nthose of the nations ticked, at 100 on its\nfirst month (only when named); with\n--compare:shares, a curve on that chart too",
        names=(f"shares-{nation.codes[0].removeprefix('eq')}",), shortest=9, label=nation.name, command_line=False, panel="equities", topic="share-prices",
    ) for nation in EQUITIES),
    # The same by the nations' codes, for when there are more than two
    # (batch 2). The command line turns it into the switches of the nations it
    # names (``cli.sort_tokens``), so it sets no field of its own and has no
    # control: the window and the page show the switches.
    Option(
        "nations", Kind.VALUE, (), "country", "--nations:LIST / --na:LIST",
        "the charts of these nations only, by\ncode: ca or cdn, us, gb or uk, de, ger\nor deu, fr or fra, pt or prt, it or ita,\nes or esp, nl or nld, jp or jpn, au or\naus, fi or fin, ie or irl, dk or dnk,\nno or nor, kr or kor or rok, in or ind,\ncn or chn, mx or mex, za or zaf, br or\nbra, ch or che, se or swe, nz or nzl, is or isl,\npl or pol, cz or cze, hu or hun, ro or rou,\neu or eu27 (--nations:ca,us); the\nonly way to name the UK's, Germany's,\nFrance's, Portugal's, Italy's, Spain's,\nthe Netherlands', Japan's, Australia's,\nFinland's, Ireland's, Denmark's,\nNorway's, South Korea's, India's,\nChina's, Mexico's, South Africa's,\nBrazil's, Switzerland's, Sweden's, New\nZealand's, Iceland's, Poland's, Czechia's,\nHungary's, Romania's and the European\nUnion's",
        names=("nations",), shortest=2, parse=parse_nations, in_gui=False,
    ),
    # 56.1: the commodities by name, as --nations names the nations, to which it adds ("--na:ca --comm:gold"); alone, their charts
    # alone. --nations takes their codes too, as it did before 11.0. At least "comm": --com is the comparison's.
    Option(
        "commodities", Kind.VALUE, (), "commodities", "--commodities:LIST / --comm:LIST",
        textwrap.fill("the charts of these commodities, " + ", ".join(commodity_word(nation) for nation in COMMODITIES[:-1]) + f" or {commodity_word(COMMODITIES[-1])}, with those of the nations named:", 42, break_on_hyphens=False) + "\neach one's price in the nations'\n"
        "currencies, else in U.S. dollars, with\n--fx or without; with --treat and\n--compare:fx, a curve on that chart too;\n--compare:commodities compares the prices\n"
        "(--nations:xau,xag names them as well)",
        names=("commodities",), shortest=4, parse=parse_commodities, in_gui=False,
    ),
    # Batch 57: by the nations' codes, to which it adds as --commodities does. At least "eq": --e is the End.
    Option(
        "equities", Kind.VALUE, (), "equities", "--equities:LIST / --eq:LIST",
        "the charts of these nations' share prices,\nby their codes (--equities:ca,us,de), ea\nthe euro area's, with the charts of the\nnations named: the OECD's index by the\n"
        "month in its own currency and in the\nnations' currencies, the lines at 100 on\ntheir first common date;\n--compare:shares compares them on one\nchart",
        names=("equities",), shortest=2, parse=parse_equities, in_gui=False,
    ),
    # 14.0 (Terry, 2026-12-26: "some of the most highly-capitalized global corporations"): a block of their own after the share
    # indexes', chosen and reset with the nations as those are.
    *(Option(
        f"company-{company.codes[0]}", Kind.SWITCH, (company.show_field,), "country", f"--companies:{company.codes[0]}",
        f"the chart of {company.name}'s market value, by the\nquarter, in U.S. dollars and in the\ncurrencies of the nations ticked (only when\nnamed); with --compare:companies, a curve\non that chart too",
        names=(f"company-{company.codes[0]}",), shortest=len(f"company-{company.codes[0]}"), label=company.name, command_line=False, panel="companies", topic="companies",
    ) for company in COMPANIES),
    # By their shares' symbols or names, to which it adds as --commodities does. At least "compan": --compa is --compare.
    Option(
        "companies", Kind.VALUE, (), "companies", "--companies:LIST / --compan:LIST",
        "the charts of these companies' market\nvalues, by their shares' symbols or names\n(--companies:nvda,apple), with the charts\nof the nations named: the price of a share\n"
        "times the shares, at each quarter's end;\nbefore a listing, an estimate, dashed;\n--compare:companies compares them on one\nchart",
        names=("companies",), shortest=6, parse=parse_companies, in_gui=False,
    ),
    # 14.0 (Terry, 2026-12-26: "the individual companies should be usable as a currency if ‘Also use as currency’ is ticked"): what
    # --treat-as-currency is to the commodities. At least "treat-c", whose hyphen is no letter.
    Option(
        "treat-companies-as-currency", Kind.FLAG, ("companies_as_currencies",), "companies", "--treat-companies / --no-treat-companies",
        "off by default: each company named also\ncounts as a currency among those ticked, one\nunit the whole company: a curve on another\ncompany's, a commodity's or a share index's\n"
        "chart and among the exchange rates compared\n(a master of it, --master:NVDA, works either\nway)",
        names=("treat-companies-as-currency",), shortest=6, label="Also treat as currency", topic="companies",
    ),
    # 14.1 (Terry, 2026-12-26: "market value would be the default measure ... but for drawing just curves, ‘Share price’, ‘Earnings per
    # share’, and ‘Revenue per share’ may be selectable as well"): what every company's chart draws, in a block of their own that a
    # company's tab alone shows (``frontend.COMPANIES_ONLY_BLOCKS``).
    Option(
        "market-value", Kind.FLAG, ("company_value",), "companies", "--market-value / --no-market-value",
        "on by default: a company's market value on\nits chart, in U.S. dollars and in each\ncurrency ticked (at least --mark); the\ncomparison draws it either way",
        names=("market-value",), shortest=4, label="Market value", panel=COMPANY_CURVES_BLOCK, topic="companies",
    ),
    Option(
        "share-price", Kind.FLAG, ("company_price",), "companies", "--share-price / --no-share-price",
        "off by default: the price of a share of each\ncompany named, at each quarter's end, in the\nshares of today and in U.S. dollars, or the\nmaster's currency (at least --shar); before a\nlisting, dashed, an estimate",
        names=("share-price",), shortest=4, label="Share price", panel=COMPANY_CURVES_BLOCK, topic="companies",
    ),
    Option(
        "earnings-per-share", Kind.FLAG, ("company_earnings",), "companies", "--earnings / --no-earnings",
        "off by default: what a share of each company\nnamed earned over the twelve months to each\nof its quarters' ends, diluted, as its reports\nfirst gave it (at least --earn), on a linear\naxis, since it can be a loss",
        names=("earnings-per-share",), shortest=4, label="Earnings per share", panel=COMPANY_CURVES_BLOCK, topic="companies",
    ),
    Option(
        "revenue-per-share", Kind.FLAG, ("company_revenue",), "companies", "--revenue / --no-revenue",
        "off by default: each company's revenue over\nthe same twelve months, over the same shares\n(at least --reve; a government's is\n--own-revenue)",
        names=("revenue-per-share",), shortest=4, label="Revenue per share", panel=COMPANY_CURVES_BLOCK, topic="companies",
    ),
    # 56.1 (Terry, 2026-12-26): "an extra tick box in the main ‘Commodities’ block that says ‘Also treat as currency’, which, if
    # ticked (on by default), simply produces the behaviour that we already have built, but if off, they are omitted from
    # collections of ticked on currencies": ``PlotConfig.as_currencies``. None with a base's gold and silver ("I think that's
    # implicit"). Off by default since 11.3 (Terry, 2026-12-28: "eventually, off by default is better"). At least "tre":
    # --tr is the tracker's margin.
    Option(
        "treat-as-currency", Kind.FLAG, ("commodities_as_currencies",), "commodities", "--treat / --no-treat",
        "off by default: each commodity named also\ncounts as a currency among those ticked: a\ncurve on another commodity's, a share\nindex's or a company's chart and among the\n"
        "exchange rates compared (a base or a master\nof it works either way)",
        names=("treat-as-currency",), shortest=3, label="Also treat as currency", topic="gold-and-silver",
    ),
    # Batch 26 (Terry, 2026-11-11, decision 146: "Let's try your proposals. It
    # will be like a prototype."): a chart after the nations' comparing them on
    # one measure (``ratesplot.compare``). A flag, off until named, and its
    # measure by --compare:MEASURE, one at a time, as the balance of payments'
    # pair is; neither is a series of the nations' charts, which it leaves as
    # they are. At least "com" ("--co" spells nothing: --constant needs "con").
    # Its box under Country selection since batch 26.2 (decision 147): the
    # comparison's own block is shown only on its tab, which exists only once
    # the box is ticked (``frontend.block_shown``).
    Option(
        "compare", Kind.FLAG, ("compare",), "compare", "--compare / --no-compare",
        "a chart comparing the nations ticked on\none measure, a curve for each, after\ntheir charts (a prototype)",
        names=("compare",), shortest=3, label="Compare the nations", panel="country", topic="compare",
    ),
    Option(
        "compare-measure", Kind.VALUE, ("compare_measures",), "compare", "--compare:MEASURE / --com:MEASURE",
        "the measure compared, one at a time: a\nyield term (10y, the default; 2y, r10,\n"
        "t10, i10 ...), a spread (10y-2y ...),\npolicy, mortgage, inflation, cpi, debt,\n"
        "market (debt at market value), gap (market\nover face value), gdp, interest, listed\n(the listed companies' value),\npopulation, density, fx, rfx (fx adjusted\nfor inflation), commodities (their prices),\nshares, companies, each with an r before it\nadjusted for inflation, current or trade;\n-r, -p "
        "and --constant act on the amounts,\nin the master currency (else the base\nnation's, else USD); turns --compare on",
        names=("compare",), shortest=3, parse=parse_compare_measure, turns_on="compare", label="Measure compared",
        format=format_terms, editor="choices", choices=_COMPARE_CHOICES, topic="compare", one_at_a_time=True,
    ),
    # Batch 26.3 (Terry, 2026-11-12, decision 147): "a “Base nation” option.
    # If selected, a copy of the national option boxes goes live under it".
    # The comparison drawn against one nation, flat at 0, the others above or
    # below it (``compare``); a flag and its nation, one at a time, as
    # --compare and its measure are, in a block of their own shown on the
    # tab Compare alone (``frontend.block_shown``). At least "bas".
    Option(
        "base", Kind.FLAG, ("base",), "compare", "--base / --no-base",
        "the comparison drawn against one nation:\nits curve flat at 0, each other nation's\nthe difference from it, above or below;\n"
        "the U.S. unless --base:NATION names\nanother (the boxes under this one, one\nat a time, greyed until this is ticked);\n"
        "the exchange rates compared are quoted\nin its currency, and with no master\ncurrency the amounts are in it too",
        names=("base",), shortest=3, label="Base nation", panel="base", topic="compare",
    ),
    Option(
        "base-nation", Kind.VALUE, ("base_nations",), "compare", "--base:NATION",
        "the base nation, by its code as --nations\ntakes it (ca, us, gb, de, fr, pt, it, es,\nnl, jp, au), one at a time; turns --base on;\nwith --compare:fx or :commodities also a\ncommodity, by its name or code (gold, xau),\na unit of it",
        names=("base",), shortest=3, parse=parse_base_nation, turns_on="base", label="Base nation's box",
        format=format_base_nation, editor="choices", choices=_BASE_CHOICES, panel="base", topic="compare",
        one_at_a_time=True, choices_apart=_BASE_COMMODITIES, apart_in="base-commodities",
    ),
    # Batch 54.3 (Terry, 2026-12-15, decision 216): "On the same line as the ‘Base Nation’ tick box in the ‘Compare
    # Nations’ tab, and acting as an alternative to it, have a ‘Base = total of tab nations’ tick box." Each nation's
    # share of the nations' total, in % (``compare._shares``); a flag, off until named, beside "Base nation" and
    # excluding it (``excluded_bases``, ``check_base``). At least "base-t" ("--base" stays the base nation's).
    Option(
        "base-total", Kind.FLAG, ("base_total",), "compare", "--base-total / --no-base-total",
        "each nation's share of the total of the\nnations drawn, in %, in place of a base\nnation: debt, GDP and interest "
        "(at each\ndate's exchange rate, the End's under\n--constant) and the population",
        names=("base-total",), shortest=5, label="Base = total of tab nations", panel="base", topic="compare",
    ),
    # Batch 47.3 (Terry's item 4 of 2026-11-17, decision 154): "TTM % change",
    # each nation's change over the twelve months to each date compared in
    # place of the measure (``compare._ttm_change``), and since batch 54.17
    # each curve of every nation's chart too ("available on the national tabs
    # also, where it would work the same way as it does on the compare tab",
    # Terry, 2026-12-18; ``plotting._as_ttm_changes``); a flag, off until named.
    # In a block of its own, General options (batch 54.12, ``frontend.CONTROL_BLOCKS``), on the Compare tab alone
    # until 54.17; from 52.2 to 9.50 after the measure's lists in the comparison's. At least "ttm".
    Option(
        "ttm", Kind.FLAG, ("ttm",), "general", "--ttm / --no-ttm",
        "every curve drawn as its change over the\ntwelve months to each date, on every chart:\n"
        "% for an amount, an exchange rate, the\nprice index or the population, percentage\n"
        "points for a rate or a share of GDP, the\ncurrency for the balance of payments",
        names=("ttm",), shortest=3, label="TTM % change", topic="general-options",
    ),
    # Batch 54.18 (Terry, 2026-12-18): "‘Use End date exchange rates’, which would be ticked on by default, and produce
    # the existing behaviour, but if un-ticked, daily exchange rates would apply wherever they are need over the whole
    # time window being displayed" (``measures.rates_on``). On by default, so the line writes --no-end-rates. At least
    # "end-r": "--end" stays the End date.
    Option(
        "end-rates", Kind.FLAG, ("end_rates",), "general", "--end-rates / --no-end-rates",
        "amounts in another currency (--master, the\ncomparison's) converted at the End date's\n"
        "exchange rate; --no-end-rates, each at its\nown date's rate, the nearest where there is\n"
        "none; at constant prices its month's average",
        names=("end-rates",), shortest=4, label="Use End date exchange rates", topic="general-options",
    ),
    # Batch 51.2 (Terry, 2026-12-01, decision 199): the Compare tab's own As % of GDP, Per capita and Inflation
    # adjusted, apart from the nations' Measure block, which then acts on the nations' charts alone. Flags with a
    # --no- form, None where not given: the nations' then (``config.compared_units``), so a line from before 9.24
    # compares as it did, and the written line names them only where they differ from the nations' in effect
    # (``_compare_unit_tokens``). In a block of their own on the tab Compare alone (``frontend.block_shown``).
    # Spelled from "compare-" plus a letter: at least 8 letters, so that --com and --compare stay the comparison's.
    Option(
        "compare-relative", Kind.FLAG, ("compare_relative",), "compare", "--compare-r / --no-compare-r",
        "the comparison's amounts as % of TTM\nGDP (--compare-relative), apart from\n-r, which then acts on the nations'\n"
        "charts alone; not with the three\nbelow; where not given, -r's",
        names=("compare-relative",), shortest=8, label="As % of GDP", panel="compare-units", topic="compare",
    ),
    Option(
        "compare-own-revenue", Kind.FLAG, ("compare_own_revenue",), "compare", "--compare-o / --no-compare-o",
        "the debt or interest compared as % of\nits government's revenue\n(--compare-own-revenue), apart from\n--own-revenue; not with the other three;\nwhere not given, --own-revenue's",
        names=("compare-own-revenue",), shortest=8, label="As % of own revenue", panel="compare-units", topic="compare",
    ),
    Option(
        "compare-per-capita", Kind.FLAG, ("compare_per_capita",), "compare", "--compare-p / --no-compare-p",
        "the comparison's amounts per person\n(--compare-per-capita), apart from -p;\nwhere not given, -p's",
        names=("compare-per-capita",), shortest=8, label="Per capita", panel="compare-units", topic="compare",
    ),
    Option(
        "compare-constant", Kind.FLAG, ("compare_constant",), "compare", "--compare-c / --no-compare-c",
        "the comparison's amounts at constant\nprices (--compare-constant), apart from\n--constant; where not given, --constant's",
        names=("compare-constant",), shortest=8, label="Inflation adjusted", panel="compare-units", topic="compare",
    ),
    # Curves. The listing order here is the help order; the selection rule is
    # in ``config_from_choices``.
    Option(
        "gdp", Kind.TOGGLE, ("include_gdp",), "curves", "--GDP / --no-GDP", "TTM nominal GDP",
        names=("gdp",), label="TTM nominal GDP", topic="gdp",
    ),
    Option(
        "debt", Kind.TOGGLE, ("include_debt",), "curves", "--debt / --no-debt", "aggregate public debt",
        names=("debt",), label="Aggregate public debt", topic="debt",
    ),
    Option(
        "interest", Kind.TOGGLE, ("include_interest",), "curves", "--interest / --no-interest", "TTM interest outlays",
        names=("interest",), label="TTM interest outlays", topic="interest",
    ),
    # 25.1 (Terry, 2026-12-26: "Your suggestion of the total value of a nations companies is good. Let's try it."): the value of
    # each nation's listed companies, an amount beside debt and GDP (``ratesplot.listed``). A flag, off until named, and a series
    # under the series rule, as the balance of payments is. At least "lis": "--l" is the line labels'. Not "--companies", kept
    # for the companies the block Equities is to hold (batch 57).
    Option(
        "listed", Kind.FLAG, ("include_listed",), "curves", "--listed / --no-listed",
        "the market value of each nation's listed\ncompanies: those resident in it by its\nnational accounts, by the quarter (the\nEuropean Union's by the year); for\n"
        "Australia, South Korea, India, China,\nSouth Africa, Brazil, Switzerland and New\nZealand those on its exchanges, by the\n"
        "year; none for Iceland",
        names=("listed",), shortest=3, label="Listed companies' value", topic="listed-companies",
    ),
    # Batch 23 (Terry, 2026-10-24 and 25, decisions 61 and 62): the money
    # coming into each nation against the money going out, two curves on the
    # right axis and the gap between them shaded. A flag, off until named, and
    # a series under the series rule (batch 38.2, ``series_named``), as the
    # rates are; its pair by --payments:LIST, one at a time. At least "pay":
    # --bop would make --b: (Bottom) ambiguous, --trade --t: (Top).
    Option(
        "payments", Kind.FLAG, ("payments",), "curves", "--payments / --no-payments",
        "the balance of payments: money in against\nmoney out, each summed over the trailing\n"
        "year, the gap shaded green where more\ncomes in, pink where more goes out; the\nU.S. from 1960",
        names=("payments",), shortest=3, label="Balance of payments", topic="payments",
    ),
    Option(
        "payments-items", Kind.VALUE, ("payments_items",), "curves", "--payments:LIST / --pay:LIST",
        "current (the current account's credits\nand debits, the default) or trade\n"
        "(exports and imports of goods and\nservices), one at a time; turns\n--payments on",
        names=("payments",), shortest=3, parse=parse_payments_items, turns_on="payments",
        label="Balance of payments pair", format=format_terms, editor="choices", choices=_PAYMENTS_CHOICES,
        topic="payments", one_at_a_time=True,
    ),
    # Batch 13.4 (Terry asked 2026-10-13 for the consumer price index itself
    # on the right axis, unadjusted and seasonally adjusted, fitted by --reg):
    # each nation's index, on the right axis when debt, GDP and interest are
    # not drawn, else on an axis of its own outside it. A flag, off until named,
    # and a series under the series rule (batch 38.2, ``series_named``), as
    # --inflation is. At least "cp" ("--c" is Canada). Seasonally adjusted
    # by --cpi:sa, a value that turns --cpi on, as --reg:TOL turns on --reg;
    # in the window and on the page a box "Seas. adj." under the index's,
    # greyed while it is unticked (Terry, 2026-11-03).
    Option(
        "cpi", Kind.FLAG, ("price_index",), "extra", "--cpi / --no-cpi",
        "each country's consumer price index, not\nseasonally adjusted, on a log axis of its\n"
        "own in index points (outside the right\naxis when debt, GDP or interest is\n"
        "drawn): the U.S. from 1913, Canada and\nthe UK from 1914, Germany from 1948,\nFrance from 1955",
        names=("cpi",), shortest=2, label="Price index (CPI)", panel="curves", topic="price-index",
    ),
    Option(
        "cpi-adjustment", Kind.VALUE, ("price_index_adjusted",), "extra", "--cpi:sa",
        "the index seasonally adjusted: the U.S.\nfrom 1947, Canada from 1992, Germany from\n"
        "1991; the ONS publishes none, so the UK's\nchart draws its index unadjusted; turns\n--cpi on",
        names=("cpi",), shortest=2, parse=parse_cpi_adjustment, turns_on="cpi", label="Seas. adj.",
        format=format_cpi_adjustment, editor="choices", choices=((("", ((CPI_ADJUSTED, "Seas. adj."),)),)),
        panel="curves", topic="price-index",
    ),
    # Batch 13.5 (Terry asked 2026-10-14; decision 43): each nation's
    # population in persons, on an axis of its own. Until 14.1 it shared the
    # price index's axis, one of the two at a time; since then each has its
    # own, two kinds of unit on the right at most (``check_right_axis_kinds``;
    # in the window and on the page ``excluded_curves``). A count, so never
    # divided: the same under -r, -p and --constant. Read by -p already, so
    # no new source. At least "pop": "--po" is --policy.
    Option(
        "population", Kind.FLAG, ("population",), "extra", "--population / --no-population",
        "each country's population, in persons, on\na log axis of its own (outside the right\n"
        "axis when debt, GDP, interest or the\nprice index is drawn): the UK from 1707,\n"
        "Canada from 1867, the U.S. from 1947,\nGermany from 1950; with --cpi only when\n"
        "no debt, GDP, interest, --listed or\n--payments is drawn (two kinds of unit on\nthe right)",
        names=("population",), shortest=3, label="Population", panel="curves", topic="population",
    ),
    # Batch 25 (Terry asked 2026-10-06 for "the nation's major stock indexes on a dimensionless log scale on the right", and
    # 2026-12-26 for the indexes "under the main national charts (just like 'Mortgages', etc.)"): the first stage, the OECD's
    # monthly index of each nation, which the block Equities draws on a chart of its own (``equities``, batch 57). A flag, off
    # until named, and a series under the series rule. "--stocks", since "--share" is a company's share price (14.1) and
    # "--equities" that block. At least "sto": "--st" could be --start.
    Option(
        "stocks", Kind.FLAG, ("share_prices",), "extra", "--stocks / --no-stocks",
        "each country's share-price index (the\nOECD's, by the month; the euro area's for\nthe European Union), at 100 on the first\n"
        "date drawn, on a log axis of its own; in\nthe master's currency with --master, over\nconsumer prices with --constant; with\n"
        "--cpi, --population or --fx only when no\ndebt, GDP, interest, --listed or\n--payments is drawn (--equities draws it on\na chart of its own)",
        names=("stocks",), shortest=3, label="Share prices", panel="curves", topic="share-prices",
    ),
    # Batch 14.2 (Terry asked 2026-10-06: "the exchange rates of all the
    # tabbed nations against the current tab's currency, on a dimensionless
    # log scale on the right"): on each chart, units of each other ticked
    # nation's currency (``PlotConfig.fx_currencies``) per unit of its own
    # (decision 230: "CAD per USD" on the U.S. chart), on an axis of their own,
    # one kind of unit however many (``right_axis_kinds``), each as quoted
    # (batch 54.2; each at 100 on its first date drawn where two or more were,
    # from 14.2 to 54.2), against the master on every chart but its own
    # (``PlotConfig.fx_reference``). A flag, off until named, and a
    # series under the series rule (batch 38.2). "--fx", since --cur already
    # means the latest values (the plan's 14.2).
    Option(
        "fx", Kind.FLAG, ("fx",), "extra", "--fx / --no-fx",
        "the exchange rates of the other nations\nticked against each chart's currency,\n"
        "each one's units per unit of it (\"CAD\nper USD\" on the U.S. chart), each as\nquoted, on a log axis of their own; with\n"
        "--master, every chart but the master's\ndraws one, its own units per unit of the\nmaster; FRED's daily rates from 1971,\n"
        "the older ones before them; with --cpi\nor --population only when no debt, GDP,\ninterest, --listed or --payments is drawn",
        names=("fx",), shortest=2, label="Exchange rates", panel="curves", topic="exchange-rates",
    ),
    # 54.54 (Terry, 2026-12-25): the rates adjusted for the prices of both currencies (``real_fx``), a value that turns
    # --fx on, as --cpi:sa turns on --cpi; in the window and on the page a box under the rates', greyed while it is
    # unticked. "real" as in the real yields; not --constant, which stays the amounts' alone.
    Option(
        "fx-adjustment", Kind.VALUE, ("fx_adjusted",), "extra", "--fx:real",
        "the exchange rates adjusted for inflation:\neach times the consumer prices of the\ncurrency it is against, over the other's,\n"
        "at the prices of the End, so a line ends\nat the rate quoted; a commodity by the\nother currency's prices alone; turns --fx\non",
        names=("fx",), shortest=2, parse=parse_fx_adjustment, turns_on="fx", label="Inflation adjusted",
        format=format_fx_adjustment, editor="choices", choices=((("", ((FX_ADJUSTED, "Inflation adjusted"),)),)),
        panel="curves", topic="exchange-rates",
    ),
    # Curve sub-options: debt and interest by level of government ("--d:" is
    # debt; the size needs at least "dim"). They set one field; see
    # ``config_from_choices`` for how they name their curves. Per nation
    # since batch 10.5 (--cdn:debt:fp): the window and the page have one
    # control for both in each nation's panel, its boxes named for its
    # governments (``Nation.level_boxes``; Terry, 2026-10-13); until then one
    # in the column for every chart, under the debt and interest boxes.
    Option(
        "debt-parts", Kind.VALUE, ("components",), "curves", "--debt:LETTERS / --d:LETTERS",
        "debt and interest by level instead of\nin total: f federal, n non-federal,\n"
        "p or s provincial/state, m municipal;\nthe UK's f central, m (or n) local",
        names=("debt",), parse=partial(parse_components, kind="debt"),
        # "By level" until batch 50.1 (Terry, 2026-11-26, decision 189: "should say “Debt and Interest by Level”"),
        # in sentence case as every label is.
        label="Debt and interest by level", format=format_components, editor="levels", topic="levels",
    ),
    Option(
        "interest-parts", Kind.VALUE, ("components",), "curves", "--interest:LETTERS / --i:LETTERS",
        "the same letters; given on both --debt\nand --interest they must agree",
        names=("interest",), parse=partial(parse_components, kind="interest"), in_gui=False,
    ),
    # The aggregate debts (batch 10.4, decision 33): gross, the UK's net too,
    # Japan's and Australia's at market value (batch 54.37), China's by
    # the IMF's estimate (decision 272), Mexico's public sector's (274), South Africa's general government's, and Brazil's
    # by its central bank's measure; gross alone
    # by default. The debt curve's lines, as the yield terms
    # are the yield curve's: the list names the debt curve (batch 38.2,
    # ``series_named``), and --no-debt hides whichever are chosen. Per nation (--uk:aggregate:net); a
    # nation with gross debt alone draws it whatever the list names
    # (``Nation.view``). At least "agg", as the plan has it.
    Option(
        "aggregate", Kind.VALUE, ("debt_aggregates",), "curves", "--aggregate:LIST / --agg:LIST",
        "the aggregate debt drawn: gross (general\ngovernment, the default), net (the UK's\n"
        "public sector net debt, ex banks), market\n(at market value, the gross debt being at\n"
        "face value; 17 nations' have one), imf\n(China's by the IMF's estimate, its gross\ndebt being the official one), public\n(Mexico's public sector's, Pemex and the\nstate banks in it), general (South\nAfrica's general government's, its gross\ndebt being the national government's),\nbcb (Brazil's by its central bank's\nmeasure, its gross debt being the\nBIS's), or several; a nation without the\none named draws its gross debt, South\nKorea's at market value alone",
        names=("aggregate",), shortest=3, parse=parse_debt_aggregates, label="Aggregate debts", format=format_terms,
        editor="choices", choices=_AGGREGATE_CHOICES, topic="debt",
    ),
    Option(
        "yield", Kind.TOGGLE, ("include_yield",), "curves", "--yield / --no-yield", "bond yields",
        names=("yield", "yields"), label="Bond yields", panel="rates", topic="yields",
    ),
    # The yield terms (config.YIELD_TERMS): named, or dropped from the default
    # five. --yields:LIST names the yield curve under the series rule (batch
    # 38.2, ``series_named``); --no-yields:LIST names nothing, so the other
    # curves stay. The window has the one field; --no-yields:LIST is a
    # command-line convenience (Terry, 2026-10-06: drop a few defaults rather
    # than list all the wanted ones).
    Option(
        "yields", Kind.VALUE, ("yield_terms",), "curves", "--yields:LIST / --y:LIST",
        "the yield terms drawn: 1m 3m 6m 1 2 3 5\n7 10 20 30 (years unless m; default\n"
        f"{','.join(DEFAULT_YIELD_TERMS)}); Canada\nhas all but 20 (1m 6m 1 3 7 from 2001),\nthe U.S. all, "
        "the UK 5 10 20, Germany 1 2 3 5 7 10\n20 30; real\n"
        "yields: r5 r7 r10 r20 r30, the U.S. and\nthe UK all, Germany r5 r7 r10, Canada r30,\nMexico r10 r20 r30, Brazil r5 r10 r20 r30,\nIceland r10, its default;\n"
        "less target (the nominal yield less the\ninflation target, where no real yield\ntrades): t5 t7 t10 t20 t30; less later\n"
        "inflation (less what prices then rose by\nover the term, the years to come at the\ntarget): i5 i7 i10 i20 i30",
        names=("yields",), parse=partial(parse_terms, kind="--yields"), label="Yield terms", format=format_terms,
        editor="choices", choices=_YIELD_CHOICES, topic="yields",
    ),
    Option(
        "no-yields", Kind.VALUE, ("yield_terms",), "curves", "--no-yields:LIST / --no-y:LIST",
        "drop these terms from the default (or\nfrom --yields:LIST)",
        names=("yields",), parse=partial(parse_terms, kind="--no-yields"), removes=True, in_gui=False,
    ),
    # The yield axis's other curves (ratesplot.rates). Flags, on by default since batch 54.19 but spreads (off until
    # named before),
    # and series under the series rule (batch 38.2, ``series_named``). At least
    # "po", so "-p" stays per capita.
    Option(
        "policy", Kind.FLAG, ("policy_rates",), "rates", "--policy / --no-policy",
        "each country's policy rate, the central\nbank's official rate: the fed funds\n"
        "target (a range from 2008, the monthly\naverage before 1982-09); the Bank Rate,\n"
        "the overnight target from 1996; the UK's\nBank Rate; Germany's: the Bundesbank's\ndiscount rate, the ECB's main\nrefinancing rate from 1999; France's,\nPortugal's, Italy's, Spain's, the\nNetherlands', Finland's and Ireland's:\nthe ECB's, from 1999;\nJapan's: the call rate, from 1960;\nAustralia's: the cash rate target, from\n1990; Denmark's: the Nationalbank's\ndiscount rate, its certificates of\ndeposit's rate from 1992-04; Norway's:\nNorges Bank's credit facility rate\nfrom 1986, its sight deposit rate from\n1993-06 (the BIS's); South Korea's: the\nBank of Korea's base rate, from 1999-05\n(the BIS's); India's: the Reserve Bank's\nBank Rate from 1946, its repo rate from\n2001-04 (the BIS's, then the Bank's);\nChina's: a one-year bank lending rate,\nfrom 1996, not its central bank's own\nrate (the BIS's); Mexico's: Banco de\nMéxico's target rate, from 2008-01;\nSouth Africa's: its Reserve Bank's Bank\nRate from 1983-12, its repo rate from\n1998-03 (the BIS's); Brazil's: its\ncentral bank's target for the Selic\nrate, from 1999-03; Switzerland's: the\nSwiss National Bank's discount rate from\n1946, the middle of its target range\nfrom 2000 (the BIS's), its policy rate\nfrom 2019-06; Sweden's: the Riksbank's\ndiscount rate from 1907, its marginal\nrate from 1987, its policy rate from\n1994-06; New Zealand's: the overnight\ncash rate from 1985, the Official Cash\nRate from 1999-03 (the BIS's); Iceland's:\nits Central Bank's from 1998-03 (the\nBIS's); Poland's: its central bank's\nLombard rate from 1993, its reference\nrate from 1998-02; Czechia's, Hungary's\nand Romania's: their central banks', from\n1995-12, 1987 and 2003 (all the BIS's);\nthe European Union's: the ECB's,\nthe euro area's alone, from 1999",
        names=("policy-rates",), shortest=2, label="Policy rate", topic="policy-rates",
    ),
    # Batch 9.1 (Terry, decision 27): the official rate by default, the
    # market's overnight rate a second term. Per nation (--us:policy:market).
    Option(
        "policy-terms", Kind.VALUE, ("policy_terms",), "rates", "--policy:LIST / --po:LIST",
        "target (the official rate, the default),\nmarket (the overnight market's rate: the\n"
        "effective fed funds rate, CORRA from\n1997, SONIA from 1997, EONIA from 1999\nthen €STR), or both; turns --policy on",
        names=("policy-rates",), shortest=2, parse=parse_policy_terms, turns_on="policy",
        label="Policy rates", format=format_terms, editor="choices", choices=_POLICY_CHOICES,
        topic="policy-rates",
    ),
    # Batch 13.1 (Terry asked 2026-10-12 for inflation by country): each
    # nation's 12-month rise in consumer prices (ratesplot.prices), a tick box
    # beside Policy rate. At least "inf", so "--in" stays the interest curve.
    Option(
        "inflation", Kind.FLAG, ("inflation",), "rates", "--inflation / --no-inflation",
        "each country's 12-month rise in consumer\nprices (the CPI, not seasonally adjusted),\n"
        "dotted: the U.S. from 1914, Canada from\n1915, the UK from 1915 (the ONS's own\n"
        "rate from 1989), Germany from 1949,\nFrance from 1956",
        names=("inflation",), shortest=3, label="Inflation", topic="inflation",
    ),
    # At least "mo": "--m:" stays ambiguous (--min or --max).
    Option(
        "mortgages", Kind.FLAG, ("mortgages",), "rates", "--mortgages / --no-mortgages",
        "mortgage rates, dashed in the colour of\nthe yield of their term: U.S. survey\n"
        "averages; Canadian posted rates; UK\nquoted rates; German, French,\nPortuguese, Italian, Spanish, Dutch,\nFinnish, Irish, Danish, Norwegian,\nSwedish, Polish, Czech, Hungarian,\nRomanian, Indian and Brazilian averages\nof new loans; the rates Swiss banks publish",
        names=("mortgages",), shortest=2, label="Mortgage rates", topic="mortgages",
    ),
    Option(
        "mortgage-terms", Kind.VALUE, ("mortgage_terms",), "rates", "--mortgages:LIST / --mo:LIST",
        "the terms: 30 15 (U.S.), 5 3 1 5v\n(Canada; 5v variable, broker average),\nprime (Canada, the U.S. and South\nAfrica: the banks' prime rate, South\nAfrica's worked out by the day from\n2001-09, its policy rate + 3.50),\n"
        "2f 3f 5f (UK and Switzerland: fixed 2, 3,\n5 years), 10f (Switzerland), svr tracker\n(UK: svr the standard variable rate,\nquoted from 1995, the millennium\n"
        "dataset's variable mortgage rate from\n1939; tracker Bank Rate plus a margin,\nfrom 1997),\n"
        "1-5 5-10 over10 (Germany, France,\nPortugal, Italy, Spain, the\nNetherlands, Finland, Ireland, Denmark,\nSweden, Poland, Czechia, Hungary and\nRomania: fixed over 1 to 5, over 5 to\n10, over 10 years, Ireland and Sweden\nnone over 10, Poland and Romania none\nover 5), 1-3 3-5 over5 (Norway: fixed 1 to\n3, 3 to 5, over 5 years), var (the\nsame fifteen: the variable rate or fixed up\nto a year, Norway's up to 3 months;\nSwitzerland's variable rate), new (India\nand Brazil: every new housing loan);\n"
        f"default {','.join(DEFAULT_MORTGAGE_TERMS)}, one for each nation: the\nUK's 2f, Germany's and the Netherlands'\n5-10, France's, Italy's and Denmark's\nover10, Ireland's 1-5, Portugal's,\nSpain's, Finland's and Norway's var,\nIndia's and Brazil's new, South Africa's\nprime, Switzerland's 10f, Sweden's var,\nPoland's, Czechia's, Hungary's and\nRomania's 1-5; turns\n--mortgages on",
        names=("mortgages",), shortest=2, parse=parse_mortgage_terms, turns_on="mortgages",
        label="Mortgage terms", format=format_terms, editor="choices", choices=_MORTGAGE_CHOICES,
        topic="mortgages",
    ),
    # Batch 9.4 (Terry, 2026-10-08, decision 20): a Canadian "prime" mortgage
    # is more often prime plus a margin, so a margin for the prime term, shown
    # in the legend; the U.S. prime rate with the same box, and South Africa's (14.3). Per nation
    # (--cdn:prime:-0.25). At least "pr": "--p" is per capita, "--po" the
    # policy rate. Giving it turns --mortgages on (``turns_on``) and adds the
    # prime term, unless a list of terms is given (``config_from_choices``).
    # Not "--mo:prime+0.5": a "+" in the web page's address reads as a space.
    Option(
        "prime-margin", Kind.VALUE, ("prime_margin",), "rates", "--prime:MARGIN / --pr:MARGIN",
        "the prime rate plus MARGIN points\n(negative allowed; default 0), as in\n\"Prime Rate + 0.50\"; turns --mortgages\n"
        "and the prime term on, unless a list\nof terms is given",
        names=("prime",), shortest=2, parse=parse_prime_margin, turns_on="mortgages",
        label="Prime margin (points)", format=partial(format_margin, field="prime_margin"), topic="mortgages",
    ),
    # Batch 9.5 (Terry, 2026-10-13, decision 26): the UK tracker, Bank Rate
    # plus a margin, by default 1.75 points (config.DEFAULT_TRACKER_MARGIN).
    # Per nation (--uk:tracker:2); only the UK has a tracker. At least "tr":
    # "--t:" stays the right axis's Top. The tracker is in the UK's own
    # default list, so with no list given its margin needs to name nothing;
    # with a list given, the list says whether it is drawn.
    Option(
        "tracker-margin", Kind.VALUE, ("tracker_margin",), "rates", "--tracker:MARGIN / --tr:MARGIN",
        "the UK's tracker mortgage: Bank Rate\nplus MARGIN points (negative allowed;\n"
        f"default {DEFAULT_TRACKER_MARGIN:g}), from 1997; turns --mortgages on",
        names=("tracker",), shortest=2, parse=parse_tracker_margin, turns_on="mortgages",
        label="Tracker margin (points)", format=partial(format_margin, field="tracker_margin"), topic="mortgages",
    ),
    # At least "sp": "--s:" stays the start date.
    Option(
        "spreads", Kind.FLAG, ("spreads",), "rates", "--spreads / --no-spreads",
        "yield spreads in percentage points, drawn\nthick, their inverted stretches shaded",
        names=("spreads",), shortest=2, label="Yield spreads", panel="rates", topic="spreads",
    ),
    Option(
        "spread-pairs", Kind.VALUE, ("spread_pairs",), "rates", "--spreads:LIST / --sp:LIST",
        "pairs of yield terms, the first less the\nsecond (default "
        f"{format_spreads((DEFAULT_SPREADS,), PlotConfig())}); turns --spreads on",
        names=("spreads",), shortest=2, parse=parse_spreads, turns_on="spreads",
        label="Spreads", format=format_spreads, editor="choices", choices=_SPREAD_CHOICES, panel="rates",
        topic="spreads",
    ),
    # Measure of the right-axis curves: argparse store_true flags, like the
    # countries.
    Option(
        "relative", Kind.SWITCH, ("relative",), "units", "--R / -r / --relative",
        "debt, interest, the listed companies'\nvalue and the balance of payments as % of\nTTM GDP (log percent axis); GDP itself is\nnot drawn; no effect without one of them",
        names=("relative",), flag="--R", flag_help="debt, interest, the listed companies' value and the balance of payments as a percentage of GDP", label="As % of GDP",
        topic="percent-of-gdp",
    ),
    # Batch 58.1 (Terry, 2026-12-28: "Add own revenue: ... debt and interest as % of each level's own revenue"): a percentage as
    # -r is, each level of government over what its own government took in. A FLAG, not a SWITCH, as "constant" is.
    Option(
        "own-revenue", Kind.FLAG, ("own_revenue",), "units", "--own / --own-revenue / --no-own",
        "debt and interest as % of the revenue of\nthe government that owes it over twelve\nmonths: each level's own, the aggregates'\ngeneral government's (log percent axis);\nGDP, the listed companies' value and the\nbalance of payments are not drawn; not\nwith -r, -p or --constant",
        names=("own-revenue",), shortest=3, label="As % of own revenue", topic="own-revenue",
    ),
    Option(
        "per-capita", Kind.SWITCH, ("per_capita",), "units", "--P / -p / --per-capita",
        "GDP, debt, interest, the listed\ncompanies' value and the balance of\npayments per person (log dollar axis);\nnot with -r",
        names=("per-capita",), flag="--P", flag_help="GDP, debt, interest, the listed companies' value and the balance of payments per person", label="Per capita",
        topic="per-capita",
    ),
    # Batch 13.2 (Terry asked 2026-10-12 for an "inflation adjusted" option
    # for the existing series): the amounts at one month's consumer prices,
    # with -p or without, never with -r (``excluded_measures``). A FLAG, not
    # a SWITCH: argparse would take "--co" for a SWITCH's long flag. At least
    # "con", leaving "--co" free for an option to come.
    Option(
        "constant", Kind.FLAG, ("constant_prices",), "units", "--con / --constant / --no-con",
        "GDP, debt, interest, the listed\ncompanies' value, the balance of payments\nand share prices (--stocks) at constant\nprices: each amount "
        "divided by its nation's\nconsumer price index on its date, at the\nindex of the End's month (or the latest\npublished); share prices in a master\ncurrency by that currency's index; with -p,\nper person; not with -r",
        names=("constant",), shortest=3, label="Inflation adjusted", topic="constant-prices",
    ),
    # 58.2 (Terry, 2027-01-01: "U.S. federal, state and local debt adjusted by each level's own prices"): a value that turns
    # --constant on, as --cpi:sa turns on --cpi; in the window and on the page a box under it, greyed while it is unticked and
    # where no U.S. debt or interest is drawn (``own_prices_idle_reason``).
    Option(
        "constant-own", Kind.VALUE, ("own_prices",), "units", "--constant:own",
        "U.S. debt and interest at the prices of\nwhat each level of government buys, in\nplace of consumer prices: federal by the\nfederal government's, state and local by\n"
        "theirs, the aggregates by all\ngovernment's, from 1929; GDP and the rest\nstay at consumer prices, as do the other\nnations and the comparison; turns\n--constant on",
        names=("constant",), shortest=3, parse=parse_own_prices, turns_on="constant", label="Each level's own prices (U.S.)",
        format=format_own_prices, editor="choices", choices=((("", ((OWN_PRICES, "Each level's own prices (U.S.)"),)),)),
        topic="constant-prices",
    ),
    # The master currency (batch 30, decisions 77 and 78): one value for
    # every chart, shown as a tick box in each nation's panel ("Use CAD as
    # the master currency", ``editor`` "master"), not in the column
    # (``panel`` "nation", which no block of the column has). At least
    # "mas": "--ma" is shared with --max; --currency would have made --cur
    # ambiguous with --current. --fx's reference on every chart but its own (batch 54.2, ``PlotConfig.fx_reference``).
    Option(
        "master", Kind.VALUE, ("master_currency",), "units", "--master:CODE / --mas:CODE",
        "every chart's amounts in this currency\n(CAD, USD, GBP, EUR, JPY, AUD, DKK,\nNOK, KRW, INR, CNY, MXN, ZAR, BRL, CHF,\nSEK, NZD, ISK, PLN, CZK, HUF, RON, or C$\nUS$ £ € ¥ A$ DKr NKr ₩ ₹ CN¥ MX$ R R$\nSKr NZ$ IKr zł Kč Ft lei), or in units of a commodity,\nany of --commodities' by name or code:\ntroy ounces of gold (XAU), barrels of WTI,\ntonnes of wheat (WHT), or in companies\nof one's market value (NVDA, AAPL, any of\n--companies'), converted at the\nrate of its "
        "End date, while a chart in\nit is drawn with another; Top and Bottom keep their\nown; not with -r; --fx's rates quoted in\n"
        "it, even with -r: one line on each chart\nbut its own",
        names=("master",), shortest=3, parse=parse_master_currency, label="Master currency",
        format=format_master_currency, editor="master", panel="nation", topic="master-currency",
    ),
    # Value labels at the line ends, in a group of its own, since it combines
    # with either measure. The tick's wording is Terry's (2026-10-13, batch
    # 15.1); --help keeps its own. A flag with a "no-" form since batch 54.19
    # (a switch, on only, before), for a default that may be on; the line
    # writes it where it wrote the switch (``_WRITTEN_WITH_SWITCHES``).
    Option(
        "label", Kind.FLAG, ("end_labels",), "labels", "--L / -l / --label / --no-label",
        "on by default: each line's last value at\nits end, in the line's colour; the date\naxis is widened to make room",
        names=("label", "labels"), label="Show latest value for each line", topic="end-labels",
    ),
    # Regression segments on the right-axis curves (ratesplot.regression), in
    # the same group, so the window keeps one panel for both. At least "reg",
    # so it is never -r: "-r", "--re" and "--rel" are --relative.
    Option(
        "regression", Kind.FLAG, ("regression",), "labels", "--reg / --regression / --no-reg",
        "each right-axis curve fitted by the fewest\nstraight pieces on its log axis, each\n"
        "labelled with its growth in %/yr:\ncompounded on a piece of a year or more,\n"
        "the log slope on a shorter one, its own\nrise in % on one of a month or less",
        names=("regression",), shortest=3, label="Regression segments", panel="regression", topic="regression",
    ),
    # Its tolerance. Giving it turns --reg on, as --debt:LETTERS names the
    # debt curve (``config_from_choices``); in the window the field is greyed
    # while --reg is off.
    Option(
        "regression-tolerance", Kind.VALUE, ("regression_tolerance",), "labels", "--reg:TOL / --regression:TOL",
        "how far a piece may stray from the\ncurve's points, in % of the axis height\n"
        f"(default auto: {DEFAULT_REGRESSION_TOLERANCE_PCT:g}, or more on a curve\nthat swings, as an exchange rate does; never\n"
        f"less than {MIN_REGRESSION_TOLERANCE_PCT:g} % of the value); turns --reg on",
        names=("regression",), shortest=3, parse=parse_regression_tolerance, turns_on="regression",
        label="tolerance, % of axis", format=format_regression_tolerance, panel="regression", topic="regression",
    ),
    # Values. Table order is parse order, so it decides which error is reported
    # first when several values are bad; each ``check`` runs once both of its
    # fields are known.
    Option(
        "dimensions", Kind.VALUE, ("width_px", "height_px"), "canvas", "--dimensions:WxH / --dim:W / --dim:xH",
        f"({MIN_CANVAS_PX} to {MAX_CANVAS_PX} px each way)", names=("dimensions",), shortest=3, parse=parse_dimensions_spec,
        label="Size", format=format_dimensions, editor="size", topic="layout",
    ),
    Option(
        "start", Kind.VALUE, ("start",), "dates", "--start:DATE / --s:DATE",
        _START_HELP,
        names=("start",), parse=parse_start_spec, label="Start", format=format_date,
        editor="date", topic="dates",
    ),
    Option(
        "end", Kind.VALUE, ("end",), "dates", "--end:DATE / --e:DATE", "last date (default today)",
        names=("end",), parse=partial(parse_date_spec, kind="end"), check=check_date_range,
        label="End", format=format_date, editor="date", topic="dates",
    ),
    # "--m:" could be either, so it is refused as ambiguous. The labels have
    # no "%" since batch 18.1: the window and the page show it right of the
    # box (``frontend.limit_unit``; Terry, 2026-10-14).
    Option(
        "min", Kind.VALUE, ("yield_ymin",), "yield", "--min:VAL / --mn:VAL", "lower bound",
        names=("minimum", "mn"), parse=partial(parse_yield_bound, kind="min"), label="Min", format=format_yield_bound,
        topic="limits",
    ),
    Option(
        "max", Kind.VALUE, ("yield_ymax",), "yield", "--max:VAL / --mx:VAL", "upper bound",
        names=("maximum", "mx"), parse=partial(parse_yield_bound, kind="max"), check=check_yield_bounds,
        label="Max", format=format_yield_bound, topic="limits",
    ),
    # Batch 18.3 (decision 41): an amount may name its currency, converted
    # at the rate of the chart's end date when each chart is drawn.
    Option(
        "top", Kind.VALUE, ("macro_top", "macro_top_currency"), "dollar", "--top:VAL / --t:VAL",
        "upper bound; in another currency with\nits code first (USD20t; CAD, GBP, EUR, or\nUS$ C$ £ €), converted at the rate of\n"
        "the chart's end date",
        names=("top",), parse=partial(parse_macro_bound, kind="top"), label="Top", format=format_macro_bound,
        topic="limits",
    ),
    Option(
        "bottom", Kind.VALUE, ("macro_bottom", "macro_bottom_currency"), "dollar", "--bottom:VAL / --b:VAL", "lower bound, likewise",
        names=("bottom",), parse=partial(parse_macro_bound, kind="bottom"), check=check_macro_bounds,
        label="Bottom", format=format_macro_bound, topic="limits",
    ),
    # The latest values (ratesplot.latest), on by default. At least "cur", so
    # it is never Canada ("-c", "--ca", "--cdn"). The tick's wording is
    # Terry's (2026-10-14, batch 15.1): it was "Latest values, with intraday
    # quotes", which read like the -l tick above it once that said "latest".
    Option(
        "current", Kind.FLAG, ("current",), "latest", "--cur / --current / --no-cur",
        "on by default: U.S. Treasury daily yields\nand debt, and the day's intraday yield\n"
        "quotes (CNBC), past the regular sources",
        names=("current",), shortest=3, label="Intraday quotes on end date", panel="labels",
        topic="latest-values",
    ),
    # The automatic refresh (batch 11.3, ratesplot.refresh; Terry, 2026-10-08
    # and 2026-10-12), off by default. At least "au": no other name begins so.
    # Greyed in the window and on the page where it can bring nothing new
    # (``PlotConfig.refresh_brings_nothing``); its box, with the minutes on its row,
    # in the block with the line labels and the latest data.
    Option(
        "auto-refresh", Kind.FLAG, ("auto_refresh",), "latest", "--au / --auto-refresh / --no-au",
        f"off by default: every {DEFAULT_AUTO_REFRESH_MINUTES} minutes what\n"
        "Refresh does; outside market hours only\nwhen a quote has changed. With --save the\nfiles are written again until Ctrl-C",
        names=("auto-refresh",), shortest=2, label="Automatic refresh", panel="labels", topic="auto-refresh",
    ),
    Option(
        "auto-refresh-minutes", Kind.VALUE, ("auto_refresh_minutes",), "latest", "--au:MIN / --auto-refresh:MIN",
        f"the minutes between refreshes (default {DEFAULT_AUTO_REFRESH_MINUTES},\n"
        f"at least {MIN_AUTO_REFRESH_MINUTES}); turns --au on",
        names=("auto-refresh",), shortest=2, parse=parse_auto_refresh_minutes, turns_on="auto-refresh",
        label="interval, minutes", format=format_auto_refresh_minutes, panel="labels", topic="auto-refresh",
    ),
    # The projection to today (ratesplot.latest.project_to_now), on by
    # default, a switch of its own since batch 11 (Terry, 2026-10-26, decision
    # 68: "there is not currently a tick-box to turn off projections";
    # 2026-10-27, decision 72: no connection with --cur). At least "pro":
    # "pr" is shared with --prime-margin.
    Option(
        "projections", Kind.FLAG, ("projections",), "latest", "--pro / --projections / --no-pro",
        "on by default: each right-axis curve\ncarried from its last value to today at\nits recent pace, drawn faint",
        names=("projections",), shortest=3, label="Projections to today", panel="labels", topic="projections",
    ),
    # Daily values (batch 42.2; Terry, 2026-11-10, decisions 125 and 129: on
    # by default, the name NG_analysis's window gives it): each smooth series
    # filled in between its observations (``config.SeriesKind.filled_in``),
    # drawn straight through them and read day by day; off, each value held
    # to the next, as before. At least "da": "--d:" is --debt's levels.
    Option(
        "daily", Kind.FLAG, ("daily",), "labels", "--da / --daily / --no-da",
        "on by default: debt, GDP, interest, the\nlisted companies' value, the balance of\npayments, inflation, the price index and\nthe population filled in "
        "between their figures, drawn straight\nthrough them and read day by day",
        names=("daily",), shortest=2, label="Daily values", panel="labels", topic="daily",
    ),
    # The hover read-out (batch 11.2, ratesplot.hover), on by default with a
    # box and a switch of its own (Terry, 2026-10-26, decision 68: "a tick-box
    # to turn off the hover read-out ..., as some people won't like it"). At
    # least "ho": "--h" is argparse's --help. Its box is in the block with the
    # line labels; --help lists it with the interface. In the window it also
    # governs the tips over the controls that have an ⓘ (batch 31.7; Terry,
    # 2026-10-28); on the page those show only over the ⓘ itself anyway.
    # The help says "(i)": --help written to a file uses the code page
    # (cp1252 on Windows), which has no ⓘ.
    Option(
        "hover", Kind.FLAG, ("hover",), "interface", "--ho / --hover / --no-ho",
        "on by default: the pointer resting on a\nline shows its name, date, value and\nchange;\n"
        "in the window, unticked also hides the\ntips over controls with an (i) beside\nthem (a click on the (i) shows it)",
        names=("hover",), shortest=2, label="Hover read-out", panel="labels", topic="hover",
    ),
    # The program's own rules (batch 55, decisions 276 to 281; ``settings``):
    # one option for all of them, so that the line, the address, the settings
    # remembered, Back and Copy carry them as they carry the rest. No control
    # in the column: a button, "Settings", opens a window of their own, and on
    # the page a view of their own (``editor`` "settings"). At least "set":
    # "--s:" is the start, "sp" the spreads, "sa" --save.
    Option(
        "settings", Kind.VALUE, ("settings",), "settings", "--settings:NAME=VALUE,... / --set:NAME=VALUE",
        "the rules changed, and to what, as\nsize=1600x1200 or segment-months=120;\n"
        "every other stays at its default (none:\nall do). Settings in the window and on\nthe page lists them, and those that are\nfixed",
        names=("settings",), shortest=3, parse=parse_settings, label=SETTINGS_LABEL, format=lambda values, _config: format_settings(values[0]),
        editor="settings", panel="window", topic="settings",
    ),
    # Interface. Spelled in full (Terry, 2026-09-24): "--g" is the GDP curve,
    # and "--gu" nothing.
    Option(
        "gui", Kind.FLAG, ("gui",), "interface", "--gui / --no-gui",
        "interactive window (default); --no-gui\ndraws plain matplotlib windows instead",
        names=("gui",), shortest=3, in_gui=False,
    ),
    # Export chart from the command line (batch 11.1, decision 46): the
    # charts written to a file, the format by its extension, and no window.
    # At least "sa": "--s:" is the start.
    Option(
        "save", Kind.VALUE, ("save",), "interface", "--save:FILE / --sa:FILE",
        "write the charts to FILE, open no window:\nan image (.png .jpg .pdf .svg) or the data\n"
        "(.csv .tsv) a file per chart, named with\nits nation's code (rates_ca.png ...); .xlsx\n"
        "one workbook, a sheet per chart. A file\nalready there is kept and the new one\n"
        "numbered (rates_ca_1.png ...). --settings\nhas what the files are and say",
        names=("save",), shortest=2, parse=parse_save_file, in_gui=False,
    ),
    # What a saved file holds beyond what it shows (batch 55, 10.15,
    # ``file_reader``), printed, nothing drawn. At least "ab": no other name
    # begins so. The window has a button for it among its Settings; the page
    # has none, and reads nothing for it.
    Option(
        "about-file", Kind.VALUE, ("about_file",), "interface", "--about-file:FILE / --ab:FILE",
        "print what a saved .png .jpg .pdf .svg or\n.xlsx says about itself, and whether a\n"
        "watermark is hidden in it, and exit; one\nin faint pixels is shown in a picture\nwritten beside it (rates_us_mark.png)",
        names=("about-file",), shortest=2, parse=parse_file_name, in_gui=False,
    ),
    # The version (batch 11.7), printed, nothing drawn. In the table, not
    # argparse's own, so it is spelled as the others are. -v (batch 37.1;
    # Terry, 2026-11-03: "Why is -v not a valid shortcut for --ver?"): more
    # letters are asked for only where two names share a first letter, and no
    # other name begins with v. An option added later whose name does takes the
    # longer spelling, and -v stays the version. It is also the end of the
    # subtitle in the data saved, unless --no-ver (batch 37.2; Terry, 2026-11-03:
    # "too obscure to clutter up the GUI with a control for it"): in_gui=False,
    # and ``command_line_tokens`` writes it all the same.
    Option(
        "version", Kind.FLAG, ("version",), "interface", "-v / --ver / --version / --no-ver",
        "print the program's version and the commit\nit is at, and exit (with --save, print it\n"
        "and save). Saved data (.csv .tsv .xlsx) end\ntheir subtitle with it, unless --no-ver",
        names=("version",), shortest=1, in_gui=False,
    ),
    # Both "Remember my" boxes at the start (batch 38.1; Terry, 2026-11-03: "A new
    # switch for --rem[ember] and --no-rem to set the default for the 'Remember
    # settings' tick box in the GUI (in principle, even if the GUI not literally
    # flashed-up)"). At least "rem": "--re" is -r, "--reg" the regression
    # segments. No control of its own, the box being the control, and written in
    # no line the window or the page shows: whether a visitor's settings are kept
    # should not travel in a link (``frontend.boxes_at_start``).
    Option(
        "remember", Kind.FLAG, ("remember",), "interface", "--rem / --remember / --no-rem",
        "both \"Remember my\" boxes (settings, other\nchoices) ticked or unticked at the start;\n"
        "else as you left them, or unticked if a\nseries is named. With --save or --no-gui,\n"
        "--rem also writes the choices to those the\nwindow remembers",
        names=("remember",), shortest=3, in_gui=False,
    ),
    # Baking the historical data into the code is not an option of the program:
    # it is a maintenance step run from tools/bake_archives.py when an
    # extraction changes (Terry, 2026-09-27).
)


# As the window and the page write --no-ver in their command line (``command_line_tokens``).
NO_VERSION_TOKEN = "--no-version"


def options_of(kind: Kind) -> list[Option]:
    """Return the options of one kind, in table order."""
    return [option for option in OPTIONS if option.kind is kind]


def options_in(group: str) -> list[Option]:
    """Return the options of one help group (a key of ``GROUPS``), in table order."""
    return [option for option in OPTIONS if option.group == group]


# Groups whose options are chosen together: naming one country on the command
# line means "only the named countries", and a measure is one choice however
# many switches offer it (see ``config_from_choices``). So the GUI lets the
# command line override its remembered choices a whole group at a time. The
# series, of every kind, have a rule of their own (``series_named``); the four
# curves were a group here until any series could be on by default (batch 54.19).
GROUPS_CHOSEN_TOGETHER = ("country", "units")


@cache  # ``OPTIONS`` never changes, and one change of a control asked this some 1,800 times (12.2)
def by_name(name: str) -> Option:
    """Return the option called ``name``."""
    for option in OPTIONS:
        if option.name == name:
            return option
    raise KeyError(name)


def per_nation(option: Option) -> bool:
    """True for a value option a nation's code may be put in front of (``--us:top:20t``)."""
    return option.kind is Kind.VALUE and bool(option.fields) and set(option.fields) <= set(PER_NATION_FIELDS)


@cache
def nation_values() -> tuple[Option, ...]:
    """The value options a nation's code may be put in front of (``per_nation``), in table order."""
    return tuple(option for option in options_of(Kind.VALUE) if per_nation(option))


def nation_choice(nation: Nation, option: Option) -> str:
    """Return the key a nation's own value of ``option`` is kept under in the payloads ("us:top")."""
    return f"{nation.key}:{option.name}"


def group_title(group: str) -> str:
    """Return a group's short title: its help heading up to the first " (" or ":"."""
    return GROUPS[group].split(" (")[0].split(":")[0]


def _letters(text: str) -> str:
    """Return ``text`` without hyphens or underscores, which may be left out of a name."""
    return text.replace("-", "").replace("_", "")


def spells(option: Option, word: str) -> bool:
    """True when ``word`` (lower case) is a leading part of one of the option's names.

    It must have at least ``option.shortest`` letters. ``per``, ``percap``
    and ``per_capita`` all spell ``per-capita``; ``pizza`` spells nothing.
    """
    letters = _letters(word)
    return len(letters) >= option.shortest and any(_letters(name).startswith(letters) for name in option.names)


# ---------------------------------------------------------------------------
# Choices <-> PlotConfig (shared by the command line and the GUI)
# ---------------------------------------------------------------------------

# The curve sub-options and the curve each belongs to (and is written as).
_PART_OPTIONS = {"debt-parts": "debt", "interest-parts": "interest"}
# "Choices" are what a user expressed, keyed by option name:
#   payloads: VALUE option -> its text (absent = not given, so the default)
#   flags:    FLAG / TOGGLE / SWITCH option -> True or False (absent = not given)
# The fields holding a list of items (terms, pairs, debts), which a nation's
# chart draws as far as it has them (``nation_view``) and which may be none
# (the aggregate debts never: ``parse_debt_aggregates``).
_LIST_FIELDS = ("yield_terms", "mortgage_terms", "spread_pairs", "policy_terms", "debt_aggregates")


def list_switch(option: Option) -> Option:
    """Return the switch that draws a list's curves: the flag the list turns on (--mortgages); for the yield terms the yield curve, for the aggregate debts the debt curve."""
    if option.fields == ("debt_aggregates",):
        return by_name("debt")
    return by_name(option.turns_on or "yield")


# The help groups holding the series, each drawn only when named once any is
# (``series_named``).
_SERIES_GROUPS = ("curves", "rates", "extra")


def series_switches() -> list[Option]:
    """Return every switch that draws a series: the four curves, the rates on the yield axis, the price index and the population."""
    return [option for option in OPTIONS if option.group in _SERIES_GROUPS and option.kind is not Kind.VALUE]


def _series_of_value(option: Option) -> Option | None:
    """Return the series switch a value option names, or None: none for a value outside the series, or one that takes items out (--no-yields:LIST)."""
    if option.group not in _SERIES_GROUPS or option.removes:
        return None
    if option.name in _PART_OPTIONS:
        return by_name(_PART_OPTIONS[option.name])
    return list_switch(option)


def series_named(payloads: Mapping[str, str], flags: Mapping[str, bool]) -> frozenset[str]:
    """Return the names of the series switches these choices name; none named, the series drawn by default are, less any switched off.

    Batch 38.2 (Terry, 2026-11-03): "On the CLI and (URL) switches like --gdp
    (and other such series selection switches), if any are selected, should
    automatically turn off all non-specified series"; asked whether the rates
    too, "Yes, one rule". So a series is named by its switch, or by a value that
    says what it draws: a list (--policy:market, --yields:2,10, --aggregate:net),
    the levels (--debt:fp), a margin (--prime:0.5), --cpi:sa, for every chart or
    for one nation's. Not by a value that takes items out (--no-yields:30), nor
    one that names none (--cdn:yields:none), nor one whose switch is given off
    (--no-yield --yields:2,10, as the window writes a list it keeps). Both uses
    of the choices follow this: ``config_from_choices``, and the window starting
    from Reset's values (``frontend.starting_choices``; batch 38.3).
    """
    named = {option.name for option in series_switches() if flags.get(option.name) is True}
    for option in options_of(Kind.VALUE):
        switch = _series_of_value(option)
        if switch is None or flags.get(switch.name) is False:
            continue
        keys = (option.name, *(nation_choice(nation, option) for nation in NATIONS))
        if any(payloads[key].strip() and not _is_none(payloads[key]) for key in keys if key in payloads):
            named.add(switch.name)
    return frozenset(named)


def curves_under_former_rule(payloads: Mapping[str, str], flags: Mapping[str, bool]) -> list[str]:
    """Return the tokens that keep a line written before batch 38 drawing what it drew: each curve written out, on or off.

    Until then only the four curves' switches and the levels named a series:
    --policy added its rate to the four, and --yields:2,10 chose the yield
    curve's lines. For a line that says nothing of when it was written, which
    only the page's cookie can tell (``web.remembered_line``).
    """
    curves = options_of(Kind.TOGGLE)
    levels = {
        curve for name, curve in _PART_OPTIONS.items()
        if name in payloads or any(nation_choice(nation, by_name(name)) in payloads for nation in NATIONS)
    }
    named = {option.name for option in curves if flags.get(option.name, option.name in levels) is True}
    on = [option for option in curves if (option.name in named if named else flags.get(option.name) is not False)]
    return [f"--{option.name}" if option in on else f"--no-{option.name}" for option in curves]


# What a line said by saying nothing before the factory settings of batch 54.19 (version 9.50): Canada's and the U.S.'
# charts, no line labels, the automatic start, the four curves and no rate, and these lists.
FORMER_NATIONS = ("cdn", "us")
FORMER_SERIES = ("gdp", "debt", "interest", "yield")
FORMER_YIELD_TERMS = ("1m", "3m", "1y", "3y", "10y", "30y", "r30")
FORMER_OWN_YIELD_TERMS = {
    "uk": ("5y", "10y", "20y", "r30"), "de": ("1y", "3y", "10y", "30y"), "fr": ("1y", "3y", "10y", "30y"),
    "pt": ("2y", "3y", "10y"), "it": ("10y",), "es": ("3y", "10y"), "nl": ("10y",), "jp": ("1y", "3y", "10y", "30y"),
    "au": ("2y", "3y", "10y"), "fi": ("10y",), "ie": ("10y",), "dk": ("10y",), "no": ("10y",), "kr": ("10y",),
    "in": ("10y",), "cn": ("10y",), "mx": ("10y",), "za": ("10y",), "br": ("10y",), "ch": ("10y",), "se": ("10y",), "nz": ("10y",),
    "is": ("r10",), "pl": ("10y",), "cz": ("10y",), "hu": ("10y",), "ro": ("10y",), "eu": ("10y",),
}
FORMER_OWN_MORTGAGE_TERMS = {
    "uk": ("2f", "3f", "5f", "svr", "tracker"), "de": ("1-5", "5-10", "over10"), "fr": ("1-5", "5-10", "over10"),
    "pt": ("var",), "it": ("1-5", "5-10", "over10"), "es": ("var",), "nl": ("1-5", "5-10", "over10"), "jp": (), "au": (),
    "fi": ("var",), "ie": ("1-5", "var"), "dk": ("1-5", "over10"), "no": ("var",), "kr": (), "in": ("new",), "cn": (), "mx": ("15",), "za": ("prime",),
    "br": ("new",), "ch": ("10f",), "se": ("var",), "nz": (), "is": (), "pl": ("1-5",), "cz": ("1-5",), "hu": ("1-5",), "ro": ("1-5",), "eu": (),
}


def under_former_defaults(payloads: Mapping[str, str], flags: Mapping[str, bool]) -> list[str]:
    """Return the tokens that keep a line written before the factory settings (batch 54.19) drawing what it drew.

    Each default the line leaned on is written out, and nothing it gave is
    touched: the nations, the line labels off, the automatic start, the
    series it drew where it named none (the four curves, less any switched
    off; a line naming any draws those under either rule), and where the yields or the
    mortgage rates are drawn and the line gives no list for every chart, the
    former list, with each nation's own former list where it took one. Only
    the nations drawn get a list of their own, as the line itself writes none
    for another. For the page's cookie (``web.remembered_line``) and the
    harnesses' cases, made explicit by it before the defaults changed.
    """
    tokens: list[str] = []
    countries = [option.name for option in options_in("country")]
    if not any(flags.get(name) for name in countries):
        tokens.append("--nations:" + ",".join(nation_by_key(key).codes[0] for key in FORMER_NATIONS))
        shown = set(FORMER_NATIONS)
    else:
        shown = {nation.key for nation in NATIONS if flags.get(switch_of(nation))}
    if "label" not in flags:
        tokens.append("--no-label")
    if "start" not in payloads:
        tokens.append(f"--start:{AUTO_START}")
    named = series_named(payloads, flags)
    turned_on = {
        option.turns_on: True
        for option in options_of(Kind.VALUE)
        if option.turns_on
        and (option.name in payloads or any(nation_choice(nation, option) in payloads for nation in NATIONS))
    }
    given = {**turned_on, **dict.fromkeys(named, True), **flags}
    drawn = [
        option.name for option in series_switches()
        if given.get(option.name, not named and option.name in FORMER_SERIES) is True
    ]
    # A line naming a series draws those named under either rule; one naming none drew the four curves, so they are
    # named now (or, all switched off, today's defaults are).
    if not named:
        tokens += [f"--{name}" for name in drawn] or [
            f"--no-{option.name}" for option in series_switches() if field_default(option.fields[0]) and flags.get(option.name) is not False
        ]
    # The lists. A removal (--no-yields:30, as the window writes a list it keeps with the curve off) is taken from the
    # former list, so that is written whenever the line gives none, the curve drawn or not.
    for switch, field, every, remover, former, own_former in (
        ("yield", "yield_terms", "yields", "no-yields", FORMER_YIELD_TERMS, FORMER_OWN_YIELD_TERMS),
        ("mortgages", "mortgage_terms", "mortgage-terms", None, DEFAULT_MORTGAGE_TERMS, FORMER_OWN_MORTGAGE_TERMS),
    ):
        removal = remover is not None and remover in payloads
        if every in payloads or not (switch in drawn or removal):
            continue
        option = by_name(every)
        spelling = option.usage.split(":")[0]
        written = former != getattr(PlotConfig(), field)
        if written:
            # A list names its series: kept from naming one that was not drawn (a removal's, the curve off).
            if switch not in drawn and flags.get(switch) is not False and f"--no-{switch}" not in tokens:
                tokens.append(f"--no-{switch}")
            tokens.append(f"{spelling}:{option.format((former,), PlotConfig())}")
        if removal:
            continue  # the list for every chart is not the default then, so no nation took its own
        for nation in NATIONS:
            if nation.key not in shown or nation_choice(nation, option) in payloads or nation.key not in own_former:
                continue
            # What the line now gives it: the former list as its chart views it, where written (a list for every chart
            # off the default, so no nation's own default is taken), else its own default of today.
            now = former if written else dict(nation.own_defaults).get(field, former)
            if nation.view(field, own_former[nation.key]) != nation.view(field, now):
                text = option.format((own_former[nation.key],), PlotConfig()) if own_former[nation.key] else NONE_ITEM
                tokens.append(f"--{nation.prefix}:{spelling.lstrip('-')}:{text}")
    return tokens


def _removed(option: Option, spec: str, current: tuple) -> tuple:
    """Return ``current`` without the items ``spec`` names (``option.removes``); raise if it names none, one is not there or none is left."""
    dropped = option.parse(spec)
    spelling = option.usage.split(":")[0]
    if not dropped:
        raise ValueError(f"{spelling}:{spec.strip()} drops nothing; name the terms to drop, such as 30")
    absent = [item for item in dropped if item not in current]
    if absent:
        raise ValueError(f"{spelling}:{spec.strip()}: {','.join(absent)} is not drawn anyway (drawn: {','.join(current)})")
    left = tuple(item for item in current if item not in dropped)
    if not left:
        raise ValueError(f"{spelling}:{spec.strip()} drops every term; to hide the yield curves use --no-yield")
    return left


def _check_nation_terms(nation: Nation, field: str, values: Mapping[str, object]) -> None:
    """Reject a nation's own terms in ``field`` that its chart cannot draw (a yield or mortgage term it lacks, net debt, a level)."""
    if field == "components":
        lacking = [letter for letter in values[field] if letter not in nation.level_letters]
        if lacking and not nation.level_boxes:
            raise ValueError(f"{nation.name}'s chart has no levels of government: its debt and interest are the national government's")
        if lacking:
            # As the boxes name them: "Länder" keeps its capital.
            levels = ", ".join(f"{letter} {caption}" for letter, caption in nation.level_boxes)
            raise ValueError(f"{nation.name} has no level {lacking[0]} (its levels: {levels})")
        return
    if field == "debt_aggregates":
        foreign = [item for item in values[field] if item not in nation.debt_aggregates]
        if foreign == ["market"] and nation.key in MARKET_VALUE_ALONE:
            raise ValueError(f"{nation.name} has one aggregate debt, already at market value: there is nothing to choose")
        if foreign:
            raise ValueError(f"{nation.name} has no {DEBT_AGGREGATE_WORDS[foreign[0]]} debt (its aggregate debt: {','.join(nation.debt_aggregates)})")
        return
    if field == "mortgage_terms":
        foreign = [term for term in values[field] if term not in nation.mortgage_terms]
        if foreign:
            raise ValueError(
                f"{foreign[0]} is not a mortgage term of {nation.name} (its terms: {','.join(nation.mortgage_terms)})"
            )
        return
    terms = values[field] if field == "yield_terms" else [term for pair in values[field] for term in pair]
    lacking = [term for term in terms if term not in nation.yield_terms]
    if lacking:
        # A spread's terms are market yields (batch 51.4 (b)): its message lists no made-up real rate.
        listed = nation.yield_terms if field == "yield_terms" else [term for term in nation.yield_terms if term not in MADE_UP_TERMS]
        raise ValueError(f"{nation.name} has no {lacking[0]} yield (its terms: {','.join(listed)})")


@cache
def margin_options() -> Mapping[str, Option]:
    """Return the options of the mortgage terms drawn plus a margin (``config.MORTGAGE_MARGINS``): term -> option ("prime" -> --prime:MARGIN)."""
    return {term: next(option for option in OPTIONS if option.fields == (field,)) for term, field in MORTGAGE_MARGINS.items()}


# What a nation without a margin's term lacks, for the message refusing its
# margin ("--uk:prime:0.5").
_MARGIN_TERM_LACKED = {
    "prime": "no prime rate (the prime term is Canada's, the U.S.' and South Africa's)",
    "tracker": "no tracker mortgage (the tracker term is the UK's)",
}


def _with_term(terms: tuple[str, ...], added: str) -> tuple[str, ...]:
    """Return mortgage terms with ``added`` among them, in MORTGAGE_TERMS order."""
    return tuple(term for term in MORTGAGE_TERMS if term in terms or term == added)


# The switches of the curves of ``ratesplot.rates``, drawn on the yield axis
# with the yields (``PlotConfig.has_left_axis_series``).
LEFT_AXIS_RATES = ("policy", "inflation", "mortgages", "spreads")


def yield_axis_idle(flags: Mapping[str, bool]) -> bool:
    """True when nothing is drawn on the yield axis, so Min and Max change no chart: greyed (batch 28.1) and left out of the written line (batch 50.5)."""
    return not flags.get("yield", True) and not any(flags.get(name, False) for name in LEFT_AXIS_RATES)


def idle_margins(payloads: Mapping[str, str], flags: Mapping[str, bool]) -> frozenset[str]:
    """Return the keys of the nations' margins that change nothing ("cdn:prime-margin"): their charts draw no such term.

    A margin (``margin_options``: the prime rate's) is idle while the
    mortgages are off, or while its term is not among the nation's mortgage
    terms (its own list, else the list for every chart, else the default),
    as for a nation that has no such term (the UK and Germany have no prime
    rate). The window and the page grey such a field, keeping its text,
    and the written command line leaves it out: written, ``--cdn:prime:0.5``
    would add the prime term to Canada's chart (``config_from_choices``).
    """
    return frozenset(idle_margin_reasons(payloads, flags))


def idle_margin_reasons(payloads: Mapping[str, str], flags: Mapping[str, bool]) -> dict[str, str]:
    """Return ``idle_margins``' keys, each with why it is idle, a clause to follow "Greyed because" (batch 29.1)."""
    terms = by_name("mortgage-terms")
    reasons: dict[str, str] = {}
    for nation in NATIONS:
        text = payloads.get(nation_choice(nation, terms), "").strip() or payloads.get(terms.name, "").strip()
        try:
            chosen = terms.parse(text) if text else DEFAULT_MORTGAGE_TERMS
        except ValueError:
            chosen = ()
        for term, margin in margin_options().items():
            if not flags.get(terms.turns_on, False):
                reasons[nation_choice(nation, margin)] = unticked(terms.turns_on)
            elif term not in nation.view("mortgage_terms", chosen):
                reasons[nation_choice(nation, margin)] = f"its term, “{term}”, is not among the {nation.adjective} chart's mortgage terms"
    return reasons


def idle_aggregates(payloads: Mapping[str, str], flags: Mapping[str, bool]) -> frozenset[str]:
    """Return the keys of the nations' aggregate debts that change nothing ("uk:aggregate"): no aggregate debt is drawn.

    While debt is off, or while the nation's levels of government are
    chosen (its own, else those for every chart), which replace the
    aggregate lines (``CountryMetadata.macro_specs``); and for a nation with
    gross debt alone, which draws it whatever the list names
    (``Nation.view``). The window and the page grey the boxes, keeping
    their ticks, and the written command line leaves the list out
    (batch 10.4), as for a margin (``idle_margins``).
    """
    return frozenset(idle_aggregate_reasons(payloads, flags))


def idle_aggregate_reasons(payloads: Mapping[str, str], flags: Mapping[str, bool]) -> dict[str, str]:
    """Return ``idle_aggregates``' keys, each with why it is idle, a clause to follow "Greyed because" (batch 29.1)."""
    option = by_name("aggregate")

    def has_levels(nation: Nation) -> bool:
        """Its chart draws levels: some of those chosen are its own (``Nation.view``); a text that does not parse counts."""
        for name in _PART_OPTIONS:
            text = payloads.get(nation_choice(nation, by_name(name)), payloads.get(name, "")).strip()
            if text:
                try:
                    return bool(nation.view("components", by_name(name).parse(text)))
                except ValueError:
                    return True
        return False

    reasons: dict[str, str] = {}
    for nation in NATIONS:
        if not flags.get("debt", True):
            reasons[nation_choice(nation, option)] = unticked("debt")
        elif has_levels(nation):
            reasons[nation_choice(nation, option)] = "levels of government are ticked, and their lines replace the aggregate debts"
        elif len(nation.debt_aggregates) < 2:
            reasons[nation_choice(nation, option)] = f"the {nation.adjective} chart has one aggregate debt only"
    return reasons


def _nation_settings(payloads: Mapping[str, str], values: Mapping[str, object]) -> tuple:
    """Return ``PlotConfig.nation_settings`` for the choices given with a nation's code; raise ValueError.

    Each nation starts from ``values`` (the choices for every chart) and takes
    its own values in table order, so ``--us:no-yields:30`` takes the 30-year
    out of what ``--yields:LIST`` chose. The checks run on each nation's own
    result: its terms (``_check_nation_terms``), min < max, bottom < top,
    and the right-axis units. Only fields whose chart ends up different are
    kept (``nation_view``).
    """
    settings = []
    for nation in NATIONS:
        own = dict(values)
        given: dict[str, str] = {}
        try:
            if nation.priced:
                overrides = _commodity_settings(nation, payloads)
                if overrides:
                    settings.append((nation.key, overrides))
                continue
            for option in nation_values():
                key = nation_choice(nation, option)
                if key in payloads and option.removes:
                    # Taken out of what the nation draws: its own default
                    # while the list is at the default for every chart.
                    field = option.fields[0]
                    current = dict(nation.own_defaults).get(field, own[field]) if own[field] == getattr(PlotConfig(), field) else own[field]
                    own[field] = _removed(option, payloads[key], current)
                elif key in payloads:
                    parsed = option.parse(payloads[key])
                    own.update(zip(option.fields, parsed if len(option.fields) > 1 else (parsed,)))
                else:
                    continue
                given[option.name] = payloads[key]
                if option.fields[0] in ("yield_terms", "spread_pairs", "mortgage_terms", "debt_aggregates", "components"):
                    _check_nation_terms(nation, option.fields[0], own)
            # A nation's own debt and interest levels are one field, as for
            # every chart: given on both, they must agree (batch 10.5).
            own_parts = {name: by_name(name).parse(given[name]) for name in _PART_OPTIONS if name in given}
            if len(set(own_parts.values())) > 1:
                raise ValueError(
                    f"--debt:{own_parts['debt-parts']} and --interest:{own_parts['interest-parts']} choose different levels; "
                    "give the letters once, or the same on both"
                )
            # A margin names its term too, unless a list of terms is given:
            # one for every chart on each nation that has the term, one of
            # the nation's own on it (a nation without the term refuses
            # that), added to the nation's list where that does not draw it.
            # Not to the list for every chart: that would no longer be the
            # default, and a nation with its own default would lose it
            # (`--na:gb --prime:0.5` drew no UK mortgage until 2026-10-21).
            lists = by_name("mortgage-terms")
            for term, margin in margin_options().items():
                own_margin = nation_choice(nation, margin) in payloads
                if own_margin and term not in nation.mortgage_terms:
                    raise ValueError(f"{nation.name} has {_MARGIN_TERM_LACKED[term]}")
                if (
                    (own_margin or margin.name in payloads)
                    and term in nation.mortgage_terms
                    and lists.name not in payloads
                    and nation_choice(nation, lists) not in payloads
                    and term not in nation.view("mortgage_terms", own["mortgage_terms"])
                ):
                    own["mortgage_terms"] = _with_term(own["mortgage_terms"], term)
            if given:
                check_yield_bounds(own)
                check_macro_bounds(own)
                check_macro_bound_units(given, own)
        except ValueError as exc:
            raise ValueError(f"{exc} (--{nation.prefix}: {nation.name} only)") from None
        # Kept only where the nation's chart differs: Canada's own mortgage
        # terms "5" draw what the default "30,5" draws on its chart; a limit's
        # currency, the U.S.' "USD" what none draws on its (``Nation.view``).
        overrides = tuple(
            (field, own[field]) for field in PER_NATION_FIELDS if nation.view(field, own[field]) != nation.view(field, values[field])
        )
        if overrides:
            settings.append((nation.key, overrides))
    return tuple(settings)


def _commodity_settings(nation: Nation, payloads: Mapping[str, str]) -> tuple[tuple[str, float], ...]:
    """A commodity's, a share index's or a company's own Top and Bottom (54.14, ``parse_price_bound``), the two values its chart has; raise ValueError for one that draws a curve it has not, or limits an axis it has not."""
    limits: dict[str, float] = {}
    for option in nation_values():
        text = payloads.get(nation_choice(nation, option), "").strip()
        if option.name in ("top", "bottom") and text:
            limits[option.fields[0]] = parse_price_bound(text, kind=option.name, above_zero=not nation.company)
        elif option.name in ("min", "max") and text:
            raise ValueError(f"the chart draws its {nation.drawn_alone}: --{nation.prefix}:top and --{nation.prefix}:bottom set it")
    if len(limits) == 2 and limits["macro_bottom"] >= limits["macro_top"]:
        raise ValueError("bottom must be less than top")
    return tuple(sorted(limits.items()))


def defaults_under(settings: str) -> PlotConfig:
    """Every default with the settings that ``settings`` (the option's text) changes: they move the chart's size and its Start where none is given (batch 55)."""
    changed = settings_in(settings)
    config = PlotConfig(settings=changed)
    width, height = config.setting("size")
    return dataclasses.replace(config, width_px=width, height_px=height, start=default_start(settings=changed))


def size_text(settings: str) -> str:
    """The size a chart has while none is given, under the settings of that text: "2048x1536"."""
    width, height = PlotConfig(settings=settings_in(settings)).setting("size")
    return f"{width}x{height}"


def with_settings(payloads: Mapping[str, str], settings: str) -> dict[str, str]:
    """``payloads`` with the settings of that text in place of theirs: a size that stood at the default goes with it (its boxes always show one)."""
    moved = {**payloads, "settings": settings}
    if payloads.get("dimensions", "").strip() == size_text(payloads.get("settings", "")):
        moved["dimensions"] = size_text(settings)
    return moved


def config_from_choices(payloads: Mapping[str, str], flags: Mapping[str, bool]) -> PlotConfig:
    """Build the PlotConfig the choices describe; raise ValueError naming the first problem.

    Starts from PlotConfig's defaults (the default end date is today). VALUE
    options are parsed in table order and each option's ``check`` runs straight
    after it, against everything gathered so far. Two rules span several options:

    * Series: if any series is named (``series_named``: a curve, a rate, the
      price index or the population, by its switch or a value that names it),
      only the series named are drawn; otherwise those drawn by default are, minus
      any switched off. (With every switch given explicitly, as the GUI does, this
      is simply "draw the ones switched on".)
    * Countries: no country chosen means those drawn by default.
    * Curve sub-options: --debt:LETTERS and --interest:LETTERS set the same
      levels, so given on both they must agree. Each also names its curve,
      as --debt and --interest do, unless that curve's flag was given
      explicitly (the window gives every flag, so there it names nothing);
      a nation's own (--cdn:debt:fp, batch 10.5) too, on every chart.
    * A value option that removes (``--no-yields:LIST``) takes its items out
      of its field as the options before it left it; an item not there, or
      none left, is an error.
    * A list for every chart names at least one item: "none" is a nation's
      own (``--cdn:yields:none``), and every chart's curves of a list have
      their own switch (--no-yield, --no-mortgages, --no-spreads).
    * A value that belongs to a flag (``turns_on``: --reg:TOL) turns it on,
      unless the flag was given explicitly (--reg:2 --no-reg is off); given
      for one nation (--us:sp:10-2) too, for both charts.
    * A margin (``margin_options``: --prime:MARGIN, batch 9.4) also names
      its term, on each chart that has the term (given for every chart) or
      on its nation's (given for one), in that nation's own list, unless a
      list of mortgage terms is given there: then the list says what is
      drawn (--mo:5 --prime:0.5 draws no prime rate, its margin idle). The
      window and the page always give the lists, so there it never adds one
      (``_nation_settings``).
    * A value given for one nation (key "us:top") applies to its chart only
      (``_nation_settings``).
    * Measure: -r and -p exclude each other (``check_single_measure``); -r
      without debt or interest has no effect (``idle_options``).
    * Right-axis limits are percentages under -r and dollars otherwise
      (``check_macro_bound_units``, once the flags are known).
    """
    values = dataclasses.asdict(PlotConfig())
    if payloads.get("settings", "").strip():  # the size it gives, where none is given (batch 55); the Start is found below
        given = PlotConfig(settings=parse_settings(payloads["settings"]))
        values["width_px"], values["height_px"] = given.setting("size")
    values["end_blank"] = "end" not in payloads  # today, or later (plotting.resolve_end, batch 32.4)
    # The factory Start (batch 54.19) is found from the End once it is known, below: an End given alone moves it
    # (``config.default_start``). Unset until then, so the End's check has no start to set it against.
    start_given = "start" in payloads
    if not start_given:
        values["start"] = None
    for option in options_of(Kind.VALUE):
        if option.name in payloads and option.removes:
            values[option.fields[0]] = _removed(option, payloads[option.name], values[option.fields[0]])
        elif option.name in payloads:
            parsed = option.parse(payloads[option.name])
            if option.fields[0] in _LIST_FIELDS and not parsed:
                raise ValueError(
                    f"{option.usage.split(':')[0]}:{payloads[option.name].strip()} draws none on every chart; "
                    f"use --no-{list_switch(option).name} (a nation's own list may be none: --cdn:{option.names[0]}:none)"
                )
            values.update(zip(option.fields, parsed if len(option.fields) > 1 else (parsed,)))
        if option.check is not None:
            option.check(values)
    if not start_given:
        values["start"] = default_start(values["end"], values["settings"])

    given_parts = {curve: by_name(name).parse(payloads[name]) for name, curve in _PART_OPTIONS.items() if name in payloads}
    if len(set(given_parts.values())) > 1:
        raise ValueError(
            f"--debt:{given_parts['debt']} and --interest:{given_parts['interest']} choose different levels; "
            "give the letters once, or the same on both"
        )
    turned_on = {
        option.turns_on: True
        for option in options_of(Kind.VALUE)
        if option.turns_on
        and (option.name in payloads or any(nation_choice(nation, option) in payloads for nation in NATIONS))
    }
    # What is named before ``turned_on`` is laid in: "none" for one nation
    # turns its flag on for the others but names nothing (--us:policy:none).
    named = series_named(payloads, flags)
    flags = {**turned_on, **dict.fromkeys(named, True), **flags}
    values["mortgages_named"] = "mortgages" in named  # a nation with none warned of only then (batch 54.35)

    # The series (batch 38.2; batch 54.19 for a series on by default whatever its kind): with any named, only those
    # named are drawn, and with none, each as its default, less any switched off.
    series = {option.name for option in series_switches()}
    for option in options_of(Kind.FLAG):
        if option.name in flags:
            values[option.fields[0]] = flags[option.name]
        elif named and option.name in series:
            values[option.fields[0]] = False

    for option in options_of(Kind.TOGGLE):
        chosen = flags.get(option.name)
        values[option.fields[0]] = chosen is True if named else values[option.fields[0]] if chosen is None else chosen

    for option in options_of(Kind.SWITCH):
        values[option.fields[0]] = flags.get(option.name, False)
    # No nation chosen, and no commodity: those drawn by default (Canada, the U.S. and the UK).
    if not any(values[nation.show_field] for nation in NATIONS):
        values.update({nation.show_field: nation.shown_by_default for nation in TRUE_NATIONS})

    check_single_measure(values)
    check_compare_units(values)
    check_base(values)
    check_right_axis_kinds(values)
    # -r divides debt and interest by GDP. With neither drawn it has nothing
    # to act on, and GDP, if chosen, is drawn in dollars, as without -r
    # (before 2026-10-13 -r hid it, leaving the right axis empty). The window
    # and the page grey -r out then (``idle_options``), and a greyed control
    # changes nothing.
    idle = idle_options(
        values["include_debt"], values["include_gdp"], values["include_interest"],
        extra_curve=values["price_index"] or values["population"], shares=values["share_prices"], listed=values["include_listed"], payments=values["payments"],
        inflation=values["inflation"], fx=values["fx"] or any(values[nation.show_field] for nation in PRICED),
    )
    if values["relative"] and "relative" in idle:
        values["relative"] = False
    if values["own_revenue"] and "own-revenue" in idle:  # neither debt nor interest (batch 58.1)
        values["own_revenue"] = False
    # Constant prices with no right-axis curve change nothing and are greyed
    # (``idle_options``); off, no drawing reads a price index it does not use.
    if values["constant_prices"] and "constant" in idle:
        values["constant_prices"] = False
    # --constant:own where no U.S. debt or interest is drawn at constant prices changes nothing (58.2).
    if values["own_prices"] and not (values["constant_prices"] and values["show_us"] and (values["include_debt"] or values["include_interest"])):
        values["own_prices"] = False
    # --cpi:sa without --cpi, or with no nation drawn whose index is adjusted
    # (the UK alone), changes nothing and is greyed (frontend.idle_control_reasons).
    if values["price_index_adjusted"] and not (
        values["price_index"]
        and any(values[nation.show_field] for nation in NATIONS if nation.key in SEASONALLY_ADJUSTED_NATIONS)
    ):
        values["price_index_adjusted"] = False
    # --fx:real with the exchange rates off changes nothing (54.54).
    if not values["fx"]:
        values["fx_adjusted"] = False
    # A pair of the balance of payments with it off draws nothing (batch 23):
    # the default, as the written line leaves the pair out then.
    if not values["payments"]:
        values["payments_items"] = DEFAULT_PAYMENTS_ITEMS
    # The comparison chart's measure with it off draws nothing (batch 26), as the pair's does.
    if not values["compare"]:
        values["compare_measures"] = DEFAULT_COMPARE_MEASURES
    # Likewise the base nation with the base off (batch 26.3).
    if not values["base"]:
        values["base_nations"] = DEFAULT_BASE_NATIONS
    # And the comparison's own measure of amounts with it off (batch 51.2): none of its own, so its next opening
    # takes the nations' (decision 199), as the written line leaves them out then.
    if not values["compare"]:
        values.update(dict.fromkeys(COMPARE_UNIT_FIELDS))
    # Where they change nothing, greyed (``compare_unit_idle_reasons``): none of its own, as the written line leaves
    # them out then. A rate, the price index or the population compared, all three; GDP, its % of GDP.
    elif compare_kind(values["compare_measures"][0]) not in ("amount", "balance"):
        values.update(dict.fromkeys(COMPARE_UNIT_FIELDS))
    else:
        # The fewest of its own that give what was chosen, so that the window's choices, which give all three, and the
        # line it writes, which gives the fewest (``_compare_unit_tokens``), make one config.
        nations = tuple(values[field] for field in NATION_UNIT_FIELDS)
        wanted = compared_units(tuple(values[field] for field in COMPARE_UNIT_FIELDS), nations)
        counted = _units_counted(values["compare_measures"][0])
        values.update(zip(COMPARE_UNIT_FIELDS, _fewest_own(wanted, nations, counted)))
    check_macro_bound_units(payloads, values)
    values["nation_settings"] = _nation_settings(payloads, values)
    return PlotConfig(**values)


def _units_counted(measure: str) -> tuple[int, ...]:
    """The places in ``COMPARE_UNITS`` of the units that act on ``measure`` compared: GDP is no share of itself, and neither it nor a balance of payments is a government's (batch 58.1)."""
    return tuple(place for place, name in enumerate(NATION_UNITS)
                 if (name != "relative" or measure != "gdp") and (name != "own-revenue" or measure in REVENUE_MEASURES))


def _comparison(payloads: Mapping[str, str], flags: Mapping[str, bool]) -> PlotConfig | None:
    """The configuration of the comparison these choices draw, its measure and base nation read alone; None with none drawn, or where one of the two is a typing slip."""
    if not flags.get("compare", False):
        return None
    read = {key: text.strip() for key, text in payloads.items() if key in ("compare-measure", "base-nation") and text.strip()}
    try:
        return config_from_choices(read, flags)
    except ValueError:
        return None


def segments_idle_reason(payloads: Mapping[str, str], flags: Mapping[str, bool]) -> str | None:
    """Why the segments fit nothing while the comparison is drawn and no nation's chart has a curve for them (54.50), a clause to follow "Greyed because"; None without a comparison, or where they fit its curves.

    ``idle_option_reasons``' own says that no debt is ticked, which reads
    wrongly beside a comparison of the debts against a base nation.
    """
    config = _comparison(payloads, flags)
    refused = None if config is None else config.compared_segments_refusal
    return None if refused is None else f"no segments are fitted to {refused}, and no nation's chart draws debt, GDP, interest, the listed companies' value or the balance of payments"


def comparison_takes(payloads: Mapping[str, str], flags: Mapping[str, bool]) -> frozenset[str]:
    """The options of ``idle_option_reasons`` that the comparison chart these choices draw takes, by name, whatever the nations' charts draw (54.50).

    The segments and their tolerance (``PlotConfig.compared_segments_fitted``),
    the daily values and the projections (``PlotConfig.compared_smooth``). Until
    10.15 they were judged by the nations' curves alone, which since 9.50 are
    none on the right axis at first: with the exchange rates or the debts
    compared, a typed tolerance was left out of the written line, the
    address and a saved file, and not taken by the window and the page.
    None where the measure or the base nation is a typing slip.
    """
    config = _comparison(payloads, flags)
    if config is None:
        return frozenset()
    segments = ("regression", "regression-tolerance") if config.compared_segments_fitted else ()
    smooth = ("daily", "projections") if config.compared_smooth else ()
    return frozenset((*segments, *smooth))


def idle_options(
    debt: bool, gdp: bool, interest: bool, *, extra_curve: bool = False, shares: bool = False, listed: bool = False, payments: bool = False, inflation: bool = False,
    fx: bool = False, compared: frozenset[str] = frozenset(),
) -> frozenset[str]:
    """Return the options that change nothing on any chart while these right-axis curves are chosen.

    Terry, 2026-10-08: grey out "Regression segments", "By level", "% of GDP"
    and "Per capita" when none of the series they apply to is chosen. The
    window and the web page grey these out, keeping their ticks and texts
    (choosing a curve again brings the chart back as it was); a value among
    them is ignored, as the regression tolerance is while --reg is off.

    * -r and the levels of government apply to debt and interest (GDP is
      only -r's divisor), so they need one of the two;
    * -p, the regression segments and the right axis's Top and Bottom apply
      to any right-axis curve, so they need debt, GDP or interest (under -r
      GDP is not drawn, but -r then needs debt or interest, which draw).

    Each was checked on 2026-10-13 to draw a byte-identical chart when idle,
    -r excepted: it hid GDP, which ``config_from_choices`` now stops.

    The extra axes' curves (``extra_curve``: the consumer price index, batch
    13.4, the population, 13.5, or both, 14.1; ``fx``, the exchange rates,
    14.2) are fitted by --reg, so the regression segments are not idle while
    one is drawn; the measures and the limits act on the amounts alone. The
    exchange rates are a market's, not smooth, so Daily values and the
    projections pass them by. So are the share prices (``shares``, batch 25),
    which --constant acts on too, dividing them by consumer prices.

    The listed companies' value (``listed``, 25.1) and the balance of
    payments (``payments``, batch 23) are amounts on the right axis, measured, fitted and projected as debt and interest are: -r
    divides it by GDP, so -r is not idle while it is drawn, nor is any of
    the others; the levels of government still need debt or interest.

    Daily values (batch 42.2) act on the smooth series (``config.SeriesKind.filled_in``):
    the right axis's curves, the extra axis's and the inflation curve; so,
    since batch 43.1, do the projections to today (``SeriesKind.projected``),
    idle while none of them is drawn.

    ``compared``: those the comparison chart takes (``comparison_takes``),
    idle with none of the nations' curves.
    """
    return frozenset(idle_option_reasons(
        debt, gdp, interest, extra_curve=extra_curve, shares=shares, listed=listed, payments=payments, inflation=inflation, fx=fx, compared=compared))


def idle_option_reasons(
    debt: bool, gdp: bool, interest: bool, *, extra_curve: bool = False, shares: bool = False, listed: bool = False, payments: bool = False, inflation: bool = False,
    fx: bool = False, compared: frozenset[str] = frozenset(),
) -> dict[str, str]:
    """Return ``idle_options``' names, each with why it is idle, a clause to follow "Greyed because" (batch 29.1)."""
    reasons: dict[str, str] = {}
    if not (debt or gdp or interest or listed or payments or extra_curve or inflation):
        reasons["daily"] = (
            "it acts on the series filled in between their figures (debt, GDP, interest, the listed companies' value, the balance of payments, inflation, "
            "the price index and the population), and none is ticked"
        )
        reasons["projections"] = (
            "it carries on past their last figures the same series (debt, GDP, interest, the listed companies' value, the balance of payments, inflation, "
            "the price index and the population), and none is ticked"
        )
    if not (debt or interest):
        reasons |= dict.fromkeys(("debt-parts", "interest-parts", "own-revenue"), "it acts on debt and interest, and neither is ticked")
        if not (listed or payments):
            reasons["relative"] = "it acts on debt, interest, the listed companies' value and the balance of payments, and none is ticked"
    if not (debt or gdp or interest or listed or payments):
        amounts = ("per-capita", "top", "bottom")
        reasons |= dict.fromkeys(
            amounts if extra_curve or shares or fx else (*amounts, "regression", "regression-tolerance"),
            "it acts on the right axis's curves, and none of debt, GDP, interest, the listed companies' value and the balance of payments is ticked",
        )
        if not shares:
            reasons["constant"] = ("it acts on the right axis's curves and on share prices, and none of debt, GDP, interest, the listed companies' value, "
                                   "the balance of payments and share prices is ticked")
    return {name: why for name, why in reasons.items() if name not in compared}


def ttm_idle_reasons(flags: Mapping[str, bool]) -> dict[str, str]:
    """The options that change nothing while the charts draw TTM changes (--ttm, batch 54.17), each with why, a clause to follow "Greyed because".

    The axis limits are the curves' own, not their changes', so each axis
    fits its changes (``plotting.chart_config``); the regression segments fit
    a curve on a log axis, and a change is on none.
    """
    if not flags.get("ttm", False):
        return {}
    ticked = f"“{by_name('ttm').label}” is ticked"
    return dict.fromkeys(("min", "max", "top", "bottom"), f"{ticked}, and each axis fits the changes drawn on it") | dict.fromkeys(
        ("regression", "regression-tolerance"), f"{ticked}, and no segments are fitted to the changes"
    )


def end_rates_idle_reason(payloads: Mapping[str, str], flags: Mapping[str, bool]) -> str | None:
    """Why "Use End date exchange rates" (--end-rates, batch 54.18) changes no chart of these choices (``PlotConfig.end_rates_bring_nothing``), or None when it may.

    Judged with the box unticked, where the master currency acts on a TTM % change too. None where the choices draw nothing.
    By the dates too, since euro nations alone are converted among themselves before 1999 (13.1); without them while one is
    half typed, so that the box doesn't change with every key.
    """
    read = {key: text.strip() for key, text in payloads.items() if key in ("master", "compare-measure", "base-nation", "start", "end", "settings") and text.strip()}
    undated = {key: text for key, text in read.items() if key not in ("start", "end")}
    for texts in (read, undated):
        try:
            return config_from_choices(texts, {**flags, "end-rates": False}).end_rates_bring_nothing
        except ValueError:
            continue
    return None


def master_idle_reason(text: str, flags: Mapping[str, bool], payloads: Mapping[str, str] | None = None) -> str | None:
    """Return why the master currency ``text`` names (blank: none chosen) changes no chart under these flags, or None when it may (batch 30).

    ``PlotConfig.master_brings_nothing``, on the charts the flags draw.
    Blank, the box's own rules (fewer than two nations, % of GDP in effect,
    no amount drawn), for which the window and the page grey every
    nation's box; with a currency, also a master whose nation is unticked
    (plan 30.2: "its currency is not applied while it is not drawn"), for
    which the written command line leaves it out. None where the flags
    describe no chart (-r with -p) or the text names no currency: the
    field is then as it is. ``payloads``, the fields' texts: the measure
    compared is one of them, and the comparison may be drawn in the master
    (``PlotConfig.compared_in_master``); without them, the default measure.
    """
    compared = (payloads or {}).get("compare-measure", "").strip()
    try:
        currency = parse_master_currency(text) if text.strip() else None
        config = config_from_choices({"compare-measure": compared} if compared and flags.get("compare", False) else {}, flags)
    except ValueError:
        return None
    return dataclasses.replace(config, master_currency=currency).master_brings_nothing


def rates_drawn(flags: Mapping[str, bool]) -> bool:
    """Whether a nation's chart or a commodity's holds exchange rates under these ticks: "Exchange rates" ticked, or a commodity, whose chart is its price in each currency (56.1; ``PlotConfig.draws_rates``)."""
    return flags.get("fx", False) or any(flags.get(switch_of(nation), False) for nation in PRICED)


def as_currency_idle_reason(payloads: Mapping[str, str], flags: Mapping[str, bool]) -> str | None:
    """Why "Also treat as currency" (--treat-as-currency, 56.1) changes no chart of these choices (``PlotConfig.as_currency_brings_nothing``), or None when it may. None where the choices draw nothing."""
    if not any(flags.get(switch_of(nation), False) for nation in COMMODITIES):  # the usual case, told without reading the choices
        return PlotConfig().as_currency_brings_nothing
    read = {key: text.strip() for key, text in payloads.items() if key in ("master", "compare-measure", "base-nation") and text.strip()}
    try:
        return config_from_choices(read, flags).as_currency_brings_nothing
    except ValueError:
        return None


def companies_as_currency_idle_reason(payloads: Mapping[str, str], flags: Mapping[str, bool]) -> str | None:
    """The same of the companies' box (--treat-companies-as-currency, 14.0; ``PlotConfig.companies_as_currency_bring_nothing``)."""
    if not any(flags.get(switch_of(company), False) for company in COMPANIES):
        return PlotConfig().companies_as_currency_bring_nothing
    read = {key: text.strip() for key, text in payloads.items() if key in ("master", "compare-measure", "base-nation") and text.strip()}
    try:
        return config_from_choices(read, flags).companies_as_currency_bring_nothing
    except ValueError:
        return None


def own_prices_idle_reason(flags: Mapping[str, bool]) -> str | None:
    """Why "Each level's own prices (U.S.)" (--constant:own, 58.2) changes no chart of these choices, a clause to follow "Greyed because", or None when it does.

    Greyed then (``frontend.idle_control_reasons``) and left off the written command line, as ``config_from_choices`` clears it.
    """
    if not flags.get("constant", False):
        return unticked("constant")
    if not flags.get(switch_of(nation_by_key("us")), False):
        return "it acts on the United States' chart alone, and that nation is not ticked"
    if not (flags.get("debt", True) or flags.get("interest", True)):
        return "it acts on U.S. debt and interest, and neither is ticked"
    return None


def adjusted_index_drawn(flags: Mapping[str, bool]) -> bool:
    """True when a nation these flags tick publishes a seasonally adjusted price index (``SEASONALLY_ADJUSTED_NATIONS``, batch 13.4).

    Else --cpi:sa changes no chart (the ONS publishes none: the UK alone):
    "Seas. adj." is greyed (``frontend.idle_control_reasons``) and left off
    the written command line (``command_line_tokens``), as
    ``config_from_choices`` clears it.
    """
    ticked = {option.fields[0] for option in options_in("country") if flags.get(option.name)}
    return any(nation.show_field in ticked for nation in NATIONS if nation.key in SEASONALLY_ADJUSTED_NATIONS)


def base_items_idle_reasons(payloads: Mapping[str, str], flags: Mapping[str, bool]) -> dict[str, str]:
    """The boxes of "Base nation" that name no base for the measure compared, by their values ("xau"), each with why (54.13): the commodities', in their own block since 56.1.

    Gold and silver are the exchange rates' alone (Terry, 2026-12-17: "If
    ‘Exchange rates’ is not selected, they would be greyed-out in the ‘Base
    nation’ block"), and since 56.3 the commodities' prices', which can be in
    one of them; one ticked keeps its tick. Empty with the comparison
    off, where every box is greyed with the base's own.
    """
    measure = _compared_measure(payloads) if flags.get("compare", False) else None
    if measure is None or compare_kind(measure) in COMMODITY_BASED:
        return {}
    why = "a commodity is a base of the exchange rates and of the commodities' prices alone, and the measure compared is another"
    return {nation.codes[0]: why for nation in COMMODITIES}


def unticked(name: str) -> str:
    """Why a control is idle while the box of option ``name`` is unticked: "“Mortgage rates” is unticked" (batch 29.1)."""
    return f"“{by_name(name).label}” is unticked"


# The automatic refresh's controls (batch 11.3), greyed together where it can
# bring nothing new (``auto_refresh_idle``).
AUTO_REFRESH_OPTIONS = frozenset({"auto-refresh", "auto-refresh-minutes"})


def auto_refresh_idle(texts: Mapping[str, str], flags: Mapping[str, bool]) -> bool:
    """Whether the automatic refresh can bring nothing new to the charts these choices draw (``PlotConfig.refresh_brings_nothing``).

    ``texts`` are the fields a drawing takes (the window's and the page's
    ``frontend.drawn_payloads``); its own minutes are left out, so the rule
    never depends on them. False where the choices draw nothing (a field in
    the wrong, marked as such): the box stays as it is.
    """
    return AUTO_REFRESH_OPTIONS <= latest_idle(texts, flags)


def latest_idle(texts: Mapping[str, str], flags: Mapping[str, bool]) -> frozenset[str]:
    """Return the latest values' controls that can change nothing on the charts these choices draw, judged on the texts too.

    The automatic refresh's (``AUTO_REFRESH_OPTIONS``, batch 11.3:
    ``PlotConfig.refresh_brings_nothing``); and since batch 28.1 the
    intraday quotes (``PlotConfig.current_brings_nothing``) and the
    projections to today, which only a window the day's quotes can reach
    takes (``PlotConfig.quotes_can_reach``; Terry, plan 28.1: greyed "while
    End is before today, when there is no quote and no projection").
    ``texts`` as for ``auto_refresh_idle``; none where the choices draw
    nothing.
    """
    return frozenset(latest_idle_reasons(texts, flags))


def latest_idle_reasons(texts: Mapping[str, str], flags: Mapping[str, bool]) -> dict[str, str]:
    """Return ``latest_idle``'s names, each with why it is idle, a clause to follow "Greyed because" (batch 29.1)."""
    own = {key: text.strip() for key, text in texts.items() if key not in AUTO_REFRESH_OPTIONS and text.strip()}
    try:
        config = config_from_choices(own, flags)
    except ValueError:
        return {}
    reasons: dict[str, str] = {}
    if config.refresh_brings_nothing is not None:
        reasons |= dict.fromkeys(AUTO_REFRESH_OPTIONS, f"a refresh can bring nothing new: {config.refresh_brings_nothing}")
    if config.current_brings_nothing is not None:
        reasons["current"] = f"the quotes can add nothing: {config.current_brings_nothing}"
    if not config.quotes_can_reach:
        reasons["projections"] = (
            f"the End date, {config.end:%Y-%m-%d}, is more than {QUOTE_MAX_AGE_DAYS} days before today: "
            "a chart ending then is not projected to today"
        )
    return reasons


def choices_from_config(config: PlotConfig) -> tuple[dict[str, str], dict[str, bool]]:
    """Return ``(payloads, flags)`` describing ``config``, for filling the GUI's controls.

    Every GUI option is included; one that can differ by nation
    (``per_nation``) once for each nation, under "NATION:OPTION" ("us:top"),
    and never for both charts. An unset value (a blank yield or dollar
    bound) comes back as "", which the GUI treats as "use the default".
    So does a value equal to a *moving* default (one PlotConfig computes
    afresh, such as the end date "today"): written out as a date it would be
    remembered and frozen, and tomorrow's chart would stop at yesterday.
    """
    defaults = defaults_under(format_settings(config.settings))
    moving = {field.name for field in dataclasses.fields(PlotConfig) if field.default_factory is not dataclasses.MISSING}
    payloads: dict[str, str] = {}
    flags: dict[str, bool] = {}
    for option in OPTIONS:
        if not option.in_gui:
            continue
        field_values = tuple(getattr(config, field) for field in option.fields)
        if per_nation(option):
            # Each nation's own field (the panel under its tab): its value, as
            # far as its chart can draw it (``nation_view``), with the option's
            # other fields as they are (Top's currency: "USD20t" shows as given
            # in every box, the U.S.' too, batch 18.3).
            for nation in NATIONS:
                own = config.for_nation(nation.key)
                value = nation_view(nation, option, getattr(own, option.fields[0]))
                others = tuple(getattr(own, field) for field in option.fields[1:])
                payloads[nation_choice(nation, option)] = (
                    "" if value is None else f"{value:.10g}" if nation.priced and option.name in ("top", "bottom") else option.format((value, *others), own))
        elif option.kind is Kind.VALUE:
            at_moving_default = any(field in moving for field in option.fields) and field_values == tuple(
                getattr(defaults, field) for field in option.fields
            )
            payloads[option.name] = "" if at_moving_default else option.format(field_values, config)
        elif option.name in COMPARE_UNITS:
            # The comparison's own (batch 51.2): the nations' where none is its own (decision 199).
            flags[option.name] = config.compare_units[COMPARE_UNITS.index(option.name)]
        else:
            flags[option.name] = bool(field_values[0])
    return payloads, flags


def _shorter_as_removal(option: Option, text: str, default: tuple | None = None) -> str | None:
    """Return the option's value written as what it drops from the default, when that is shorter; else None.

    ``--no-yields:30y`` rather than ``--yields:3m,2y,5y,10y`` (an option
    with a remover, ``Option.removes``, on its field). None also when the
    text does not parse; the caller then writes it as it is. "" when it
    is the default, spelled another way: nothing need be written.
    ``default``: the list the removal is taken from, when not the default
    for every chart (a nation's own default: Germany's has no 3-month).
    """
    remover = next((other for other in options_of(Kind.VALUE) if other.removes and other.fields == option.fields), None)
    if remover is None:
        return None
    try:
        chosen = option.parse(text)
    except ValueError:
        return None
    if not chosen:
        return None  # "none": dropping every term is refused (``_removed``)
    default = getattr(PlotConfig(), option.fields[0]) if default is None else default
    dropped = [item for item in default if item not in chosen]
    if tuple(chosen) == tuple(default):
        return ""
    if not dropped or not set(chosen) <= set(default):
        return None
    removal = f"{remover.usage.split(':')[0]}:{','.join(dropped)}"
    return removal if len(removal) < len(f"{option.usage.split(':')[0]}:{text}") else None


def nation_view(nation: Nation, option: Option, value: object) -> object:
    """Return what a value of ``option`` draws on ``nation``'s chart (``config.Nation.view``)."""
    return nation.view(option.fields[0], value)


def drawn_config(config: PlotConfig, key: str) -> PlotConfig:
    """Return what nation ``key``'s chart is drawn from: its own values applied, its terms as far as it has them.

    Two configs with the same ``drawn_config`` for every nation draw the same
    charts, though one gives a list for both charts and the other each
    nation's own (the window's command line, ``--yields:3m,2y,7y`` for
    "3m,2y" in Canada's panel and "3m,2y,7y" in the U.S.'s).
    """
    nation = next(nation for nation in NATIONS if nation.key == key)
    own = config.for_nation(key)
    viewed = {
        option.fields[0]: nation_view(nation, option, getattr(own, option.fields[0]))
        for option in options_of(Kind.VALUE)
        if per_nation(option) and not option.removes
    }
    # The options' other fields: a limit in the nation's own currency is one
    # without (batch 18.3).
    for field in PER_NATION_FIELDS:
        viewed.setdefault(field, nation.view(field, getattr(own, field)))
    # A margin with its term not drawn draws nothing (``idle_margins``).
    for term, field in MORTGAGE_MARGINS.items():
        if not own.mortgages or term not in viewed["mortgage_terms"]:
            viewed[field] = field_default(field)
    # Nor the aggregate debts without debt, or with levels (``idle_aggregates``).
    if not own.include_debt or viewed["components"]:
        viewed["debt_aggregates"] = field_default("debt_aggregates")
    # The master currency as far as it converts this chart (batch 30): none
    # on the master's own, under -r, with one nation (``PlotConfig.master_for``).
    viewed["master_currency"] = own.master_for(key)
    # Each date's rate only where the chart is converted (batch 54.18, ``PlotConfig.end_rates_bring_nothing``).
    if viewed["master_currency"] is None:
        viewed["end_rates"] = True
    # Under the TTM changes no limit and no segment's tolerance is read (batch 54.17, ``ttm_idle_reasons``).
    if own.ttm:
        viewed |= dict.fromkeys(("yield_ymin", "yield_ymax", "macro_bottom", "macro_top", "macro_bottom_currency", "macro_top_currency",
                                 "regression_tolerance"))
    return dataclasses.replace(own, nation_settings=(), **viewed)


def _one_amount(option: Option, texts: dict[str, str], nations: Mapping[str, Nation]) -> str | None:
    """Return the text a Top or Bottom is written once with, for every chart, when each nation's gives the same amount; else None.

    Batch 18.3: the "All" tick copies the U.S.' "20t" as "USD20t" into the
    other nations' boxes, so the texts differ, but each nation's draws 20
    trillion U.S. dollars, an unmarked amount being in the nation's own
    currency; one of the marked texts says so for every chart
    (``--top:USD20t``). Not when a box is blank, a text does not parse, or
    none is marked (equal texts are written once already).
    """
    if not texts or not all(texts.values()):
        return None
    try:
        parsed = {key: option.parse(text) for key, text in texts.items()}
    except ValueError:
        return None
    amounts = {(value, currency or nations[key].currency) for key, (value, currency) in parsed.items()}
    marked = [texts[key] for key, (_value, currency) in parsed.items() if currency is not None]
    return marked[0] if len(amounts) == 1 and marked else None


def _nation_tokens(option: Option, texts: dict[str, str], spelling: str) -> list[str]:
    """Return the tokens for a value that differs by nation (``texts``: nation key -> its text; "" the default).

    A list is written once, for every chart, when one list draws each
    nation's own (``nation_view``): for the yield and mortgage terms the
    terms of all of them, as before there were nations
    (``--yields:3m,2y,5y,7y,10y,30y``); else one nation's own list (the U.S.'s
    spreads "10y-2y,7y-1m" draw Canada's "10y-2y"). Otherwise each nation's
    own value is written after its code (``--us:max:8``), and a nation at the
    default needs none. A list for every chart names at least one item, so
    nations left none of it all are each written ``--cdn:yields:none``.
    """
    default = getattr(PlotConfig(), option.fields[0])
    nations = {nation.key: nation for nation in NATIONS}
    if option.fields[0] in _LIST_FIELDS:
        try:
            own = {key: option.parse(text) if text else default for key, text in texts.items()}
        except ValueError:
            own = {}
        # The default first: every nation at its own default (the UK's
        # differs from the others') needs nothing written.
        candidates = [value for value in (default, *own.values()) if value]
        union = [item for value in own.values() for item in value]
        if union and option.fields[0] != "spread_pairs":
            candidates.insert(1, option.parse(",".join(union)))
        for candidate in candidates:
            if own and all(
                nation_view(nations[key], option, candidate) == nation_view(nations[key], option, value)
                for key, value in own.items()
            ):
                if candidate == default:
                    return []
                text = option.format((candidate,), PlotConfig())
                return [_shorter_as_removal(option, text) or f"{spelling}:{text}"]
    if option.fields[0] == "components":
        # The levels (batch 10.5) as a list: written once, for every chart,
        # when one set of letters draws each nation's own (the UK has no "p",
        # so --debt:fp draws its "f"), the default ("": the aggregate lines)
        # first, then the letters of them all.
        try:
            own = {key: option.parse(text) if text else default for key, text in texts.items()}
        except ValueError:
            own = {}
        union = "".join(letter for letter in COMPONENT_LETTERS if any(letter in value for value in own.values()))
        for candidate in dict.fromkeys((default, union, *own.values())):
            if own and all(
                nation_view(nations[key], option, candidate) == nation_view(nations[key], option, value)
                for key, value in own.items()
            ):
                return [] if candidate == default else [f"{spelling}:{candidate}"]
    if option.fields[0] in ("macro_top", "macro_bottom"):
        once = _one_amount(option, texts, nations)
        if once is not None:
            return [f"{spelling}:{once}"]
    tokens = []
    for key, text in texts.items():
        try:
            at_default = not text or nation_view(nations[key], option, option.parse(text)) == nation_view(
                nations[key], option, default
            )
        except ValueError:
            at_default = False
        if not at_default:
            # Shortened from the nation's own default, which is what its
            # removal is taken from (Germany's 2 5 10 30 has no 3-month).
            shorter = _shorter_as_removal(option, text, dict(nations[key].own_defaults).get(option.fields[0], default))
            if shorter != "":
                # The nation's prefix, not its key: Germany's key "de" would be --debt.
                tokens.append(f"--{nations[key].prefix}:{(shorter or f'{spelling}:{text}').lstrip('-')}")
    return tokens


def switch_of(nation: Nation) -> str:
    """Return the name of the switch that chooses ``nation``'s chart ("uk", "germany")."""
    return next(option.name for option in options_in("country") if option.fields == (nation.show_field,))


def command_line_tokens(payloads: Mapping[str, str], flags: Mapping[str, bool]) -> list[str]:
    """Return the shortest command line (after the script name) that reproduces the GUI choices.

    Options left at their defaults are omitted. The GUI passes every option,
    blanks included; blank values are omitted too, and so are values that
    change nothing on any chart (``idle_options``: Top and Bottom, the levels
    and the tolerance with no curve to act on; Min and Max with nothing on the
    yield axis, ``yield_axis_idle``, batch 50.5), whose fields the window and
    the page grey out and keep for when a curve is chosen again.
    """
    defaults, default_flags = choices_from_config(defaults_under(payloads.get("settings", "")))
    defaults["settings"] = ""  # written wherever any is changed
    tokens: list[str] = []
    idle = idle_options(
        flags.get("debt", True), flags.get("gdp", True), flags.get("interest", True),
        extra_curve=flags.get("cpi", False) or flags.get("population", False), shares=flags.get("stocks", False), listed=flags.get("listed", False), payments=flags.get("payments", False),
        inflation=flags.get("inflation", False), fx=rates_drawn(flags), compared=comparison_takes(payloads, flags),
    )
    idle_keys = idle_margins(payloads, flags) | idle_aggregates(payloads, flags)
    if yield_axis_idle(flags):
        idle = idle | {"min", "max"}
    idle = idle | frozenset(ttm_idle_reasons(flags))
    # A commodity's limits (54.14), after its code, while its chart is drawn; nothing else of a commodity's is a choice.
    price_limits = [] if flags.get("ttm", False) else [
        f"--{nation.prefix}:{bound}:{text}"
        for nation in NATIONS if nation.priced and flags.get(switch_of(nation), False)
        for bound in ("top", "bottom") if (text := payloads.get(nation_choice(nation, by_name(bound)), "").strip())
    ]
    payloads = {
        key: text for key, text in payloads.items()
        if key.split(":")[-1] not in idle and key not in idle_keys and key.split(":")[0] not in PRICED_KEYS
    }
    # The automatic refresh's minutes are greyed where it brings nothing new
    # (batch 11.3); its box is written, as every greyed tick is.
    if payloads.get("auto-refresh-minutes", "").strip() and auto_refresh_idle(payloads, flags):
        del payloads["auto-refresh-minutes"]
    # The master currency where it changes no chart (batch 30): greyed, or
    # its nation unticked.
    if payloads.get("master", "").strip() and master_idle_reason(payloads["master"], flags, payloads) is not None:
        del payloads["master"]
    # The price index seasonally adjusted where it changes no chart (batch
    # 13.4): greyed with the UK the only nation ticked, its tick kept.
    if payloads.get("cpi-adjustment", "").strip() and not adjusted_index_drawn(flags):
        del payloads["cpi-adjustment"]
    # U.S. debt and interest at each level's own prices (58.2), where none is drawn at constant prices.
    if payloads.get("constant-own", "").strip() and own_prices_idle_reason(flags) is not None:
        del payloads["constant-own"]

    # The nations' switches, unless the ones chosen are those drawn by default; the commodities by name after them (56.1), which
    # stand alone where no nation is chosen.
    countries = [option for option in options_in("country") if option.in_gui]
    chosen = [option for option in countries if flags.get(option.name)]
    by_default = [option for option in countries if option.fields[0] in {n.show_field for n in NATIONS if n.shown_by_default}]
    if chosen and chosen != by_default:
        by_field = {nation.show_field: nation for nation in NATIONS}
        named = [option for option in chosen if not by_field[option.fields[0]].priced]
        goods = [by_field[option.fields[0]] for option in chosen if by_field[option.fields[0]].commodity]
        shares = [by_field[option.fields[0]] for option in chosen if by_field[option.fields[0]].shares_of]
        firms = [by_field[option.fields[0]] for option in chosen if by_field[option.fields[0]].company]
        if all(option.command_line for option in named):
            tokens += [option.flag for option in named]
        else:
            # A nation with no switch on the command line: every chosen nation
            # by its code (its first: ca, us, gb, de), "--nations:ca,gb".
            tokens.append("--nations:" + ",".join(by_field[option.fields[0]].codes[0] for option in named))
        if goods:
            tokens.append("--commodities:" + ",".join(commodity_word(nation) for nation in goods))
        if shares:
            tokens.append("--equities:" + ",".join(equity_word(nation) for nation in shares))
        if firms:
            tokens.append("--companies:" + ",".join(company.codes[0] for company in firms))

    # The curves go here, once the values are written: what they say depends on
    # whether those name a series (``_series_tokens``).
    curves_at = len(tokens)
    # A nation not drawn writes nothing (its fields stay in the window for when it is), so a value the nations drawn
    # share is written once. With one drawn alone the nations of the default charts count too, so that its value goes
    # after its code. (Until batch 54.19 Canada and the U.S., drawn or not, counted always; the UK, a default nation
    # since, would have had --max:9 for the two written twice.)
    drawn = [n for n in TRUE_NATIONS if flags.get(switch_of(n), False)]
    written_for = drawn if len(drawn) > 1 else [n for n in TRUE_NATIONS if n.shown_by_default or n in drawn]

    # The measure and the line labels: each switch that is on, spelled out; the labels, a flag since batch 54.19, where
    # they were written as a switch, when not at their default.
    tokens += [
        f"--{option.name}" for option in options_of(Kind.SWITCH) if option.group != "country" and flags.get(option.name)
    ]
    tokens += [
        f"--{name}" if flags[name] else f"--no-{name}"
        for name in _WRITTEN_WITH_SWITCHES if name in flags and flags[name] != default_flags[name]
    ]
    # Values, each by the first spelling the help shows (--dimensions:,
    # --reg:). The levels are written on a curve that is shown: --debt:fp, or
    # --interest:fp when debt is off (both mean the same). A value that turns
    # a flag on (--reg:TOL) is left out while that flag is off, where it has
    # no effect, and otherwise stands for the flag too.
    # A value that differs by nation (the window's panel under each tab, keys
    # "us:top") is written once when it can be, else after each nation's
    # code (``_nation_tokens``).
    level_key = "interest" if not flags.get("debt", True) and flags.get("interest", True) else "debt"
    values: list[str] = []
    stood_for: set[str] = set()
    named_by_values: set[str] = set()

    def note_named(option: Option, written: list[str]) -> None:
        """Note the curve a value just written names (``series_named``): a removal, or a list that is none, names nothing."""
        switch = _series_of_value(option)
        if switch is not None and any(":no-" not in token and not token.startswith("--no-") and not token.endswith(":none") for token in written):
            named_by_values.add(level_key if option.name in _PART_OPTIONS else switch.name)

    for option in options_of(Kind.VALUE):
        text = payloads.get(option.name, "").strip()
        texts = {}
        # The levels on a curve that is shown (--debt:fp, or --interest:fp).
        spelling = f"--{level_key}" if option.name in _PART_OPTIONS else option.usage.split(":")[0]
        if per_nation(option):
            texts = {nation.key: payloads.get(nation_choice(nation, option), text).strip() for nation in written_for}
            text = text if len(set(texts.values())) > 1 else next(iter(texts.values()))
        # "none" in every nation's field is written for each: a list for every chart is never none.
        if len(set(texts.values())) > 1 or (texts and _is_none(text)):
            if option.turns_on and not flags.get(option.turns_on, default_flags.get(option.turns_on)):
                continue
            written = _nation_tokens(option, texts, spelling)
            if written and option.turns_on:
                stood_for.add(option.turns_on)
            values += written
            note_named(option, written)
            continue
        default = defaults.get(option.name)
        if default is None and per_nation(option) and option.format:
            default = option.format((getattr(PlotConfig(), option.fields[0]),), PlotConfig())
        if not text or text == default:
            continue
        if option.turns_on:
            if not flags.get(option.turns_on, default_flags.get(option.turns_on)):
                continue
            stood_for.add(option.turns_on)
        shorter = _shorter_as_removal(option, text)
        if shorter != "":  # "": the default, spelled another way ("3m,2,5,10,30")
            values.append(shorter or f"{spelling}:{text}")
            note_named(option, values[-1:])

    # The series, curves and rates alike, as their rule wants them written (``_series_tokens``): the curves where the
    # countries end, the rates in their places among the flags.
    series = _series_tokens(flags, default_flags, stood_for, named_by_values)
    # On/off flags in the window (--cur, --reg): only when not at their default. The comparison's own measure of
    # amounts where it differs from the nations' (batch 51.2).
    for option in options_of(Kind.FLAG):
        if option.name in series:
            if series[option.name]:
                tokens.append(series[option.name])
            continue
        if option.name in stood_for or option.name in COMPARE_UNITS or option.name in _WRITTEN_WITH_SWITCHES:
            continue
        if option.in_gui and option.name in flags and flags[option.name] != default_flags[option.name]:
            tokens.append(f"--{option.name}" if flags[option.name] else f"--no-{option.name}")
    tokens += _compare_unit_tokens(payloads, flags, idle)
    # --no-ver has no control (batch 37.2): the window and the page started
    # with it keep it in their flags, and write it, so a copy of the line keeps it.
    if flags.get("version") is False:
        tokens.append(NO_VERSION_TOKEN)
    tokens[curves_at:curves_at] = [series[option.name] for option in options_of(Kind.TOGGLE) if series[option.name]]
    return tokens + values + price_limits


# The page's query parameter that holds the chart's command line.
ADDRESS_KEY = "chart"


def chart_link(base: str | None, tokens: Sequence[str]) -> str:
    """Return the chart's own link, to share it (batch 28.5): the page's address with the chart's command line.

    ``base`` is the address the page is visited at (``st.context.url``,
    without its query), or in the window ``config.WEB_PAGE_ADDRESS``
    (batch 31.3: the same chart on the page). On Community Cloud the app
    runs in a frame whose address ends ``/~/+/`` (measured 2026-10-28),
    which is cut, so the link is the one the address bar shows. The
    defaults' link ends ``?chart=``: a bare address would draw what the
    visitor's browser remembers (``web._starting_choices``). With no
    ``base`` (AppTest) the link is its query alone.
    """
    root = re.sub(r"/~/\+/?$", "/", base or "")
    if root and not urllib.parse.urlsplit(root).path:
        root += "/"  # "http://localhost:8501", as Streamlit gives it, read as the address bar shows it
    return f"{root}?{urllib.parse.urlencode({ADDRESS_KEY: ' '.join(tokens)})}"


def _compared_measure(payloads: Mapping[str, str]) -> str | None:
    """The measure the comparison's field names (blank: the default), or None where it names none (a typing slip)."""
    text = payloads.get("compare-measure", "").strip()
    try:
        return parse_compare_measure(text)[0] if text else DEFAULT_COMPARE_MEASURES[0]
    except ValueError:
        return None


def rates_compared(payloads: Mapping[str, str], flags: Mapping[str, bool]) -> bool:
    """Whether these choices compare the exchange rates (--compare:fx), as ``PlotConfig.compares_rates`` says of a configuration."""
    measure = _compared_measure(payloads) if flags.get("compare", False) else None
    return measure is not None and compare_kind(measure) == "fx"


def compare_unit_idle_reasons(payloads: Mapping[str, str], flags: Mapping[str, bool]) -> dict[str, str]:
    """The comparison's own measure of amounts that changes nothing (batch 51.2), each with why, a clause to follow "Greyed because".

    It acts on the amounts compared, debt, GDP, interest and the balances (``compare.solo_config``): with the
    comparison off, or a rate, the price index or the population compared, all three; with GDP compared, its % of
    GDP, GDP being compared as an amount.
    """
    if not flags.get("compare", False):
        return dict.fromkeys(COMPARE_UNITS, unticked("compare"))
    measure = _compared_measure(payloads)
    if measure is None:
        return {}
    if compare_kind(measure) not in ("amount", "balance"):
        return dict.fromkeys(
            COMPARE_UNITS,
            "it acts on the amounts compared (debt, GDP, interest, the listed companies' value and the balances of payments), and the measure compared is not one",
        )
    greyed = {}
    if measure == "gdp":
        greyed["compare-relative"] = "GDP is compared as an amount, never as a share of itself"
    if measure not in REVENUE_MEASURES:
        greyed["compare-own-revenue"] = "it acts on debt and interest, which a government owes, and the measure compared is neither"
    return greyed


def base_total_idle_reasons(payloads: Mapping[str, str], flags: Mapping[str, bool]) -> dict[str, str]:
    """"Base = total of tab nations" greyed where the comparison cannot be drawn as shares of the nations' total (batch 54.3, ``config.base_total_refusal``), with why.

    A measure that does not add up, or the comparison's % of GDP or per capita in effect (its own, else the nations',
    ``config.compared_units``). With the comparison off it is greyed with the base nation's box
    (``frontend.idle_control_reasons``).
    """
    if not flags.get("compare", False):
        return {}
    measure = _compared_measure(payloads)
    if measure is None:
        return {}
    units = compared_units(
        tuple(flags.get(name) for name in COMPARE_UNITS), tuple(bool(flags.get(name, False)) for name in NATION_UNITS)
    )
    why = base_total_refusal(measure, units.relative, units.per_capita, units.own_revenue)
    return {} if why is None else {"base-total": why}


def _compare_unit_tokens(payloads: Mapping[str, str], flags: Mapping[str, bool], idle: frozenset[str]) -> list[str]:
    """The fewest of --compare-relative, --compare-per-capita, --compare-constant and --compare-own-revenue (or their --no- forms) that give the comparison its own measure (batch 51.2).

    None while the comparison is off (decision 199: its own are then forgotten, and its next opening takes the
    nations'). Each box is judged against what the nations' give it where none is written: -r and --constant as
    they act, cleared where idle (``config_from_choices``), and the exclusions of ``config.compared_units``. A
    greyed box changes nothing (``compare_unit_idle_reasons``), so it asks for nothing.
    """
    if not flags.get("compare", False):
        return []
    nations = (
        bool(flags.get("relative", False)) and "relative" not in idle,
        bool(flags.get("per-capita", False)),
        bool(flags.get("constant", False)) and "constant" not in idle,
        bool(flags.get("own-revenue", False)) and "own-revenue" not in idle,
    )
    greyed = compare_unit_idle_reasons(payloads, flags)
    wanted = tuple(bool(flags.get(name, theirs)) for name, theirs in zip(COMPARE_UNITS, nations))
    counted = tuple(index for index, name in enumerate(COMPARE_UNITS) if name not in greyed)
    own = _fewest_own(wanted, nations, counted)
    return [f"--{name}" if given else f"--no-{name}" for name, given in zip(COMPARE_UNITS, own) if given is not None]


def _fewest_own(wanted: tuple[bool, ...], nations: tuple[bool, ...], counted: tuple[int, ...]) -> tuple[bool | None, ...]:
    """The comparison's own four with the fewest given (each True, False or None) that ``config.compared_units`` turns into ``wanted`` at the places ``counted``, the nations' ``nations`` filling the rest.

    The first found of the fewest, in the order None, True, False at each place; none refused by
    ``check_compare_units``. Four places of three values: 81 tried.
    """
    best: tuple[bool | None, ...] | None = None
    for own in product((None, True, False), repeat=len(COMPARE_UNITS)):
        if (own[0] or own[3]) and sum(map(bool, own)) > 1:
            continue  # refused (``check_compare_units``)
        units = compared_units(own, nations)
        if all(units[index] == wanted[index] for index in counted):
            if best is None or sum(given is not None for given in own) < sum(given is not None for given in best):
                best = own
    return best if best is not None else (None,) * len(COMPARE_UNITS)


# The flags the line writes among the switches, where they were written before they became flags (batch 54.19: the
# line labels, a switch until then), so that a line keeps its order.
_WRITTEN_WITH_SWITCHES = ("label",)


def _series_tokens(
    flags: Mapping[str, bool], default_flags: Mapping[str, bool], stood_for: set[str], named_by_values: set[str]
) -> dict[str, str]:
    """Return the token each series switch is written with ("" for none), the fewest that draw just these (batch 38.2; any series on by default, batch 54.19).

    With every series on drawn by default and no value naming one, name the
    series on or negate those drawn by default that are off, whichever is
    shorter (both mean the same under the series rule; all off needs every
    "--no-"). Otherwise something on the line names a series, so every series
    on must be named too, or it would be hidden: the four curves with the
    policy rate are --gdp --debt --interest --yield --policy. A value names its
    own series (--yields:2,10, --po:market), so it is not named again, and a
    series off with its list kept says so (--no-yield --yields:2,10). A rate
    turned on by a nation's "none" alone (--cdn:policy:none) is named by
    nothing; if nothing else is named either, the series drawn by default that
    are off are written out, or they would be drawn.
    """
    switches = series_switches()
    on = {option.name: bool(flags.get(option.name, default_flags.get(option.name, False))) for option in switches}
    by_default = {option.name for option in switches if default_flags.get(option.name, False)}
    written = dict.fromkeys(on, "")
    beyond = [name for name in on if on[name] and name not in by_default]
    if named_by_values or beyond:
        positive = [name for name in on if on[name] and name not in named_by_values and name not in stood_for]
        if not positive and not named_by_values:
            written.update({name: f"--no-{name}" for name in by_default if not on[name]})
            return written
        written.update({name: f"--{name}" for name in positive})
        written.update({name: f"--no-{name}" for name in named_by_values if name in on and not on[name]})
        return written
    positive = [name for name in on if on[name] and name not in stood_for]
    negative = [name for name in by_default if not on[name]]
    if negative and (not positive or len(negative) <= len(positive)):
        written.update({name: f"--no-{name}" for name in negative})
    elif negative:
        written.update({name: f"--{name}" for name in positive})
    return written


# ---------------------------------------------------------------------------
# Help text
# ---------------------------------------------------------------------------

_HELP_INDENT = "    "
_HELP_COLUMN = 36  # width of the spellings column (fits "--interest:LETTERS / --i:LETTERS")
_HELP_MIN_GAP = 3  # a spelling longer than the column still gets this many spaces
_HELP_INTRO = """\
Run with no flags to open the interactive window with the charts of Canada, the
U.S. and the UK (Germany's, France's, Portugal's, Italy's, Spain's, the
Netherlands', Japan's, Australia's, Finland's, Ireland's, Denmark's, Norway's,
South Korea's, India's, China's, Mexico's, South Africa's, Brazil's,
Switzerland's, Sweden's, New Zealand's, Iceland's, Poland's, Czechia's,
Hungary's, Romania's and the European Union's when asked for, --nations:de,
--nations:fr and so on, which -c, -u and --uk may join). Flags set the window's
starting values.

Names are case-insensitive, the dashes in front are optional, and any leading
part of a name will do: -r, --rel and --relative are the same. A name is never
matched by its first letter alone (--reg is not -r, --yes is not --yield). An
option that takes a value is written NAME:VALUE, and one that takes none must
not be given one (-r:1 is an error).

Naming a series (--gdp, --policy, --yields:2,10, --mo:5) draws only the series
named, and the window then starts from Reset's values rather than the settings
it remembers, for Canada, the U.S. and the UK unless others are named, with
both "Remember my" boxes unticked unless --rem is given. A line naming no series starts from
the settings remembered, with the options named laid over them.

{per_nation}
"""
_HELP_NATIONS = (
    "A nation's code in front sets a value for its chart only: --us:top:20t, --cdn:yields:2,10, "
    "--us:no-y:30 (codes ca or cdn, us, gb or uk, ger or deu, fr or fra, pt or prt, it or ita, es or esp, nl or nld, jp or jpn, aus, fi or fin, ie or irl, dk or dnk, nor, kr or kor or rok, ind, cn or chn, mx or mex, za or zaf, br or bra, ch or che, swe, nz or nzl, is or isl, pl, cz or cze, hu or hun, ro or rou, eu or eu27, and for a commodity's limits its code or its name, xau or gold, cpr or copper, written in full, for a share index's its nation's after eq, and for a company's its share's symbol; Germany's de, Australia's au, "
    "Norway's no, India's in, Sweden's se and Poland's pol only in --nations, since --de is --debt, --au --auto-refresh, --no- the start of --no-yields, --in --interest, --se --settings and --pol the start of --policy). It goes on {names}; the nation's own value replaces the one for both charts. "
    "A nation's own list may be none (--cdn:yields:none). A list for every chart draws on each chart the items that "
    "nation has; a chart left none of them draws none, with a warning (-c --yields:7,20)."
)


def help_epilog() -> str:
    """Return the option reference printed after argparse's own ``--help`` output."""
    names = [option.usage.split(":")[0] for option in OPTIONS if per_nation(option)]
    nations = _HELP_NATIONS.format(names=", ".join(names[:-1]) + " and " + names[-1])
    intro = _HELP_INTRO.format(per_nation=textwrap.fill(nations, width=79, break_on_hyphens=False))
    lines = intro.split("\n")
    for group, heading in GROUPS.items():
        lines.append(heading)
        for option in OPTIONS:
            if option.group != group or not option.command_line:
                continue
            width = max(_HELP_COLUMN, len(option.usage) + _HELP_MIN_GAP)
            first, *rest = option.help.split("\n")
            lines.append(f"{_HELP_INDENT}{option.usage:<{width}}{first}")
            lines.extend(f"{_HELP_INDENT}{'':<{width}}{line}" for line in rest)
        lines.append("")
    return "\n".join(lines)

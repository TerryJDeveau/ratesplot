#!/usr/bin/env python3
"""Check the help beside each control (batch 29.1, decision 76) where no window is needed.

* every control the window and the page show (``Option.in_gui``) has a
  short text, the option's own ``help``, which its ⓘ panel and its "?" tip
  show;
* every topic an option names (``Option.topic``) has its file,
  ``docs/help/TOPIC.md``, and every file there is named by an option;
* each topic reads as the window renders it (``frontend.help_blocks``): a
  heading first, every link to an http(s) address or to another topic
  (``?help=TOPIC``, batch 29.2), which must exist; a name no option gives is
  refused (``frontend.help_text``), as the page's address may hold anything;
* each nation's panel (batch 50.3): every control whose topic has nation
  sections finds its nation's section (``frontend.help_section``), opened by a
  short paragraph, which its help then carries, with the command line in the
  nation's form and More at the section's anchor;
* ``frontend.greyed_reason`` gives a reason exactly where the window greys a
  control (the rule of ``gui._update_dependent_controls`` and
  ``gui._update_auto_refresh``, which the page follows), for every control of
  every nation, over every combination of the switches that grey things and
  a few fields that do; and ``frontend.all_tick_reason`` exactly where an
  "All" box is greyed (``all_tick_offered``).

The reasons are given by the same rules that grey (``options.idle_option_reasons``
and the rest), so the last check guards the one place they could part: a
control greyed by a rule that gives no reason, or the other way round.

No network, no window. The ⓘ panels and More are checked in the window by
``tools/verify_gui.py`` (group ``batch291``), the tips and the help view on
the page by ``tools/verify_web.py``.

Usage (from the project root)::

    python tools/check_help.py

Exit code 1 on any FAIL.
"""

from __future__ import annotations

import concurrent.futures
import itertools
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ratesplot.cli import sort_tokens  # noqa: E402
from ratesplot.compare import compared_currency, compared_fx_reference  # noqa: E402
from ratesplot.config import COMMODITY_KEYS, COMPANY_KEYS, COMPARE_KEY, EQUITY_KEYS, PRICED_KEYS, EURO_NATION_KEYS, NATIONS, PlotConfig  # noqa: E402
from ratesplot.frontend import (  # noqa: E402
    ALL_TICKS,
    GREYABLE_OPTIONS,
    HELP_DIR,
    LINE_TOPICS,
    LIMITS_TOPIC,
    MASTER,
    all_tick_offered,
    all_tick_reason,
    block_shown,
    control_blocks,
    drawn_payloads,
    greyed_line,
    greyed_reason,
    greyed_reasons,
    GENERAL_IN_PANELS,
    heading_anchor,
    help_address,
    help_blocks,
    help_link_topic,
    choice_rows,
    help_section,
    help_text,
    help_topics,
    idle_choices,
    idle_nation_keys,
    master_label,
    master_text,
    master_ticked,
    more_section,
    nation_boxes,
    none_drawn,
    option_help_lines,
    option_of,
    panel_lists,
    topic_help_lines,
)
from ratesplot.options import OPTIONS, Kind, base_items_idle_reasons, by_name, choices_from_config, command_line_tokens, config_from_choices, nation_choice  # noqa: E402

results: list[bool] = []


def check(label: str, condition: bool, detail: object = "") -> None:
    results.append(bool(condition))
    shown = f"  [{detail}]" if not condition or detail else ""
    print(f"{'ok  ' if condition else 'FAIL'} {label}{shown}", flush=True)


def greyed_in_window(key: str, payloads: dict[str, str], flags: dict[str, bool], idle: frozenset[str], nations: frozenset[str]) -> bool:
    """Whether the window greys control ``key``: its rule (``gui._update_dependent_controls``, ``gui._update_auto_refresh``), written out again."""
    option = option_of(key)
    if option.kind is not Kind.VALUE:
        return option.name in GREYABLE_OPTIONS and option.name in idle
    if option.turns_on not in flags and option.name not in GREYABLE_OPTIONS:
        return False
    off = option.turns_on in flags and not flags[option.turns_on]
    # A metal's Top and Bottom are its price's axis (54.14), as a share index's (batch 57) and a company's (14.0) are: only the TTM changes grey them.
    prices = key.split(":")[0] in PRICED_KEYS and key.split(":")[-1] in ("top", "bottom") and not flags.get("ttm", False)
    return off or (option.name in idle and not prices) or key in nations


def check_texts() -> None:
    """Every control has a short text."""
    print("-- the short texts")
    shown = [option for option in OPTIONS if option.in_gui]
    without = [option.name for option in shown if not " ".join(option.help.split())]
    check(f"each of the {len(shown)} controls has a short text", not without, without)


def check_topics() -> None:
    """Each topic named has its file, each file is named, each reads as the window renders it."""
    print("-- the topics")
    # The options' topics, and the two lines' under the charts (no option names those).
    topics = {**help_topics(), **{topic: () for topic in LINE_TOPICS}}
    check("at least one topic named", bool(topics), sorted(topics))
    check("the lines' topics are not also an option's", not set(LINE_TOPICS) & set(help_topics()), sorted(LINE_TOPICS))
    files = {path.stem for path in HELP_DIR.glob("*.md")}
    check("every topic named has its file in docs/help", set(topics) <= files, sorted(set(topics) - files))
    check("every file in docs/help is named by an option or a line", files <= set(topics), sorted(files - set(topics)))
    for topic, named in topics.items():
        blocks = help_blocks(help_text(topic))
        named_by = ", ".join(option.name for option in named) or f"the line “{LINE_TOPICS[topic]}”"
        check(f"{topic} (named by {named_by}): opens with a heading",
              bool(blocks) and blocks[0].kind == "heading" and blocks[0].level == 1, blocks[0] if blocks else None)
        links = [span.url for block in blocks for span in block.spans if span.style == "link"]
        between = [help_link_topic(url) for url in links if help_link_topic(url) is not None]
        bad = [url for url in links if help_link_topic(url) is None and not url.startswith(("https://", "http://"))]
        check(f"{topic}: its {len(links) - len(between)} other links all to http(s) addresses", not bad, bad)
        unknown = [name for name in between if name not in topics or name == topic]
        check(f"{topic}: its {len(between)} links to topics each name another topic", not unknown, unknown)
    check("a topic's link is read back as its topic", help_link_topic(help_address("debt")) == "debt"
          and help_link_topic("https://example.org/?help=debt") is None)
    for name in ("../README", "nonsense", ""):
        try:
            help_text(name)
            refused = False
        except KeyError:
            refused = True
        check(f"a topic no option names is refused: {name!r}", refused)


# The topics whose sections are the nations' (batch 50.3), and the longest a nation's own paragraph may be, so its ⓘ stays a panel.
NATION_TOPICS = ("yields", "spreads", "policy-rates", "mortgages", "levels", "limits")
LONGEST_OWN_LINES = 700
# The margins beside a term's box in a nation's panel (``options.margin_options``): the prime rate's and the UK's tracker's.
MARGINS = {"cdn": ("prime-margin",), "us": ("prime-margin",), "uk": ("tracker-margin",)}


# The commodities' boxes (56.1, 56.2), by the names of their switches.
COMMODITY_BOXES = [name for name, key in nation_boxes().items() if key in COMMODITY_KEYS]
# The share-price indexes' (batch 57), and those of both blocks that go into the sets of three (``some_nations_ticked``): no rule tells one commodity from
# another, nor one index from another but by the currency it is quoted in, a nation's too.
EQUITY_BOXES = [name for name, key in nation_boxes().items() if key in EQUITY_KEYS]
# The companies' (14.0), two of them in the sets: one like another too, but that a company is its own currency.
COMPANY_BOXES = [name for name, key in nation_boxes().items() if key in COMPANY_KEYS]
IN_THREES = {name for name, key in nation_boxes().items() if key not in PRICED_KEYS or key in ("xau", "xag", "wti", "eqca", "equs", "eqde", "eqea", "nvda", "aapl")}


def some_nations_ticked(boxes: dict[str, str]) -> list[tuple[bool, ...]]:
    """The nations' boxes ticked in the combinations that can tell one rule from another: any one, two or three, all but one, all, and each currency's nations.

    Every combination, until the fourteenth nation (decision 212) made them
    16,383, doubling with each nation. What the boxes grey goes by how many
    are ticked and whether two currencies are among them. Of the commodities and the
    share indexes a few alone go into the sets of three (``IN_THREES``; batch 57's 76 boxes
    made 70,300 of them).
    """
    names = list(boxes)
    currencies = {name: next(nation.currency for nation in NATIONS if nation.key == key) for name, key in boxes.items()}
    chosen = [set(some) for count in (1, 2, 3, len(names) - 1, len(names)) for some in itertools.combinations([name for name in names if count != 3 or name in IN_THREES], count)]
    chosen += [{name for name in names if currencies[name] == currency} for currency in sorted(set(currencies.values()))]
    return list(dict.fromkeys(tuple(name in some for name in names) for some in chosen))


def check_nation_sections() -> None:
    """Each nation's panel: its controls' topics each have its section, opened by its own short paragraph, which the ⓘ shows (batch 50.3)."""
    print("-- each nation's own help (batch 50.3)")
    for nation in NATIONS:
        # The panel's controls that name a topic: its lists, a term's margin beside its box, Top and Bottom, the limits' heading.
        named = [option for option in panel_lists(nation) if option.topic in NATION_TOPICS]
        named += [by_name(name) for name in MARGINS.get(nation.key, ())]
        named += [by_name("top"), by_name("bottom")]
        for option in named:
            key = nation_choice(nation, option)
            section = help_section(option.topic, nation)
            check(f"{nation.name}, {option.label}: its section of {option.topic}, opened by its own paragraph",
                  section is not None and bool(section.paragraph), section)
            if section is None or not section.paragraph:
                continue
            check(f"{nation.name}, {option.label}: its paragraph short ({len(section.paragraph)} characters)",
                  len(section.paragraph) <= LONGEST_OWN_LINES, len(section.paragraph))
            lines = option_help_lines(option, key)
            check(f"{nation.name}, {option.label}: its ⓘ carries the paragraph, plain, and the command line in its form",
                  section.plain in lines and "**" not in section.plain and "](" not in section.plain
                  and lines[-1].startswith(f"Command line: --{nation.prefix}:"), lines)
            check(f"{nation.name}, {option.label}: on the page, the paragraph as Markdown",
                  section.paragraph in option_help_lines(option, key, markdown=True))
            check(f"{nation.name}, {option.label}: More at its section, #{section.anchor}",
                  help_address(option.topic, more_section(option.topic, key, option)) == f"?help={option.topic}#{heading_anchor(section.heading)}")
        limits = help_section(LIMITS_TOPIC, nation)
        check(f"{nation.name}: the limits' heading's ⓘ adds its currency's paragraph",
              limits is not None and topic_help_lines("x", LIMITS_TOPIC, f"{nation.key}:{LIMITS_TOPIC}") == ("x", limits.plain))
    # Debt at face value or market value, Japan's and Australia's (batch 54.37), fifteen nations' more (54.55) and Poland's, Czechia's and Hungary's (11.2): the two boxes,
    # the UK's net debt between them, each nation's own words on them.
    aggregate = by_name("aggregate")
    with_market = [nation for nation in NATIONS if "market" in nation.debt_aggregates]
    check("market value: twenty nations', a box beside their face value",
          [nation.key for nation in with_market] == ["cdn", "us", "uk", "de", "fr", "pt", "it", "es", "nl", "jp", "au", "fi", "ie", "dk", "no", "ch", "se", "pl", "cz", "hu"]
          and all(choice_rows(aggregate, "", nation) == [("", [box]) for box in (
              ("gross", "Face value"), *([("net", "Net (public sector, ex banks)")] if nation.key == "uk" else []), ("market", "Market value"))] for nation in with_market),
          [nation.key for nation in with_market])
    for nation in with_market:
        section = help_section("debt", nation)
        lines = option_help_lines(aggregate, nation_choice(nation, aggregate))
        check(f"{nation.name}, Aggregate debts: its ⓘ says what the two are, short ({len(section.paragraph) if section else 0} characters), in its form",
              section is not None and 0 < len(section.paragraph) <= LONGEST_OWN_LINES and section.plain in lines
              and "Face value" in section.plain and "Market value" in section.plain
              and lines[-1].startswith(f"Command line: --{nation.prefix}:aggregate:LIST"), lines)
    for name in sorted(GENERAL_IN_PANELS):
        lines = option_help_lines(by_name(name), f"cdn:{name}")
        check(f"{name}: every nation's alike, the general text, its command line in the nation's form",
              len(lines) == 3 and lines[-1].startswith("Command line: --cdn:") and more_section("limits", f"cdn:{name}", by_name(name)) is None, lines)
    check("a control for every chart: the general text and command line, More at the top",
          option_help_lines(by_name("yields")) == option_help_lines(by_name("yields"), "yields")
          and option_help_lines(by_name("yields"))[-1] == f"Command line: {by_name('yields').usage}"
          and more_section("yields", "yields") is None)
    check("a heading naming several nations is each one's (the euro nations' policy rates)",
          all(help_section("policy-rates", nation) is not None and help_section("policy-rates", nation).heading
              == "France, Portugal, Italy, Spain, the Netherlands, Finland and Ireland" for nation in NATIONS if nation.key in EURO_NATION_KEYS))
    check("the anchor is Streamlit's: lower case, spaces as hyphens, punctuation out",
          heading_anchor("France, Portugal, Italy, Spain, the Netherlands, Finland and Ireland") == "france-portugal-italy-spain-the-netherlands-finland-and-ireland"
          and heading_anchor("The United States") == "the-united-states")


# The switches whose every combination ``check_reasons`` tries; the first few named by each process's share.
_SWITCHES = (
    "debt", "gdp", "interest", "relative", "constant", "yield", "mortgages", "spreads", "policy", "inflation", "regression",
    "current", "auto-refresh", "cpi", "population", "payments",
)
_SHARED_SWITCHES = 4


# The four variants of ``_reason_variants`` with a box ticked besides, tried apart from the switches: with them each would double their combinations.
_TTM_VARIANT = "TTM % change ticked, limits typed"
_OWN_REVENUE_VARIANT = "As % of own revenue ticked"
_LISTED_VARIANT = "Listed companies' value ticked"
_STOCKS_VARIANT = "Share prices ticked"


def _reason_variants(base_payloads: dict) -> dict[str, dict]:
    """The fields ``check_reasons`` tries the switches with, by name."""
    first_level = {nation.key: nation.level_boxes[0][0] for nation in NATIONS if nation.level_boxes}
    return {
        "the defaults": {},
        "End before today": {"end": "2020-01-01"},
        "levels for every nation, Canada's terms without prime": {
            **{nation_choice(nation, by_name("debt-parts")): letter for nation in NATIONS for key, letter in first_level.items() if key == nation.key},
            nation_choice(next(nation for nation in NATIONS if nation.key == "cdn"), by_name("mortgage-terms")): "5",
        },
        _TTM_VARIANT: {"top": "5t", "max": "8", "regression-tolerance": "2"},  # batch 54.17
        _OWN_REVENUE_VARIANT: {"payments-items": "trade"},  # batch 58.1
        _LISTED_VARIANT: {"top": "5t"},  # 25.1
        _STOCKS_VARIANT: {"top": "5t", "regression-tolerance": "3"},  # 25
    }


def _reasons_of(share: tuple[str, tuple[bool, ...]]) -> tuple[int, int, int, int, tuple | None]:
    """One share of ``check_reasons``: a variant and the first switches' states, with every state of the others.

    (combinations, controls, greyed, disagreements, the first disagreement)
    """
    name, first_states = share
    base_payloads, base_flags = choices_from_config(PlotConfig())
    base_flags["ttm"] = name == _TTM_VARIANT
    base_flags["own-revenue"] = name == _OWN_REVENUE_VARIANT
    base_flags["listed"] = name == _LISTED_VARIANT
    base_flags["stocks"] = name == _STOCKS_VARIANT
    payloads = {**base_payloads, **_reason_variants(base_payloads)[name]}
    keys = [key for key in (*base_payloads, *base_flags) if key not in ALL_TICKS]
    combinations = disagreements = greyed_seen = 0
    first_disagreement = None
    for states in itertools.product((False, True), repeat=len(_SWITCHES) - len(first_states)):
        flags = {**base_flags, **dict(zip(_SWITCHES, (*first_states, *states)))}
        if (flags["relative"] and (flags.get("per-capita") or flags["constant"])) or (flags["cpi"] and flags["population"]):
            continue
        if flags["own-revenue"] and (flags["relative"] or flags["constant"]):
            continue
        # Under the TTM changes, own revenue, the listed companies' value and the share prices, a sixteenth of them: the yield axis's other curves together, interest with debt.
        if (flags["ttm"] or flags["own-revenue"] or flags["listed"] or flags["stocks"]) and (flags["interest"] != flags["debt"] or len({flags[name] for name in ("mortgages", "spreads", "policy", "inflation")}) > 1):
            continue
        idle, nations = idle_choices(payloads, flags), idle_nation_keys(payloads, flags)
        reasons = greyed_reasons(keys, payloads, flags)
        combinations += 1
        for key in keys:
            greyed = greyed_in_window(key, payloads, flags, idle, nations)
            greyed_seen += greyed
            if greyed != bool(reasons.get(key)):
                disagreements += 1
                first_disagreement = first_disagreement or (name, key, greyed, reasons.get(key), {s: flags[s] for s in _SWITCHES})
    return combinations, len(keys), greyed_seen, disagreements, first_disagreement


def check_reasons() -> None:
    """A reason exactly where the window greys, over the switches and fields that grey things: in processes side by side (9.48), half an hour in one."""
    print("-- the reasons against the greying")
    base_payloads, base_flags = choices_from_config(PlotConfig())
    shares = list(itertools.product(_reason_variants(base_payloads), itertools.product((False, True), repeat=_SHARED_SWITCHES)))
    with concurrent.futures.ProcessPoolExecutor(max_workers=_workers()) as pool:
        found = list(pool.map(_reasons_of, shares))
    combinations, greyed_seen, disagreements = (sum(each[i] for each in found) for i in (0, 2, 3))
    first_disagreement = next((each[4] for each in found if each[4]), None)
    check(f"{combinations} combinations, {found[0][1]} controls each ({greyed_seen} greyed): a reason exactly where greyed",
          disagreements == 0, first_disagreement)
    check("greyed_reason agrees with greyed_reasons", greyed_reason("relative", base_payloads, {**base_flags, "debt": False, "interest": False})
          == "it acts on debt, interest, the listed companies' value and the balance of payments, and none is ticked")
    check("the line a greyed control's help gains", greyed_line("“Bond yields” is unticked") == "Greyed because “Bond yields” is unticked.")


def check_all_ticks() -> None:
    """The "All" boxes: a reason exactly where one is greyed."""
    print("-- the \"All\" boxes")
    us = next(nation for nation in NATIONS if nation.key == "us")
    two = {"cdn": True, "us": True}
    cases = {
        "a value, two nations": ({nation_choice(us, by_name("max")): "8"}, two, ""),
        "a blank box": ({}, two, "the Max box is blank"),
        "a text the box refuses": ({nation_choice(us, by_name("max")): "eight"}, two, "the Max box's text is not a value it takes"),
        "one nation": ({nation_choice(us, by_name("max")): "8"}, {"us": True}, "only one nation is ticked"),
        "Top with no right-axis curve": ({nation_choice(us, by_name("top")): "20t"}, {**two, "debt": False, "gdp": False, "interest": False},
                                         "it acts on the right axis's curves, and none of debt, GDP, interest, the listed companies' value and the balance of payments is ticked"),
    }
    for label, (payloads, flags, expected) in cases.items():
        key = next(iter(payloads), nation_choice(us, by_name("max")))
        reason = all_tick_reason(payloads, flags, key)
        check(f"{label}: {expected or 'offered'}", reason == expected and all_tick_offered(payloads, flags, key) == (not expected), reason)


def _workers() -> int:
    """How many processes the long parts are shared among: as many threads as it is given (``PYTHON_CPU_COUNT``, which ``run_checks`` sets, some left to the machine already), else all of the machine's but four."""
    given = os.environ.get("PYTHON_CPU_COUNT", "")
    return max(1, min(10, int(given) if given.isdigit() else (os.cpu_count() or 2) - 4))


def _master_of(share: list[tuple[bool, ...]]) -> tuple[int, int, int, tuple | None]:
    """One share of ``check_master``'s combinations of nations: (combinations, greyed, disagreements, the first disagreement)."""
    base_payloads, base_flags = choices_from_config(PlotConfig())
    boxes = nation_boxes()
    currencies = {name: next(nation.currency for nation in NATIONS if nation.key == key) for name, key in boxes.items()}
    combinations = disagreements = greyed_seen = 0
    first_disagreement = None
    for ticked in share:
        for debt, gdp, interest, relative, fx in itertools.product((False, True), repeat=5):
            flags = {**base_flags, **dict(zip(boxes, ticked)), "debt": debt, "gdp": gdp, "interest": interest, "relative": relative,
                     "fx": fx}
            # The charts drawn: a metal's too, with --fx or without (56.1), its price in the master, and a share index's (batch 57) and a company's (14.0); the default nations' with none.
            drawn = [name for name, on in zip(boxes, ticked) if on] or ["cdn", "us", "uk"]
            rates = fx or any(name in (*COMMODITY_BOXES, *EQUITY_BOXES, *COMPANY_BOXES) for name in drawn)
            two_currencies = len({currencies[name] for name in drawn}) > 1
            # Plan 30.2: "Greyed while fewer than two nations are ticked, while -r has effect, and while no chart draws an amount";
            # batch 54.2: not for the last two while the exchange rates are drawn, which the master is the reference of.
            greyed = len(drawn) < 2 or (not (rates and two_currencies) and ((relative and (debt or interest)) or not (debt or gdp or interest)))
            reason = greyed_reason(MASTER, base_payloads, flags)
            combinations += 1
            greyed_seen += greyed
            # Both go by the same reasons (``frontend.idle_choice_reasons``), 25 ms each: the sets of three, nine in ten of all and more
            # with each commodity, ask the one (2026-12-28).
            if greyed != bool(reason) or (sum(ticked) != 3 and greyed != (MASTER in idle_choices(base_payloads, flags))):
                disagreements += 1
                first_disagreement = first_disagreement or (ticked, debt, gdp, interest, relative, fx, reason)
    return combinations, greyed_seen, disagreements, first_disagreement


def check_master() -> None:
    """The master currency's boxes (batch 30.2): greyed by the plan's three rules, written out again here, each with its reason."""
    print("-- the master currency's boxes")
    base_payloads, base_flags = choices_from_config(PlotConfig())
    boxes = nation_boxes()
    currencies = {name: next(nation.currency for nation in NATIONS if nation.key == key) for name, key in boxes.items()}
    every = some_nations_ticked(boxes)  # one at least: the window keeps one nation ticked
    with concurrent.futures.ProcessPoolExecutor(max_workers=_workers()) as pool:
        found = list(pool.map(_master_of, [every[i::4 * _workers()] for i in range(4 * _workers())]))
    combinations, greyed_seen, disagreements = (sum(each[i] for each in found) for i in range(3))
    first_disagreement = next((each[3] for each in found if each[3]), None)
    check(f"{combinations} combinations of nations and curves ({greyed_seen} greyed): greyed by the plan's rules, a reason exactly there",
          disagreements == 0, first_disagreement)
    # A comparison the master names the currency of (9.55), the nations' charts drawing no amount: the amounts but as a share
    # of GDP or of the nations' total, against a base or as a TTM change; a balance but as a share of GDP; the exchange rates
    # of two currencies with no base. One nation's amounts too.
    combinations = disagreements = greyed_seen = 0
    first_disagreement = None
    # One nation, two in one currency, two in two, all: what the rules go by.
    keys = {key: name for name, key in boxes.items()}
    for some in (("cdn",), ("de", "fr"), ("cdn", "us"), tuple(keys)):
        ticked = tuple(key in some for key in boxes.values())
        two_currencies = len({currencies[keys[key]] for key in some}) > 1
        for measure, against, ttm, unit in itertools.product(("10y", "cpi", "debt", "market", "gap", "gdp", "current", "population", "density", "fx"),
                                                             (None, "base", "base-total"), (False, True), (None, "relative", "per-capita")):
            flags = {**base_flags, **dict(zip(boxes, ticked)), "compare": True, "ttm": ttm}
            flags |= {against: True} if against else {}
            flags |= {f"compare-{unit}": True} if unit else {}
            share_of_gdp = unit == "relative" and measure != "gdp"
            shares = against == "base-total" and unit != "per-capita"  # per person they do not add up: the amounts drawn
            live = (measure in ("debt", "market", "gdp") and not share_of_gdp and against != "base" and not shares and not ttm
                    or measure == "current" and not share_of_gdp or measure == "fx" and against != "base" and two_currencies
                    or "xau" in some)  # a metal's own chart is quoted in the master, whatever is compared (56.1)
            payloads = {**base_payloads, "compare-measure": measure}
            reason = greyed_reason(MASTER, payloads, flags)
            combinations += 1
            greyed_seen += not live
            if live == (MASTER in idle_choices(payloads, flags)) or live == bool(reason):
                disagreements += 1
                first_disagreement = first_disagreement or (ticked, measure, against, ttm, unit, reason)
    check(f"{combinations} comparisons, no amount on the nations' charts ({greyed_seen} greyed): live exactly where the comparison is drawn in the master, or a metal's chart",
          disagreements == 0, first_disagreement)
    # Canada and the U.S. with the amounts drawn, which the master converts: off by default since the factory settings (batch 54.19), the UK on.
    two = {**base_flags, "uk": False, "debt": True, "gdp": True, "interest": True}
    for label, flags, expected in (
        ("one nation", {**two, "us": False}, "only one nation's chart is drawn"),
        ("% of GDP", {**two, "relative": True}, "% of GDP is in effect, and a share of GDP is in no currency"),
        ("no amount", {**two, "debt": False, "gdp": False, "interest": False}, "no chart draws debt, GDP, interest, the listed companies' value, share prices or exchange rates, the amounts it converts and the rates it quotes"),
        ("% of GDP with --fx", {**two, "relative": True, "fx": True}, None),
        ("no amount with --fx", {**two, "debt": False, "gdp": False, "interest": False, "fx": True}, None),
        ("no amount with --fx, one currency", {**two, "cdn": False, "us": False, "germany": True, "france": True, "debt": False, "gdp": False, "interest": False,
                                              "fx": True}, "no chart draws debt, GDP, interest, the listed companies' value, share prices or exchange rates, the amounts it converts and the rates it quotes"),
    ):
        check(f"{label}: {expected or 'offered'}", (greyed_reason(MASTER, base_payloads, flags) or None) == expected,
              greyed_reason(MASTER, base_payloads, flags))
    nations = {nation.key: nation for nation in NATIONS}
    usd = {**base_payloads, MASTER: "USD"}
    ticked = [key for key, nation in nations.items() if master_ticked(usd, nation)]
    # Every box shows the one text, so those of a currency are ticked together: a share index's is its nation's currency (batch 57).
    check("USD ticks the U.S. box and its share index's, no other", ticked == ["us", "equs"], ticked)
    ticked = {nation.shares_of or key for key, nation in nations.items() if master_ticked({MASTER: "EUR"}, nation)}
    check("EUR ticks the euro nations' boxes and their indexes', no other", ticked == {"de", "eu", *EURO_NATION_KEYS}, sorted(ticked))
    check("a mark ticks it too (US$)", master_ticked({MASTER: "us$"}, nations["us"]))
    check("ticking Canada's makes CAD the master, unticking it none", (master_text(nations["cdn"], True), master_text(nations["cdn"], False)) == ("CAD", ""))
    check("its caption names the nation's currency", master_label(nations["uk"]) == "Use GBP as the master currency")
    plain, written = command_line_tokens(base_payloads, two), command_line_tokens(usd, two)
    check("written while it has effect, nothing else changed", [token for token in written if token not in plain] == ["--master:USD"]
          and [token for token in plain if token not in written] == [], written)
    euro = {**base_payloads, MASTER: "EUR"}
    check("left out while its nation is unticked (EUR, Germany unticked)",
          command_line_tokens(euro, two) == plain and MASTER not in drawn_payloads(euro, two), command_line_tokens(euro, two))
    # The address of the page seen live on 9.54, --com:fx --master:CAD, drew against USD: the master was left out of it.
    canadian = {**base_payloads, MASTER: "CAD"}
    for measure, kept in (("fx", True), ("rfx", True), ("debt", True), ("10y", False)):
        compared, flags = {**canadian, "compare-measure": measure}, {**base_flags, "compare": True}
        check(f"--compare:{measure} alone: the master {'kept' if kept else 'left out'}",
              ("--master:CAD" in command_line_tokens(compared, flags)) == kept == (MASTER in drawn_payloads(compared, flags)), command_line_tokens(compared, flags))
    # What the exchange rates compared are quoted against (54.1): the base nation's currency, else a master's a nation drawn
    # is in, else USD, the United States ticked or not (Terry, 2026-12-23: "USD is an exception where it can be used if no
    # base nation and no master currency is selected"); and the amounts' currency likewise.
    for line, wanted in (
        ("--na:ca,gb --com:fx", "USD"), ("--na:ca,gb --com:fx --master:EUR", "USD"), ("--na:ca,gb --com:fx --master:CAD", "CAD"),
        ("--na:ca,gb --com:fx --base:jp --master:CAD", "JPY"), ("--na:ca,gb --com:rfx --master:CAD", "CAD"), ("--na:de,fr --com:fx --master:EUR", "USD"), ("--na:ca --com:fx --master:CAD", "USD"),
        ("--na:ca,gb --com:debt", "USD"), ("--na:ca,gb --com:debt --master:EUR", "USD"), ("--na:ca --com:debt --master:CAD", "CAD"),
        ("--na:ca,gb --com:current --base:jp", "JPY"), ("--na:ca,gb --com:current --base:jp --master:GBP", "GBP"),
    ):
        config = config_from_choices(*sort_tokens(line.split())[:2])
        got = compared_fx_reference(config) if "fx" in line else compared_currency(config)
        check(f"{line}: compared in {wanted}", got == wanted, got)
    alone = {**two, "us": False}
    check("left out while greyed, its text kept", command_line_tokens(usd, alone) == command_line_tokens(base_payloads, alone) and usd[MASTER] == "USD",
          command_line_tokens(usd, alone))


def check_compared_segments() -> None:
    """What the comparison alone gives the segments, their tolerance, the daily values and the projections to act on (54.50), by the rule written out again here: greyed exactly where it draws nothing they act on, a reason there, and the tolerance in the written line exactly where it is live."""
    print("-- the comparison's segments, daily values and projections")
    base_payloads, base_flags = choices_from_config(PlotConfig())
    none_ticked = dict.fromkeys(("debt", "gdp", "interest", "payments", "cpi", "population", "fx", "inflation"), False)
    as_they_are = ("debt", "market", "gdp", "interest", "population", "density", "cpi")  # and the exchange rates, whose base is their reference
    smooth = (*as_they_are, "current", "trade", "inflation")
    combinations = greyed_seen = 0
    wrong: list[tuple] = []
    for measure, against, unit, ttm in itertools.product(
        (*as_they_are, "fx", "rfx", "current", "trade", "inflation", "10y", "10y-2y", "policy", "mortgage", "gap"),
        (None, "de", "xau", "base-total"), (None, "relative", "per-capita"), (False, True),
    ):
        flags = {**base_flags, **none_ticked, "compare": True, "regression": True, "ttm": ttm}
        flags |= {"base-total": True} if against == "base-total" else {"base": True} if against else {}
        flags |= {f"compare-{unit}": True} if unit else {}
        payloads = {**base_payloads, "compare-measure": measure, "regression-tolerance": "3"} | ({"base-nation": against} if against in ("de", "xau") else {})
        share = measure == "population" or (measure in ("debt", "market", "interest") and unit is None) or (measure == "gdp" and unit != "per-capita")
        fitted = not ttm and (measure in ("fx", "rfx") or (measure in as_they_are and against != "de" and not (against == "base-total" and share)))
        live = {"regression": fitted, "regression-tolerance": fitted, "daily": measure in smooth, "projections": measure in smooth}
        idle = idle_choices(payloads, flags)
        written = [token for token in command_line_tokens(payloads, flags) if token.startswith("--reg")]
        for name, acts in live.items():
            combinations += 1
            greyed_seen += not acts
            if (name in idle) == acts or (name in idle) != bool(greyed_reason(name, payloads, flags)):
                wrong.append((measure, against, unit, ttm, name, acts))
        if written != (["--reg:3"] if fitted else ["--regression"]):
            wrong.append((measure, against, unit, ttm, written))
    check(f"{combinations} controls ({greyed_seen} greyed): live exactly where the comparison draws what they act on, the tolerance written there", not wrong, wrong[:3])
    ends = ", and no nation's chart draws debt, GDP, interest, the listed companies' value or the balance of payments"
    said = {}
    for name, measure, more in (("a base", "debt", {"base": True}), ("the total", "gdp", {"base-total": True}), ("a yield", "10y", {}), ("a balance", "trade", {})):
        flags = {**base_flags, **none_ticked, "compare": True, "regression": True, **more}
        said[name] = {greyed_reason(each, {**base_payloads, "compare-measure": measure, "base-nation": "de"}, flags) for each in ("regression", "regression-tolerance")}
    check("why, in the comparison's words", said == {
        "a base": {"no segments are fitted to a comparison against a base nation" + ends}, "the total": {"no segments are fitted to shares of the nations' total" + ends},
        "a yield": {"no segments are fitted to the measure compared" + ends}, "a balance": {"no segments are fitted to the measure compared" + ends}}, said)
    flags = {**base_flags, **none_ticked, "compare": False, "regression": True}
    payloads = {**base_payloads, "compare-measure": "debt", "regression-tolerance": "3"}
    check("the comparison off: greyed as before, the measure kept in its field counting for nothing",
          {"regression", "regression-tolerance", "daily", "projections"} <= idle_choices(payloads, flags))


def check_general_options() -> None:
    """General options on the nations' tabs: what the TTM changes grey (batch 54.17), when "Use End date exchange rates" is live (54.18), and the master currency under both; each by its rule written out again here."""
    print("-- TTM % change and the End date's exchange rates")
    base_payloads, base_flags = choices_from_config(PlotConfig())
    aside = {"min", "max", "top", "bottom", "regression", "regression-tolerance"}
    drawn = {**base_flags, "debt": True, "gdp": True, "regression": True, "yield": True}
    typed = {**base_payloads, "cdn:max": "8", "cdn:top": "5t", "regression-tolerance": "2"}
    for ttm in (False, True):
        flags = {**drawn, "ttm": ttm}
        greyed = aside & set(idle_choices(typed, flags))
        written = [token for token in command_line_tokens(typed, flags) if token.startswith(("--cdn:", "--reg"))]
        check(f"the limits and the segments {'greyed' if ttm else 'live'} with --ttm {'on' if ttm else 'off'}, what is typed kept, "
              f"{'left out of' if ttm else 'in'} the line", greyed == (aside if ttm else set())
              and written == (["--regression"] if ttm else ["--reg:2", "--cdn:max:8", "--cdn:top:5t"]), (greyed, written))
    reason = greyed_reason("top", typed, {**drawn, "ttm": True})
    check("their reason names the box", reason == "“TTM % change” is ticked, and each axis fits the changes drawn on it", reason)
    boxes = nation_boxes()
    names = {key: name for name, key in boxes.items()}
    currency_of = {nation.key: nation.currency for nation in NATIONS}
    # One nation, two in one currency, two in two, none of them in the master: what the rules go by.
    sets = (("cdn",), ("de", "fr"), ("cdn", "us"), ("cdn", "uk"), tuple(names))
    combinations = greyed_seen = 0
    wrong: dict[str, tuple] = {}
    for some in sets:
        ticked = {name: key in some for key, name in names.items()}
        for debt, gdp, payments, relative, ttm, end_rates, master in itertools.product(*[(False, True)] * 6, ("", "USD")):
            flags = {**base_flags, **ticked, "debt": debt, "gdp": gdp, "interest": False, "payments": payments, "relative": relative, "ttm": ttm,
                     "end-rates": end_rates}
            payloads = {**base_payloads, MASTER: master}
            amounts = (debt or gdp or payments) and not (relative and (debt or payments))  # GDP alone is an amount under -r
            # The master converts where two charts or more draw an amount; a per cent in one currency is the same in another.
            # A metal's chart is quoted in the master whatever the others draw (56.1).
            master_live = (len(some) > 1 and amounts and (not ttm or payments or not end_rates)) or "xau" in some
            converted = master == "USD" and "us" in some and len(some) > 1 and amounts  # the other's; unticked, a TTM % change's too
            for name, live in ((MASTER, master_live), ("end-rates", converted)):
                if name == MASTER and master and "us" not in some:
                    continue  # greyed as no chart's currency: ``check_master``'s own cases
                combinations += 1
                greyed_seen += not live
                greyed = name in idle_choices(payloads, flags)
                if greyed == live or greyed != bool(greyed_reason(name, payloads, flags)):
                    wrong.setdefault(name, (some, debt, gdp, payments, relative, ttm, end_rates, master, live))
        # The comparison's amounts and balances, converted where a nation's currency is not the one compared in.
        for measure, against, unit, ttm, master in itertools.product(("10y", "cpi", "debt", "gdp", "current", "fx"), (None, "base", "base-total"),
                                                                    (None, "relative", "per-capita"), (False, True), ("", "CAD")):
            flags = {**base_flags, **ticked, "compare": True, "ttm": ttm, "end-rates": False}
            flags |= {against: True} if against else {}
            flags |= {f"compare-{unit}": True} if unit else {}
            payloads = {**base_payloads, "compare-measure": measure, "base-nation": "de", MASTER: master}
            currencies = {currency_of[key] for key in some} | ({"EUR"} if against == "base" else set())
            compared_in = "CAD" if master and "cdn" in some else "EUR" if against == "base" else "USD"
            live = (measure in ("debt", "gdp", "current") and not (unit == "relative" and measure != "gdp")
                    and not (against == "base-total" and measure != "current" and unit != "per-capita") and currencies != {compared_in})
            combinations += 1
            greyed_seen += not live
            greyed = "end-rates" in idle_choices(payloads, flags)
            if greyed == live or greyed != bool(greyed_reason("end-rates", payloads, flags)):
                wrong.setdefault("compared", (some, measure, against, unit, ttm, master, live))
    check(f"{combinations} combinations ({greyed_seen} greyed): the End's rates live exactly where an amount is converted, the master under --ttm "
          "where a change is a currency's own", not wrong, wrong)
    # 13.1: euro nations alone, converted among themselves before 1999: the box by the dates typed, as the window and the page grey it.
    alone = {**base_flags, **dict.fromkeys(names.values(), False), names["fr"]: True, names["it"]: True, "compare": True, "base": True, "end-rates": False}
    against = {**base_payloads, "compare-measure": "gdp", "base-nation": "de"}
    dated = {(start, end, ttm): "end-rates" not in idle_choices({**against, "start": start, "end": end}, {**alone, "ttm": ttm})
             for start, end, ttm in (("1980", "", False), ("", "1997-12-31", False), ("1999-06-30", "", True), ("1999-01-01", "", False), ("2010", "", True), ("", "", False), ("19x", "", False))}
    check("euro nations alone against Germany: live from a Start before 1999, or a change's year before it; a date half typed as none",
          list(dated.values()) == [True, True, True, False, False, False, False], dated)
    two = {**base_flags, "uk": False, "debt": True, "ttm": True}
    reason = greyed_reason(MASTER, base_payloads, two)
    check("the master's reason under --ttm", reason
          == "a TTM % change is the same in any currency while every amount is converted at the End date's exchange rate", reason)
    usd = {**base_payloads, MASTER: "USD"}
    check("the master left out of the line while greyed so, back with --no-end-rates", "--master:USD" not in command_line_tokens(usd, two)
          and {"--master:USD", "--no-end-rates"} <= set(command_line_tokens(usd, {**two, "end-rates": False})), command_line_tokens(usd, two))
    check("the End's rates' reason", greyed_reason("end-rates", base_payloads, two) == "no amount drawn is converted to another currency",
          greyed_reason("end-rates", base_payloads, two))


def _fx_of(share: list[tuple[bool, ...]]) -> tuple[int, list[tuple]]:
    """One share of ``check_fx``'s combinations of nations and commodities: (combinations, those astray)."""
    base_payloads, base_flags = choices_from_config(PlotConfig())
    boxes = nation_boxes()
    combinations, wrong = 0, []
    for ticked in share:
        for fx in (False, True):
            flags = {**base_flags, **dict(zip(boxes, ticked)), "fx": fx}
            reasons = greyed_reasons(("fx", *COMMODITY_BOXES, *EQUITY_BOXES, *COMPANY_BOXES, "treat-as-currency", "treat-companies-as-currency"), base_payloads, flags)
            combinations += 1
            # With no comparison and no master: live with two commodities ticked, each on the other's chart, or one and a share index or a company, on
            # theirs (batch 57, 14.0); and so the companies' with two of them, or one and another thing priced.
            goods, shares, firms = (sum(flags[name] for name in names) for names in (COMMODITY_BOXES, EQUITY_BOXES, COMPANY_BOXES))
            greyed = {name for name, own, others in (("treat-as-currency", goods, shares + firms), ("treat-companies-as-currency", firms, shares + goods)) if not (own > 1 or (own and others))}
            if set(reasons) != greyed:
                wrong.append((ticked, fx, reasons))
    return combinations, wrong


def check_fx() -> None:
    """The exchange rates' box and the commodities', never greyed (56.1); "Also treat as currency", greyed exactly where no commodity's curve is there to leave out, with its reason, its tick kept and written; the commodities as bases, the exchange rates' alone."""
    print("-- the exchange rates' box, and the commodities'")
    base_payloads, base_flags = choices_from_config(PlotConfig())
    boxes = nation_boxes()
    every = some_nations_ticked(boxes)
    with concurrent.futures.ProcessPoolExecutor(max_workers=_workers()) as pool:
        found = list(pool.map(_fx_of, [every[i::4 * _workers()] for i in range(4 * _workers())]))
    combinations, wrong = sum(each[0] for each in found), [one for each in found for one in each[1]]
    check(f"{combinations} combinations of nations: the exchange rates' box, the commodities', the share indexes' and the companies' live, each “Also treat as currency” with two of its block ticked or one and another thing priced", not wrong, wrong[:1])
    wrong, live = [], 0
    for gold, silver, us, shares, compare, measure, base, master in itertools.product(*[(False, True)] * 5, ("fx", "rfx", "debt"), ("", "us", "xau"), ("", "USD", "XAU")):
        flags = {**base_flags, "gold": gold, "silver": silver, "us": us, "cdn": True, "uk": False, "shares-ca": shares, "compare": compare, "base": bool(base)}
        payloads = {**base_payloads, "compare-measure": measure, "base-nation": base or "us", MASTER: master}
        # Each metal on the other's chart and on a share index's, but where a master in effect is quoted alone; and each among the rates compared but the reference.
        applied = "" if (master == "USD" and not us) or (master == "XAU" and not gold) else master
        charts = gold and silver and not applied or (gold and silver and applied == "XAU") or (shares and (gold or silver) and not applied)
        reference = {"us": "USD", "xau": "XAU", "": applied or "USD"}[base]
        compared = compare and measure != "debt" and bool({code for code, on in (("XAU", gold), ("XAG", silver)) if on} - {reference})
        reason = greyed_reason("treat-as-currency", payloads, flags)
        live += not reason
        if bool(reason) == bool(charts or compared) or bool(reason) != ("treat-as-currency" in idle_choices(payloads, flags)):
            wrong.append((gold, silver, us, shares, compare, measure, base, master, reason))
    check(f"under a comparison, a base and a master: live in {live} choices, exactly where a commodity's curve would go", not wrong, wrong[:3])
    wrong, live = [], 0
    for nvidia, apple, gold, us, compare, measure, base, master in itertools.product(*[(False, True)] * 5, ("fx", "companies"), ("", "us"), ("", "USD", "NVDA")):
        flags = {**base_flags, "company-nvda": nvidia, "company-aapl": apple, "gold": gold, "us": us, "cdn": True, "uk": False, "compare": compare, "base": bool(base)}
        payloads = {**base_payloads, "compare-measure": measure, "base-nation": base or "us", MASTER: master}
        # The companies' box (14.0) by the same rule: on the other company's chart and on gold's.
        applied = "" if (master == "USD" and not us) or (master == "NVDA" and not nvidia) else master
        charts = (nvidia and apple and applied in ("", "NVDA")) or (gold and (nvidia or apple) and not applied)
        reference = {"us": "USD", "": applied or "USD"}[base]
        compared = compare and measure == "fx" and bool({code for code, on in (("NVDA", nvidia), ("AAPL", apple)) if on} - {reference})
        reason = greyed_reason("treat-companies-as-currency", payloads, flags)
        live += not reason
        if bool(reason) == bool(charts or compared) or bool(reason) != ("treat-companies-as-currency" in idle_choices(payloads, flags)):
            wrong.append((nvidia, apple, gold, us, compare, measure, base, master, reason))
    check(f"the companies' box, by the same rule: live in {live} choices, exactly where a company's curve would go", not wrong, wrong[:3])
    one = {**base_flags, "gold": True, "treat-as-currency": True}
    check("its reasons", greyed_reason("treat-as-currency", base_payloads, base_flags) == "no commodity is ticked"
          and greyed_reason("treat-as-currency", base_payloads, one).startswith("it acts on the charts of another commodity, of a share index and of a company"), greyed_reason("treat-as-currency", base_payloads, one))
    written = command_line_tokens(base_payloads, one)
    check("greyed, its tick kept and written; the commodities by name, after the nations", written == ["--nations:ca,us,gb", "--commodities:gold", "--treat-as-currency"], written)
    check("unticked, its default since 11.3, not written", not base_flags["treat-as-currency"] and command_line_tokens(base_payloads, {**one, "treat-as-currency": False}) == ["--nations:ca,us,gb", "--commodities:gold"])
    check("the last box left cannot be unticked, a commodity's or a nation's", none_drawn(dict.fromkeys(boxes, False))
          and not none_drawn({**dict.fromkeys(boxes, False), "gold": True}) and not none_drawn({**dict.fromkeys(boxes, False), "cdn": True}))
    base = {**base_flags, "compare": True, "base": True}
    debt = {**base_payloads, "compare-measure": "debt"}
    check("as a base, live while the exchange rates or the commodities' prices are compared alone", list(base_items_idle_reasons(debt, base)) == list(COMMODITY_KEYS)
          and all(base_items_idle_reasons({**base_payloads, "compare-measure": measure}, base) == {} for measure in ("fx", "rfx", "commodities", "rcommodities")))
    reasons = [greyed_reason("base-commodities", payloads, flags) for payloads, flags in ((debt, {**base, "base": False}), (debt, base), ({**debt, "compare-measure": "fx"}, base))]
    check("their block's ⓘ says why they are greyed, by the base's box or by the measure", reasons[0] == "“Base nation” is unticked" and "a base of the exchange rates and of the commodities' prices alone" in reasons[1]
          and reasons[2] == "", reasons)
    rows = {block: [value for _caption, row in choice_rows(by_name("base-nation"), "", block=block) for value, _box in row] for block in ("base", "base-commodities", None)}
    check("the base's boxes in two blocks, one list", rows["base-commodities"] == list(COMMODITY_KEYS) and not set(COMMODITY_KEYS) & set(rows["base"])
          and rows[None] == rows["base"] + rows["base-commodities"], rows)
    blocks = [key for key, _title, _members in control_blocks()]
    check("each block of commodities next after the nations', the share indexes' (batch 57) and the companies' (14.0) after the first", blocks[blocks.index("country") + 1 : blocks.index("country") + 4] == ["commodities", "equities", "companies"] and blocks[blocks.index("base") + 1] == "base-commodities", blocks)
    check("the bases' on the tab Compare alone", block_shown("base-commodities", COMPARE_KEY) and not block_shown("base-commodities", "cdn")
          and all(block_shown(block, tab) for block in ("commodities", "equities", "companies") for tab in (COMPARE_KEY, "cdn", "eqca", "nvda")))


def _a_yield_limit(token: str) -> bool:
    """Whether a written token sets Min or Max: "--max:6", or a nation's "--cdn:max:7"."""
    parts = token.lstrip("-").split(":")
    return parts[0] in ("max", "min") or (len(parts) == 3 and parts[1] in ("max", "min"))


def check_yield_limits() -> None:
    """Min and Max, every chart's and each nation's: written exactly while something is drawn on the yield axis, their texts kept (batch 50.5)."""
    print("-- Min and Max in the written line")
    base_payloads, base_flags = choices_from_config(PlotConfig())
    shown = [nation for nation in NATIONS if nation.shown_by_default]
    payloads = {**base_payloads, "max": "6", "min": "1"}
    payloads |= {nation_choice(nation, by_name(name)): text for nation in shown for name, text in (("max", "7"), ("min", "2"))}
    switches = ("yield", "policy", "inflation", "mortgages", "spreads")
    combinations = disagreements = greyed_seen = 0
    first_disagreement = None
    for states in itertools.product((False, True), repeat=len(switches)):
        flags = {**base_flags, **dict(zip(switches, states))}
        greyed = "max" in idle_choices(payloads, flags) and "min" in idle_choices(payloads, flags)
        written = [token for token in command_line_tokens(payloads, flags) if _a_yield_limit(token)]
        combinations += 1
        greyed_seen += greyed
        if greyed != (not any(states)) or bool(written) == greyed:
            disagreements += 1
            first_disagreement = first_disagreement or (dict(zip(switches, states)), greyed, written)
    check(f"{combinations} combinations of the yield axis's curves ({greyed_seen} greyed): Min and Max written exactly where not greyed",
          disagreements == 0, first_disagreement)
    nothing = {**base_flags, **dict.fromkeys(switches, False)}
    check("greyed: the shared and each nation's left out, their texts kept",
          not any(_a_yield_limit(token) for token in command_line_tokens(payloads, nothing))
          and payloads["max"] == "6", command_line_tokens(payloads, nothing))


def main() -> int:
    check_texts()
    check_topics()
    check_nation_sections()
    check_reasons()
    check_all_ticks()
    check_master()
    check_general_options()
    check_compared_segments()
    check_fx()
    check_yield_limits()
    failed = results.count(False)
    print(f"\n{len(results) - failed} of {len(results)} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

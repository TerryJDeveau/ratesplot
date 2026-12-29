"""Each government's own revenue, what debt and interest are drawn as a percentage of under "As % of own revenue" (--own-revenue, batch 58.1).

Terry, 2026-12-28: "debt and interest as % of each level's own revenue". Under As
% of GDP every level's debt is divided by the one GDP of the nation; here each
level's by what its own government took in over the same twelve months, and the
aggregate's by general government's. U.S. federal debt was 121 % of GDP in 2026
Q2, and 6.4 times the federal government's receipts.

**Revenue** is everything a government receives: taxes, contributions, sales,
property income, and what other governments pay it, as each source publishes it.
So the levels' revenues add up to more than general government's, in which such
payments cancel out, except the level that is two together ("n", non-federal):
what its two pay each other is taken out of it.

Drawn from its data files alone (``ratesplot/data/revenue/``, a file for each
nation and level, trailing twelve months in the nation's currency, dated by the
last day of the twelve): no drawing asks a source for it. The daily job writes
them (``tools/bake_archives.py --only revenue``), from the sources
``revenue_sources`` names.
"""

from __future__ import annotations

import pandas as pd

from .baked import read_series
from .config import COMPONENT_LETTERS, DATE_COLUMN, GENERAL_LEVEL, CountryMetadata, PlotConfig, component_column, nation_by_key, revenue_column

REVENUE_BAKED_SOURCE = "revenue"
# Whose revenue a nation's aggregate curves are divided by, where they are not general government's: South Africa's debt and
# interest are the national government's, and Mexico's interest is the federal government's (``config.COMPARE_IN_PART``); and
# China's interest before 2018, of the general budgets of every level, is general government's, where South Korea's is the centre's.
_AGGREGATES_OF_A_LEVEL = {("za", "debt"): "f", ("za", "interest"): "f", ("mx", "interest"): "f", ("cn", "central_interest"): GENERAL_LEVEL}
# Those that are of no government with a revenue of its own here: Mexico's public sector's, state companies in it.
_WITHOUT_REVENUE = {("mx", "second_debt")}


def revenue_code(key: str, letter: str) -> str:
    """The name of the file of nation ``key``'s revenue at ``letter``, a level of ``COMPONENT_LETTERS`` or general government ("us_f", "us_all")."""
    return f"{key}_{letter}"


def levels_of(metadata: CountryMetadata) -> dict[str, str]:
    """Each column of ``metadata``'s chart that has a government behind it, debt's and interest's, with whose revenue it is divided by: a level's letter, or ``GENERAL_LEVEL``."""
    named = {
        "debt": metadata.debt_column, "federal_debt": metadata.federal_debt_column, "net_debt": metadata.net_debt_column,
        "market_debt": metadata.market_debt_column, "second_debt": metadata.second_debt_column,
        "interest": metadata.interest_column, "central_interest": metadata.central_interest_column,
    }
    alone = {"federal_debt": "f", "central_interest": "f"}
    levels = {
        column: _AGGREGATES_OF_A_LEVEL.get((metadata.key, name), alone.get(name, GENERAL_LEVEL))
        for name, column in named.items() if column and (metadata.key, name) not in _WITHOUT_REVENUE
    }
    return levels | {component_column(kind, letter): letter for kind in ("debt", "interest") for letter in COMPONENT_LETTERS}


def _letters_needed(key: str, config: PlotConfig) -> list[str]:
    """The levels whose revenue nation ``key``'s chart divides by: general government's, and those chosen, else central government's, which some aggregates are of."""
    nation = nation_by_key(key)
    chosen = nation.view("components", config.components)
    # General government's beside the levels chosen: the U.S. frame holds its aggregate debt too.
    return list(dict.fromkeys([GENERAL_LEVEL, *(chosen or ("f",))]))


def fetch_own_revenue(key: str, config: PlotConfig) -> pd.DataFrame | None:
    """Nation ``key``'s revenue over twelve months, a column for each level its chart needs (``revenue_column``), date-indexed; None where the chart is not drawn as a percentage of it.

    A level with no file is left out: its curve then has nothing to be divided by, and ``measures`` leaves it blank and says so.
    """
    if not config.own_revenue or not (config.include_debt or config.include_interest):
        return None
    columns = {}
    for letter in _letters_needed(key, config):
        values = read_series(REVENUE_BAKED_SOURCE, revenue_code(key, letter))
        if values is not None:
            columns[revenue_column(letter)] = values.dropna()
    if not columns:
        return None
    return pd.concat(columns, axis=1).sort_index().rename_axis(DATE_COLUMN)


def _letters_drawn(key: str, config: PlotConfig) -> list[str]:
    """The levels whose revenue the curves of nation ``key``'s chart are divided by: those chosen, else the aggregates' own."""
    chosen = nation_by_key(key).view("components", config.components)
    kinds = (kind for kind, drawn in (("debt", config.include_debt), ("interest", config.include_interest)) if drawn)
    return list(chosen) or list(dict.fromkeys(_AGGREGATES_OF_A_LEVEL.get((key, kind), GENERAL_LEVEL) for kind in kinds))


def revenue_earliest(key: str, config: PlotConfig) -> dict[str, pd.Timestamp]:
    """The first figure of each revenue nation ``key``'s curves are divided by, for the coverage warning (``plotting.inputs_earliest``): a level's by its name."""
    frame = fetch_own_revenue(key, config)
    if frame is None:
        return {}
    names = dict(nation_by_key(key).level_boxes)
    return {
        f"Government revenue{'' if letter == GENERAL_LEVEL else ', ' + names.get(letter, 'National')} (--own-revenue)": frame[revenue_column(letter)].first_valid_index()
        for letter in _letters_drawn(key, config) if revenue_column(letter) in frame.columns
    }

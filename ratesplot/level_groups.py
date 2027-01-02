"""Prices at or below zero drawn at a group's average, a level line (56.10; Terry, 2027-01-02).

A log axis shows nothing at or below zero, and gas in Alberta has sold there for days at a time. Terry's rule:
"If negative days occur, group them into larger groups so the average is above $1 and there are at least as many
positive days in the average as negative ones. It doesn't have to be weekly or monthly, but a straight line for
the days used to form that average." And on the floor: "I prefer the Candian $1 quote floor to give shorter groups."

So prices that stand one after another at or below zero are drawn at the average of the fewest consecutive ones that
hold them all, whose average is above the floor and among which at least as many are above zero as not, a zero
counting with the negatives. What the rule leaves open is settled so:

* Of several groups equally short, the one that reaches least far forward, so that a price still to come seldom
  changes one drawn already. It can: a high price next month may give a shorter group than last month's neighbours
  did.
* Groups that touch or overlap are one, whose average must keep the rule too: where it doesn't, the two having
  shared the price that lifted them, the whole is widened again by the same rule.
* Where no group keeps it, however many are taken, nothing is grouped, and what is not above zero is left out, as
  WTI's of 2020-04-20 is (``commodities.left_out``).

The periods may be days, weeks or months: they are taken in turn, whatever lies between their dates.
"""
from __future__ import annotations

import pandas as pd


def _keeps_the_rule(prices: pd.Series, floor: float) -> bool:
    """Whether ``prices`` may stand at their average: above ``floor``, at least as many of them above zero as not."""
    above = int((prices > 0).sum())
    return above >= len(prices) - above and float(prices.mean()) > floor


def _widened(values: pd.Series, first: int, last: int, floor: float) -> tuple[int, int] | None:
    """The places of the first and last of the fewest consecutive ``values`` that hold those from ``first`` to ``last`` and keep the rule, of several the one that ends soonest; None where there are none."""
    for size in range(last - first + 1, len(values) + 1):
        for begins in range(max(0, last - size + 1), min(first, len(values) - size) + 1):  # the earliest first: it ends soonest
            if _keeps_the_rule(values.iloc[begins:begins + size], floor):
                return begins, begins + size - 1
    return None


def _together(spans: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """``spans`` of places in order, those that touch or overlap made one."""
    joined: list[tuple[int, int]] = []
    for first, last in sorted(spans):
        if joined and first <= joined[-1][1] + 1:
            joined[-1] = joined[-1][0], max(joined[-1][1], last)
        else:
            joined.append((first, last))
    return joined


def level_groups(values: pd.Series, floor: float) -> tuple[pd.Series, list[pd.Series]]:
    """``values``, prices by date as quoted, oldest first and none missing, with those at or below zero and the ones grouped with them each at its group's average; and the groups, each the prices it was made of. ``floor`` is in the same unit."""
    spans = _together([(place, place) for place, price in enumerate(values) if price <= 0])
    while spans:
        wider = [_widened(values, first, last, floor) for first, last in spans]
        if None in wider:
            return values, []
        if (joined := _together(wider)) == spans:
            break
        spans = joined
    level, groups = values.astype(float), []
    for first, last in spans:
        groups.append(values.iloc[first:last + 1])
        level.iloc[first:last + 1] = float(groups[-1].mean())
    return level, groups

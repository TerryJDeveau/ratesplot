"""Brazil's Treasury's file of bond rates (batch 14.3): how it is asked for, and a yield of each term read from it. Brazil's own readers, over it, are ``br_data``'s.

One text file (``config.TESOURO_RATES_URL``), a row for each bond on offer to
small investors on each day since 2004-12-31, **the newest day first**: its
kind, its maturity, the day, the rate at which one buys it and, a little
higher, the one at which one sells it back, and three prices; ";" between them,
a comma for the decimals, day/month/year, Latin-1. 14.8 MB whole; a day's rows
some 4 kB (measured 2026-12-25).

* A bond's yield is **the middle of its two rates** (0.12 point apart since
  2017), percent a year, compounded once a year over 252 business days: 0.06
  point from the Treasury's own auctions of the same bond that day on average.
  A rate of 0, or 0.06, is none (``NO_RATE_TO``).
* A term's yield is, each day, that of the bond of its kind whose maturity is
  nearest the term, within the term's limits (``TERMS``); a day with none has no
  yield. So the bond behind a term changes, the 10-year's every other year.
* ⚠ No guard against jumps: 12.96 to 15.48 % on 2026-10-26, like the file's
  other large moves, was the market's.

⚑ **No drawing asks the Treasury** (10.26; Terry's yes, 2026-12-26): it answered in
0.8, 12, 15 and 33 s on 2026-12-25, for a file that changes once a day. The
daily job asks it, for the file's first bytes alone (``FIRST_BYTES``, some 15 days),
one request for every term, and bakes them (``bake.bake_tesouro_history``); a
drawing reads the bake, or the newest the job has made, on GitHub
(``treasury_yield``).

Under the Open Database License (``config``, beside the address).
"""
from __future__ import annotations

import io
from dataclasses import dataclass

import pandas as pd

from .baked import newest_bake
from .config import DATE_COLUMN, TESOURO_RATES_URL
from .http import PUBLISHED_BAKE_OF, br_get

# The baked files, ``ratesplot/data/tesouro/CODE.csv``, a term's yield by the code of ``TERMS``.
TESOURO_BAKED_SOURCE = "tesouro"
_FIXED, _FIXED_COUPONS, _REAL_COUPONS = "Tesouro Prefixado", "Tesouro Prefixado com Juros Semestrais", "Tesouro IPCA+ com Juros Semestrais"


@dataclass(frozen=True)
class Term:
    """Which bond a term's yield is of: the kind's name in the file, and the years left wanted, least and most."""

    code: str  # its baked file's
    kind: str
    years: float
    least: float
    most: float
    drawn_from: pd.Timestamp | None = None  # the first day with a bond long enough to be named by the term; None: the file's


# By chart column. The bills (LTN) pay no coupon, the bonds (NTN-F, and the real NTN-B, over the IPCA) one each half-year.
# The 10-year from the first day of a bond of 10 years; those before it had 7.2 years left at most.
TERMS = {
    "1-Year": Term("LTN.1Y", _FIXED, 1, 0.5, 1.6),
    "2-Year": Term("LTN.2Y", _FIXED, 2, 1.5, 2.6),
    "5-Year": Term("NTNF.5Y", _FIXED_COUPONS, 5, 3, 7),
    "10-Year": Term("NTNF.10Y", _FIXED_COUPONS, 10, 6.8, 11, pd.Timestamp("2007-01-17")),
    "5-Year Real": Term("NTNB.R5", _REAL_COUPONS, 5, 3, 7.5),
    "10-Year Real": Term("NTNB.R10", _REAL_COUPONS, 10, 6.5, 14),
    "20-Year Real": Term("NTNB.R20", _REAL_COUPONS, 20, 16, 25),
    "30-Year Real": Term("NTNB.R30", _REAL_COUPONS, 30, 25, 41),
}
# A bond's rates left out: at or under this, in percent, there is none.
NO_RATE_TO = 0.06
# The bond with coupons due 2021-01-01 had no rate on 14 days of its first six weeks: read from the day it has one for good.
_LATE_BOND = (_FIXED_COUPONS, pd.Timestamp("2021-01-01"), pd.Timestamp("2010-03-05"))
_DAYS_A_YEAR = 365.25
_RATE_DECIMALS = 4

# How much of the file the bake asks for: its first bytes, and more by the day where it is further behind; and how far
# before its last day the days read begin.
FIRST_BYTES = 65_536
_BYTES_A_DAY = 5_000
TESOURO_RECENT = pd.DateOffset(days=5)
_COLUMNS = ("Tipo Titulo", "Data Vencimento", "Data Base", "Taxa Compra Manha", "Taxa Venda Manha")


def parse_rates(content: bytes, *, cut: bool = False) -> pd.DataFrame:
    """Return the file's rows as ``kind``, ``due``, ``day`` and ``rate``, the middle of the two rates, those without one left out.

    ``cut``: the content is the file's first bytes, so its last line, which
    may be broken off, and its oldest day, which may lack bonds, are left
    out. An answer that doesn't begin with the file's own headings, or holds
    no day, raises.
    """
    if cut:
        content = content[: content.rfind(b"\n") + 1]
    if not content.startswith(";".join(_COLUMNS).encode("latin-1")):
        raise ValueError("Brazil's Treasury gave no file of rates")
    rows = pd.read_csv(io.BytesIO(content), sep=";", decimal=",", thousands=".", encoding="latin-1", usecols=list(_COLUMNS))
    rows = rows[list(_COLUMNS)].set_axis(["kind", "due", "day", "buying", "selling"], axis=1)
    for column in ("due", "day"):
        rows[column] = pd.to_datetime(rows[column], format="%d/%m/%Y")
    if cut:
        rows = rows.loc[rows["day"] > rows["day"].min()]
    if rows.empty:
        raise ValueError("Brazil's Treasury gave no whole day of rates")
    rows = rows.loc[(rows["buying"] > NO_RATE_TO) & (rows["selling"] > NO_RATE_TO)]
    kind, due, begins = _LATE_BOND
    rows = rows.loc[~((rows["kind"] == kind) & (rows["due"] == due) & (rows["day"] < begins))]
    rate = ((rows["buying"] + rows["selling"]) / 2).round(_RATE_DECIMALS)
    return rows[["kind", "due", "day"]].assign(rate=rate)


def term_yield(column: str, rates: pd.DataFrame) -> pd.Series:
    """The yield of term ``column`` on each day of ``rates`` (``parse_rates``) with a bond of its kind within its limits: that nearest it, of two as near the sooner due."""
    term = TERMS[column]
    bonds = rates.loc[rates["kind"] == term.kind]
    # In days, not years: of two bonds as near, 182.5 days either side of two years, a quotient's last digit would choose.
    left = (bonds["due"] - bonds["day"]).dt.days
    bonds = bonds.assign(off=(left - term.years * _DAYS_A_YEAR).abs()).loc[left.between(term.least * _DAYS_A_YEAR, term.most * _DAYS_A_YEAR)]
    nearest = bonds.sort_values(["day", "off", "due"]).drop_duplicates("day").set_index("day")["rate"]
    return nearest.loc[term.drawn_from :].rename(term.code).rename_axis(DATE_COLUMN)


def rates_download(start: pd.Timestamp | None = None) -> pd.DataFrame:
    """Ask Brazil's Treasury for its rates from ``start`` or before it: the file's first bytes, more if they don't reach it; the whole file without ``start``."""
    if start is None:
        return parse_rates(br_get(TESOURO_RATES_URL).content)
    size = max(FIRST_BYTES, (pd.Timestamp.today().normalize() - start).days * _BYTES_A_DAY)
    while True:
        content = br_get(TESOURO_RATES_URL, first_bytes=size).content
        cut = len(content) == size  # else the whole file, shorter than what was asked for
        rates = parse_rates(content, cut=cut)
        if not cut or rates["day"].min() <= start:
            return rates
        size *= 3


def treasury_yield(column: str) -> pd.Series:
    """Return the yield of term ``column``, daily, as baked: never asked of the Treasury, whatever is missing (raises where nothing is baked).

    The days since the bake of this copy of the program are the daily job's,
    read from GitHub (``baked.newest_bake``). The file is written before the
    market opens (that of 2026-12-25 at 07:26 in Brasília), so a day's rates are
    in it the next morning at the soonest, and those of the day after the
    bake's last two days after it.
    """
    code = TERMS[column].code
    values = newest_bake(TESOURO_BAKED_SOURCE, code, f"Brazil's Treasury {code}", PUBLISHED_BAKE_OF.format(what="Brazil's bond yields"),
                         newer_after=pd.DateOffset(days=2))
    if values is None or values.dropna().empty:
        raise ValueError("not in the program's history, and Brazil's Treasury is not asked")
    return values.dropna()

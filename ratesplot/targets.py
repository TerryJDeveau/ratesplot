"""The central banks' inflation targets, and the made-up real rates: "N-year less target" (batch 51.4 (b)) and "less later inflation" (51.6).

Terry, 2026-12-09 (decision 206, "Yes, the target"), after a test of three made-up real rates against the market's
real yields where both exist (the U.S., the UK, Canada and Germany, monthly, 2003 to 2026-09): the nominal yield of
a term less (1) the 12-month rise in consumer prices was 1.20 points from the market's real yield on average, less
(2) the average yearly rise over as many past years as the term 0.68, and less (3) the central bank's inflation
target 0.61 (0.41 without the UK, whose index-linked gilts pay on the retail prices index, about a point above the
CPI). So where a nation has a nominal term of 5 to 30 years but no market real yield of it (``config.Nation``'s
``yield_terms``, the codes ``config.LESS_TARGET_TERMS``), its chart may draw "10-Year Yield Less Target": the nominal
yield less the target its central bank had in force that day. It is the nominal line moved down by the target, with
no movement of its own, and never the market's r10.

Each bank's own target from the day it took effect, read from the bank's own statement on 2026-12-09 (its address
beside it); a range at its midpoint; nothing before a nation's first target. The U.S. and the UK draw no yield less the
target, having a market real yield at every nominal term they have; their targets in force today are here for the
second made-up real rate.

That one (batch 51.6, Terry the same day, decision 209: "Yes, build it") is the nominal yield less the inflation of its
own term's years to come, as measured since (``later_inflation``), the years not yet over taken at today's target: the
codes ``config.LESS_LATER_TERMS``, for every nation and each nominal term of 5 to 30 years it has.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from functools import partial

import numpy as np
import pandas as pd

from .config import (
    DATE_COLUMN,
    EURO_NATION_KEYS,
    LESS_LATER_TERMS,
    LESS_TARGET_TERMS,
    MADE_UP_NOMINAL,
    MADE_UP_TERMS,
    YIELD_TERMS,
    PlotConfig,
    nation_by_key,
    yield_label,
)
from .de_data import YIELD_HISTORY_ATTR
from .later_inflation import first_to_come, yearly_rise_after
from .prices import consumer_prices

# On a nation's yields with a yield less later inflation (batch 51.6): the target its years to come are taken at, and
# each such column's first day whose term is not yet over, ``("2%", {"10-Year Yield Less Later Inflation": 2016-11-01})``.
YEARS_TO_COME_ATTR = "years_to_come"


@dataclass(frozen=True)
class InflationTarget:
    """A central bank's inflation target through time, as its own statements set it."""

    bank: str  # in messages and the help: "the Bank of Canada"
    # (date, target in percent): joined by straight lines between them, held after the last, none before the first.
    knots: tuple[tuple[str, float], ...]
    sources: tuple[str, ...]  # the bank's own statements, read 2026-12-09 (the Bank of Korea's and two others', 2026-12-24)

    @property
    def start(self) -> pd.Timestamp:
        """The day its first target took effect."""
        return pd.Timestamp(self.knots[0][0])


# Bank of Canada Review, March 1991, "Targets for reducing inflation": on 26 February 1991 the Governor and the
# Minister of Finance set out targets for the 12-month rise in the CPI of 3% by the end of 1992, 2 1/2% by the middle
# of 1994 and 2% by the end of 1995, each "the midpoint of a target band of plus or minus one percentage point", with
# "no explicit target" for 1991 itself. The path is the one the Bank's own chart drew (its Chart I; Terry, 2026-12-09):
# the band's midpoint, straight between the targets' dates, and before the first the band it drew for the interim from
# December 1990, about 4.8 on the day of the announcement and 3.8, its "interim guidepost", in December 1991. These two
# are read off the scanned chart, good to about 0.1 (the three targets read off it the same way: 3.02, 2.50, 1.98), and
# leave out the effect of the GST of January 1991, as the Bank's interim band does. In December 1993 the range of 1 to
# 3% was set from the end of 1995 (extended in 1998); its 2% midpoint renewed in 2001 and each five years since, most
# recently to 2031.
BANK_OF_CANADA = InflationTarget(
    "the Bank of Canada",
    (("1991-02-26", 4.8), ("1991-12-31", 3.8), ("1992-12-31", 3.0), ("1994-06-30", 2.5), ("1995-12-31", 2.0)),
    (
        "https://www.bankofcanada.ca/wp-content/uploads/2011/12/bocreview-mar1991.pdf",
        "https://www.bankofcanada.ca/1998/02/inflation-control-targets-extended/",
        "https://www.bankofcanada.ca/core-functions/monetary-policy/agreement-inflation-control-target/",
    ),
)
# The ECB's definition of price stability of 13 October 1998, "a year-on-year increase in the HICP for the euro area
# of below 2%", drawn as 2 from 1 January 1999, when its single monetary policy began; "close to 2%" from 8 May 2003;
# a symmetric 2% target from 8 July 2021. Nothing before 1999: the Bundesbank's price norm was no inflation target,
# and the Banco de España's own target of 1995 to 1998 is left out (decision 206's calls).
EUROPEAN_CENTRAL_BANK = InflationTarget(
    "the European Central Bank",
    (("1999-01-01", 2.0),),
    (
        "https://www.ecb.europa.eu/press/pr/date/1998/html/pr981013_1.en.html",
        "https://www.ecb.europa.eu/ecb/history-arts-culture/history/emu/html/index.en.html",
        "https://www.ecb.europa.eu/press/pr/date/2003/html/pr030508_2.en.html",
        "https://www.ecb.europa.eu/press/pr/date/2021/html/ecb.pr210708~dc78cc4b0d.en.html",
    ),
)
# The Bank of Japan's "price stability target" of 2% in the CPI's year-on-year rise, set in January 2013 (the
# framework released 22 January 2013); its page names nothing before it.
BANK_OF_JAPAN = InflationTarget(
    "the Bank of Japan",
    (("2013-01-22", 2.0),),
    ("https://www.boj.or.jp/en/mopo/outline/target.htm",),
)
# The Reserve Bank of Australia's 2 to 3%, at its midpoint (the Board aims for the midpoint: Statement on the Conduct of
# Monetary Policy, 10 July 2025), from Governor Fraser's speech of 31 March 1993, the first of the Bank's statements of
# 2 to 3% (the Bank dates its target to "the early 1990s" and counts it from 1993; the first Statement with the
# Treasurer, 14 August 1996).
RESERVE_BANK_OF_AUSTRALIA = InflationTarget(
    "the Reserve Bank of Australia",
    (("1993-03-31", 2.5),),
    (
        "https://www.rba.gov.au/speeches/1993/sp-gov-310393.html",
        "https://www.rba.gov.au/education/resources/explainers/australias-inflation-target.html",
        "https://www.rba.gov.au/monetary-policy/framework/stmt-conduct-mp-9-2025-07-10.html",
    ),
)
# The Federal Reserve's longer-run goal of 2 percent, first stated on 25 January 2012 and reaffirmed since, the latest on
# 27 January 2026: "as measured by the annual change in the price index for personal consumption expenditures",
# an index other than the CPI drawn here, which has risen a little faster; taken as it stands (decision 209's calls).
# Read for the years to come alone: no U.S. yield less the target is drawn.
FEDERAL_RESERVE = InflationTarget(
    "the Federal Reserve",
    (("2012-01-25", 2.0),),
    (
        "https://www.federalreserve.gov/newsevents/pressreleases/monetary20120125c.htm",
        "https://www.federalreserve.gov/monetarypolicy/files/FOMC_LongerRunGoals.pdf",
    ),
)
# The Bank of England's 2% on the CPI, in force today, from the remit of 10 December 2003 ("the New Inflation Target").
# The targets before it, from 1992, were on the retail prices index and are left out: this one is read for the years to
# come alone, as the Federal Reserve's is.
BANK_OF_ENGLAND = InflationTarget(
    "the Bank of England",
    (("2003-12-10", 2.0),),
    (
        "https://www.bankofengland.co.uk/monetary-policy/inflation",
        "https://www.bankofengland.co.uk/letter/2003/chancellor-letter-101203",
    ),
)
# Norges Bank's: "annual consumer price inflation of approximately 2.5 per cent over time", from the mandate of 29 March
# 2001; "close to 2 per cent over time" from the Regulation on Monetary Policy in force from 2 March 2018 (Norges Bank
# Papers 3/2024, its monetary policy handbook, and its strategy page, read 2026-12-15). A step: 2.5 to the day before,
# 2 from that day (decision 215 (6)).
NORGES_BANK = InflationTarget(
    "Norges Bank",
    (("2001-03-29", 2.5), ("2018-03-01", 2.5), ("2018-03-02", 2.0)),
    (
        "https://www.norges-bank.no/en/news-events/publications/Norges-Bank-Papers/2024/Papers-3-2024-monetary-handbook/"
        "web-report-papers-3-2024-monetary-handbook/",
        "https://www.norges-bank.no/en/topics/monetary-policy/monetary-policy-strategy/",
    ),
)
# The Bank of Korea's: 9% (±1) from April 1998, the coming into force of its revised Act, under which its inflation
# targeting began (taken from the month's first day), 3% (±1) for 1999, 2.5% (±1) for 2000, 3% from 2001 (±1; 2.5 to 3.5%
# for 2004 to 2006, at its midpoint; ±0.5 for 2007 to 2009, ±1 to 2012; 2.5 to 3.5% for 2013 to 2015, at its midpoint), 2%
# from 2016. On core prices (without petroleum and unprocessed farm goods) from 2000 to 2006, on the CPI before and
# since. The Bank's own statements for 2004 to 2006, 2010 to 2015 and from 2019; for 1998 to 2003, 2007 to 2009 and 2016
# to 2018 Kim and Park in BIS Papers 31, who cite the Bank's accounts, and Seong and Lee (arXiv 2512.16068), the Bank's
# releases of those years holding them in attachments its robots.txt closes (read 2026-12-24; decision 260). Steps.
BANK_OF_KOREA = InflationTarget(
    "the Bank of Korea",
    (
        ("1998-04-01", 9.0), ("1998-12-31", 9.0), ("1999-01-01", 3.0), ("1999-12-31", 3.0), ("2000-01-01", 2.5), ("2000-12-31", 2.5),
        ("2001-01-01", 3.0), ("2015-12-31", 3.0), ("2016-01-01", 2.0),
    ),
    (
        "https://www.bok.or.kr/eng/main/contents.do?menuNo=400015",
        "https://www.bok.or.kr/eng/bbs/E0000634/view.do?nttId=43046&menuNo=400069",
        "https://www.bis.org/publications/paper-31-monetary-policy-asia-approaches-and-implementation.pdf",
        "https://arxiv.org/pdf/2512.16068",
    ),
)
# The Reserve Bank of India's: 4% (2 to 6%) on the combined consumer price index, set by the government for five years
# from 2016-08-05, and again from 2021-04-01 and from 2026-04-01, to 2031-03-31. The agreement of 2015-02-20 before it
# named under 6% by January 2016 and 4% from 2016-17, not drawn (decision 264: the notified target alone). Read on the
# Bank's own pages by the survey of 2026-12-24.
RESERVE_BANK_OF_INDIA = InflationTarget(
    "the Reserve Bank of India",
    (("2016-08-05", 4.0),),
    (
        "https://www.rbi.org.in/Scripts/AnnualReportPublications.aspx?Id=1176",
        "https://www.rbi.org.in/Scripts/PublicationsView.aspx?id=23171",
        "https://www.rbi.org.in/Scripts/BS_ViewBulletin.aspx?Id=24174",
    ),
)
# Banco de México's: 6.5% for the twelve months to December 2001 and 4.5 to December 2002, announced in October 2000 with
# the "long-term target of 3%", plus or minus one point, for December 2003 and after it, defined in 2002 and in force
# from 2003: on the consumer price index, all items. The yearly aims before 2001 were goals of a programme for the money
# base, "not over 13%" for 1999 and "under 10%" for 2000, and are left out. Each from its year's first day (read
# 2026-12-24). Steps.
BANCO_DE_MEXICO = InflationTarget(
    "Banco de México",
    (("2001-01-01", 6.5), ("2001-12-31", 6.5), ("2002-01-01", 4.5), ("2002-12-31", 4.5), ("2003-01-01", 3.0)),
    (
        "https://www.banxico.org.mx/publications-and-press/banco-de-mexico-working-papers/%7B1683C4CF-EA38-3811-9728-462A03B45E2C%7D.pdf",
        "https://www.banxico.org.mx/publicaciones-y-prensa/articulos-y-otras-publicaciones/%7B8A889C2B-A1B3-E3E2-E88F-1FBAD7281F6D%7D.pdf",
    ),
)
# South Africa's, which the National Treasury sets with the Reserve Bank: 3 to 6% on the average of 2002, announced in the
# budget of February 2000, extended year by year and from November 2003 continuous, at its middle, 4.5, from 2002-01-01; 3%,
# plus or minus one point, from 12 November 2025, "immediately". The 3 to 5% announced in October 2001 for 2004 and 2005 was
# withdrawn a year later, before it applied. On CPIX, consumer prices without mortgage interest, to the end of 2008; on the
# headline index of all urban areas from January 2009. Read in the Treasury's own papers 2026-12-24. Steps.
SOUTH_AFRICA = InflationTarget(
    "the South African Reserve Bank",
    (("2002-01-01", 4.5), ("2025-11-11", 4.5), ("2025-11-12", 3.0)),
    (
        "https://archive.treasury.gov.za/documents/national%20budget/2000/review/Chapter%202.pdf",
        "https://archive.treasury.gov.za/documents/mtbps/2002/mtbps_2002.pdf",
        "https://archive.treasury.gov.za/documents/national%20budget/2004/review/chapter%202.pdf",
        "https://archive.treasury.gov.za/documents/national%20budget/2009/review/chap2.pdf",
        "https://www.treasury.gov.za/comm_media/press/2025/2025111201%20Announcement%20of%20the%20new%20inflation%20target%20for%20South%20Africa.pdf",
    ),
)
def _by_years(first: str, *targets: float) -> tuple[tuple[str, float], ...]:
    """The knots of a target set for each calendar year: ``targets``, the first in force from ``first``, each to its year's last day, the last held on."""
    began = int(first[:4])
    knots = [knot for year, target in enumerate(targets, began) for knot in ((first if year == began else f"{year}-01-01", target), (f"{year}-12-31", target))]
    return tuple(knots[:-1])


# Brazil's, which its National Monetary Council sets for its central bank, on the IPCA, consumer prices: for the rise over
# each calendar year from 1999's, set with the first two on 1999-06-30 and in force from that day; since January 2025 one target
# without an end, for the twelve months to every month. Each from its year's first day, at its middle (2 points either way at
# first, 2.5 in 2003 to 2005, 1.5 since 2017). 2003's is the 4% set on 2002-06-27, in the place of 3.25; the bank aimed at 8.5
# that year, by its letter of 2003-01-21; 2004's the 5.5 set on 2003-06-25, in the place of 3.75. Read on the bank's own page 2026-12-25. Steps.
CENTRAL_BANK_OF_BRAZIL = InflationTarget(
    "the Central Bank of Brazil",
    _by_years("1999-06-30", 8.0, 6.0, 4.0, 3.5, 4.0, 5.5, *(4.5 for _year in range(2005, 2019)), 4.25, 4.0, 3.75, 3.5, 3.25, 3.0),
    ("https://www.bcb.gov.br/controleinflacao/historicometas",),
)
# The Riksbank's: 2% a year, announced in January 1993 and applying from 1 January 1995, on the consumer price index, and since
# September 2017 on the CPIF, the same with its mortgage interest held still. The 1 to 3% around it since then is a band of
# variation, "to illustrate that monetary policy cannot micromanage inflation", not the target (read 2026-12-26).
RIKSBANK = InflationTarget(
    "the Riksbank",
    (("1995-01-01", 2.0),),
    (
        "https://www.riksbank.se/en-gb/monetary-policy/the-inflation-target/",
        "https://www.riksbank.se/en-gb/monetary-policy/the-inflation-target/history-of-the-inflation-target/",
    ),
)
# New Zealand's, which its government agrees with the Reserve Bank: 0 to 2% from the first agreement, signed on 2 March 1990, 0
# to 3% from 10 December 1996, 1 to 3% from 17 September 2002, each at its middle, 1, 1.5 and 2; the middle itself named since
# the agreement of 20 September 2012 ("near the 2 per cent target midpoint"). Read 2026-12-26. Steps.
NEW_ZEALAND = InflationTarget(
    "the Reserve Bank of New Zealand",
    (("1990-03-02", 1.0), ("1996-12-09", 1.0), ("1996-12-10", 1.5), ("2002-09-16", 1.5), ("2002-09-17", 2.0)),
    (
        "https://www.newyorkfed.org/medialibrary/media/research/epr/97v03n3/9708part4.pdf",
        "https://www.rba.gov.au/publications/confs/2018/mcdermott-williams.html",
    ),
)
# Iceland's: 2.5% a year in the national consumer price index, from the government's and the Central Bank's joint declaration of
# 2001-03-27 (the higher limits it allowed to 2003 are not the target). Steps.
ICELAND = InflationTarget(
    "the Central Bank of Iceland",
    (("2001-03-27", 2.5),),
    (
        "https://www.bis.org/speeches/20011124-monetary-policy-economic-growth-and-prosperity.pdf",
        "https://www.bis.org/review/r070223b.pdf",
    ),
)
# Narodowy Bank Polski's: 2.5% a year in consumer prices since 2004; before it a target for each year's
# end, set again in mid-year, is left out. Read 2026-12-27 on the bank's page, in a browser (it answers no program). Steps.
NARODOWY_BANK_POLSKI = InflationTarget(
    "Narodowy Bank Polski",
    (("2004-01-01", 2.5),),
    ("https://nbp.pl/en/monetary-policy/",),
)
# The Czech National Bank's, in consumer prices: a band falling in a straight line from 3 to 5% in January 2002 to 2 to 4% in December
# 2005, drawn at its middle; 3% from 2006, the middle itself; 2% from 2010. Its targets of 1998 to 2001 were of net inflation, another index, and
# are left out. Read 2026-12-27.
CZECH_NATIONAL_BANK = InflationTarget(
    "the Czech National Bank",
    (("2002-01-01", 4.0), ("2005-12-31", 3.0), ("2009-12-31", 3.0), ("2010-01-01", 2.0)),
    ("https://www.cnb.cz/en/monetary-policy/inflation-target/history-of-cnbs-inflation-targets/",),
)
# The Magyar Nemzeti Bank's, in consumer prices: one for each December from 2001 to 2006, joined by straight lines as Canada's are, then
# 3% from 2007 (one point either way since 2015), and 2.5% from 1 January 2028, decided in September 2026. ⚠ The one to come is
# what a yield less later inflation takes the years from 2028 at (``targets_to_come``). Read 2026-12-27.
MAGYAR_NEMZETI_BANK = InflationTarget(
    "the Magyar Nemzeti Bank",
    (("2001-12-31", 7.0), ("2002-12-31", 4.5), ("2003-12-31", 3.5), ("2004-12-31", 3.5), ("2005-12-31", 4.0), ("2006-12-31", 3.5),
     ("2007-01-01", 3.0), ("2027-12-31", 3.0), ("2028-01-01", 2.5)),
    ("https://www.mnb.hu/en/monetary-policy/monetary-policy-framework/inflation-targeting",),
)
# The National Bank of Romania's, in consumer prices: one for each December, joined by straight lines as Canada's
# are, then 2.5% from 2013. Read 2026-12-27 on the bank's page, in a browser (a program gets the page without its table); those of December
# 2005 and 2006 in a search's copy of it, and in the IMF's statement of February 2006 (7.5% for the end of 2005, an objective of 5% then).
NATIONAL_BANK_OF_ROMANIA = InflationTarget(
    "the National Bank of Romania",
    (("2005-12-31", 7.5), ("2006-12-31", 5.0), ("2007-12-31", 4.0), ("2008-12-31", 3.8), ("2009-12-31", 3.5), ("2010-12-31", 3.5), ("2011-12-31", 3.0), ("2012-12-31", 3.0), ("2013-01-01", 2.5)),
    ("https://www.bnr.ro/2512-inflation-targets", "https://www.imf.org/en/News/Articles/2015/09/28/04/52/mcs020606"),
)
# Each nation's central bank, by nation key: Germany and the euro area's other nations the ECB's. Denmark's the ECB's
# too, read for the years to come alone, as the Federal Reserve's is (decision 212): Danmarks Nationalbank sets no
# inflation target but holds the krone to the euro, which is to bring Denmark the ECB's close to 2%, in its own words
# (https://www.nationalbanken.dk/en/what-we-do/stable-prices-monetary-policy-and-the-danish-economy/
# learn-about-inflation-interest-rates-and-the-fixed-exchange-rate-policy, read 2026-12-10); no Danish yield less the
# target is drawn. The European Union's the ECB's as well (Terry, 2026-12-27: "add the 10-year yield less the ECB's 2%
# inflation target", "extend the later inflation line too, like the euro countries"), though it is the euro area's, 21 of
# the 27: its curves' names say so (``Nation.rates_area``). Of the other six, Denmark's bank has no target and the five others
# have their own (the ECB's Convergence Report, June 2026,
# https://www.ecb.europa.eu/press/other-publications/convergence/html/ecb.cr202606~30e75ae1c2.en.html, read 2026-12-27).
TARGETS: dict[str, InflationTarget] = {
    "cdn": BANK_OF_CANADA,
    "us": FEDERAL_RESERVE,
    "uk": BANK_OF_ENGLAND,
    "de": EUROPEAN_CENTRAL_BANK,
    **{key: EUROPEAN_CENTRAL_BANK for key in EURO_NATION_KEYS},
    "jp": BANK_OF_JAPAN,
    "au": RESERVE_BANK_OF_AUSTRALIA,
    "dk": EUROPEAN_CENTRAL_BANK,
    "no": NORGES_BANK,
    "kr": BANK_OF_KOREA,
    "in": RESERVE_BANK_OF_INDIA,
    "mx": BANCO_DE_MEXICO,
    "za": SOUTH_AFRICA,
    "br": CENTRAL_BANK_OF_BRAZIL,
    "se": RIKSBANK,
    "nz": NEW_ZEALAND,
    "is": ICELAND,
    "pl": NARODOWY_BANK_POLSKI,
    "cz": CZECH_NATIONAL_BANK,
    "hu": MAGYAR_NEMZETI_BANK,
    "ro": NATIONAL_BANK_OF_ROMANIA,
    "eu": EUROPEAN_CENTRAL_BANK,
}


def target_on(key: str, dates: pd.DatetimeIndex | pd.Series) -> np.ndarray:
    """Return the target of nation ``key``'s central bank in force on each of ``dates``: NaN before its first, or with none."""
    days = pd.DatetimeIndex(dates)
    values = np.full(len(days), np.nan)
    target = TARGETS.get(key)
    if target is None or not len(days):
        return values
    knot_days = pd.DatetimeIndex([day for day, _value in target.knots]).as_unit("ns").asi8
    at = days.as_unit("ns").asi8
    inside = at >= knot_days[0]
    values[inside] = np.interp(at[inside], knot_days, [value for _day, value in target.knots])
    return values


def target_today(key: str) -> float:
    """The target of nation ``key``'s central bank in force now, in percent; NaN where it has none (China's, decision 271)."""
    return float(target_on(key, pd.DatetimeIndex([pd.Timestamp.today().normalize()]))[0])


def targets_to_come(key: str) -> tuple[tuple[pd.Timestamp, float], ...]:
    """The targets nation ``key``'s central bank has set for after today, each with its first day (Hungary's 2.5% from 2028-01-01); none for the others."""
    now, today, changes = target_today(key), pd.Timestamp.today().normalize(), []
    for day, value in TARGETS[key].knots if key in TARGETS else ():
        if pd.Timestamp(day) > today and value != (changes[-1][1] if changes else now):
            changes.append((pd.Timestamp(day), value))
    return tuple(changes)


def target_words(key: str) -> str:
    """The target a yield less later inflation takes nation ``key``'s years to come at, as the legend and the read-out say it: "2%", or "3%, 2.5% from 2028" where its bank has set the next one."""
    return ", ".join([f"{target_today(key):g}%", *(f"{value:g}% from {day:%Y}" for day, value in targets_to_come(key))])


def offers(key: str, term: str, compared: bool = False) -> bool:
    """Whether nation ``key`` draws the yield term ``term``: one of its own terms, or on the comparison chart (``compared``;
    batch 54.5, Terry, 2026-12-15, "(b) t10 for all") a yield less target wherever its central bank sets a target, a
    market real yield of the term or not: the one its own chart leaves off for the market's real yield of the term (the
    U.S.' and the UK's every one, Germany's 5- to 10-year, Canada's 30-year). Denmark's central bank sets none (its
    ``TARGETS`` entry, the ECB's, is the years to come of a yield less later inflation alone)."""
    nation = nation_by_key(key)
    if term in nation.yield_terms:
        return True
    return (
        compared and term in LESS_TARGET_TERMS and key in TARGETS
        and MADE_UP_NOMINAL[term] in nation.yield_terms and f"r{term[1:]}" in nation.yield_terms
    )


def why_not_offered(key: str, term: str, compared: bool = False) -> str:
    """Why nation ``key`` draws no ``term`` (``offers`` False): "it has the market's 10-year real yield (r10)", ..."""
    nation = nation_by_key(key)
    years = term[1:]
    if term in LESS_TARGET_TERMS and f"r{years}" in nation.yield_terms and not compared:
        return f"it has the market's {years}-year real yield (r{years})"
    if term in LESS_TARGET_TERMS and MADE_UP_NOMINAL[term] in nation.yield_terms:
        return "its central bank sets no inflation target of its own"
    if MADE_UP_NOMINAL[term] in nation.yield_terms:  # China's i30, with no target to take the years to come at
        return f"no {years}-year term is over since its yields begin"
    return f"it has no {years}-year yield"


def _offered(key: str, config: PlotConfig) -> tuple[str, ...]:
    """The made-up real rates nation ``key``'s chart draws: those chosen that it offers (``offers``)."""
    if not config.include_yield:
        return ()
    return tuple(term for term in config.yield_terms if term in MADE_UP_TERMS and offers(key, term, config.compared))


def market_config(key: str, config: PlotConfig, *, quiet: bool = False) -> PlotConfig:
    """Return the config nation ``key``'s yields are fetched with: each made-up real rate it offers as its nominal term.

    One it does not offer is left off with a note, saying why (its market real yield of the term, no inflation target of
    its central bank's, or no nominal yield of it), where the chart draws other yields (with none, ``plotting._warn_no_yields`` warns); ``quiet``, without.
    Without a made-up rate chosen, ``config`` itself.
    """
    chosen = [term for term in config.yield_terms if term in MADE_UP_TERMS]
    if not chosen:
        return config
    nation = nation_by_key(key)
    offered = _offered(key, config)
    if not quiet and config.include_yield and nation.view("yield_terms", config.yield_terms):
        for term in chosen:
            if term in offered:
                continue
            why = why_not_offered(key, term, config.compared)
            print(f"  Note: no {nation.adjective} {YIELD_TERMS[term]}: {why}; the {nation.adjective} chart is drawn without it.")
    market = {term for term in config.yield_terms if term not in MADE_UP_TERMS} | {MADE_UP_NOMINAL[term] for term in offered}
    return replace(config, yield_terms=tuple(term for term in YIELD_TERMS if term in market))


def with_made_up_rates(yields: pd.DataFrame, key: str, config: PlotConfig) -> pd.DataFrame:
    """Return nation ``key``'s yields, fetched with ``market_config``, with a column for each made-up real rate drawn.

    Each is its nominal term's values less the target in force on each row's date (``target_on``), blank before the
    bank's first, or (batch 51.6) less the average inflation of the term's years after it
    (``later_inflation.yearly_rise_after``), blank before the nation's consumer price index, with its first day whose
    term is not yet over in ``attrs[YEARS_TO_COME_ATTR]``, from which it is blank for a nation without a target
    (China's); its monthly part as long as the nominal's
    (``YIELD_HISTORY_ATTR``), so it is drawn as the nominal is, as steps and then a line. A nominal column fetched for
    it alone is dropped, so the frame holds what it would without the made-up rates, and those. Without the index (its
    source down) the yields less later inflation are left off, with a warning.
    """
    terms = _offered(key, config)
    if not terms or yields.empty:
        return yields
    plain = replace(config, yield_terms=tuple(term for term in config.yield_terms if term not in MADE_UP_TERMS))
    for_these_alone = {YIELD_TERMS[MADE_UP_NOMINAL[term]] for term in terms} - set(plain.fetched_yield_columns)
    index = None
    if any(term in LESS_LATER_TERMS for term in terms):
        try:
            index = consumer_prices(key)
        except Exception as exc:  # noqa: BLE001 - any source failure: the chart without them
            print(f"  Warning: {nation_by_key(key).adjective} consumer price index unavailable ({exc}); no yield less later inflation drawn.")
            terms = tuple(term for term in terms if term not in LESS_LATER_TERMS)
    frame = yields.copy()
    frame.attrs = dict(yields.attrs)
    history = dict(frame.attrs.get(YIELD_HISTORY_ATTR, {}))
    dates = pd.DatetimeIndex(frame[DATE_COLUMN] if DATE_COLUMN in frame.columns else frame.index)
    to_come: dict[str, pd.Timestamp] = {}
    target = target_today(key)
    for term in terms:
        nominal = YIELD_TERMS[MADE_UP_NOMINAL[term]]
        if nominal not in frame.columns:
            continue
        column = YIELD_TERMS[term]
        if term in LESS_TARGET_TERMS:
            less = target_on(key, dates)
        else:
            years = int(term[1:])
            less = yearly_rise_after(index, dates, years, partial(target_on, key) if targets_to_come(key) else target)
            if not np.isnan(target):
                to_come[column] = first_to_come(index, years)
        frame[column] = frame[nominal].to_numpy(dtype=float) - less
        if nominal in history:
            history[column] = history[nominal]
    if YIELD_HISTORY_ATTR in frame.attrs:
        frame.attrs[YIELD_HISTORY_ATTR] = history
    if to_come:
        frame.attrs[YEARS_TO_COME_ATTR] = (target_words(key), to_come)
    return frame.drop(columns=[column for column in for_these_alone if column in frame.columns])


def first_days(key: str, config: PlotConfig, inputs: dict[str, pd.Timestamp]) -> dict[str, pd.Timestamp]:
    """Return each made-up real rate nation ``key``'s chart draws, by its name for the coverage warning, with its first day.

    Its first day is its bank's first target's, or (batch 51.6, a yield less later inflation) its nation's consumer price
    index's first month's, or its nominal yield's first among ``inputs`` (the nation's inputs by name, "5-Year Yield
    (Banque de France, daily)"), whichever is later: France's 5-year begins in 2004, after the ECB. Without the index
    (its source down) a yield less later inflation isn't drawn and has no entry.
    """
    terms = _offered(key, config)
    target = TARGETS.get(key)
    prices_from = None
    if any(term in LESS_LATER_TERMS for term in terms):
        try:
            prices_from = pd.Timestamp(consumer_prices(key).index[0])
        except Exception:  # noqa: BLE001 - warned of where the rates are made (with_made_up_rates)
            pass
    firsts = {}
    for term in terms:
        since, what = (
            (target.start, f"{target.bank}'s target from {target.start.date()}") if term in LESS_TARGET_TERMS
            else (prices_from, "" if prices_from is None else f"consumer prices from {prices_from:%Y-%m}")
        )
        if since is None:
            continue
        nominal = f"{YIELD_TERMS[MADE_UP_NOMINAL[term]]} Yield"
        begins = [first for name, first in inputs.items() if name == nominal or name.startswith(f"{nominal} ")]
        firsts[f"{yield_label(YIELD_TERMS[term], key)} ({what})"] = max(since, min(begins, default=since))
    return firsts

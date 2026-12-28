# Policy rates

Each central bank's official rate, the rate it sets to steer the others, drawn on the left axis in dark brown, in percent a year. Policy rate draws it; Policy rates chooses the official rate ("target", the default), the overnight market's rate ("market"), or both. The official rate is drawn as a step held until the bank changes it. The market rate is what banks paid for overnight money each day, so it moves around the official rate from day to day; drawn with the official rate, it is a thinner line in a lighter brown, under it. A rate joined from two or three series is named in the legend only by the parts the chart shows.

Canada's, the UK's and the U.S.' official rates reach their series a day or so after a change is announced (the U.S.' at FRED, which is usually on time but missed the rise in effect 2026-12-10 that day), so until then the program reads the change from the bank's own announcement and draws it from the day it takes effect: the legend adds "Announced from" and that day, and the read-out "(announced)". The Bank of Canada's is the first sentence of its press release ([Press releases](https://www.bankofcanada.ca/press/press-releases/)), in effect the day after the announcement; the Bank of England's the title of its Monetary Policy Summary in its news ([News](https://www.bankofengland.co.uk/news)), in effect the day it is announced; the Federal Reserve's the FOMC's statement and its implementation note ([Monetary policy press releases](https://www.federalreserve.gov/newsevents/pressreleases.htm)), the range in both the same, in effect the day the note gives (the next day). Each is read with care: the rate where the release always puts it, and a change that follows from the rate in force before it; one that doesn't read so is a warning and draws nothing. The Bank of Canada's site may refuse its releases to the web page's server; your own browser then reads them, for your charts alone, and if it can't either, a line above the charts says that a change may be missing. A chart whose [End](?help=dates) is blank runs to the day a change announced takes effect, if that is after today. Canada's prime rate and the UK tracker carry the change too ([Mortgage rates](?help=mortgages)).

## Canada

target, ticked at the start: the Bank of Canada's Bank Rate from 1935, then from 1996-02-22 its target for the overnight rate; a change announced but not yet in the Bank's series is drawn from the day it takes effect. market (CORRA): the Canadian Overnight Repo Rate Average, daily from 1997-08-12.

- **Official, 1935 to 1996-02-21: the Bank Rate.** The Bank of Canada's Bank Rate, monthly from 1935 (the month's last Wednesday, V122530) and weekly from 1980-01-02 (Wednesdays, V80691310) ([Canadian interest rates and monetary policy variables](https://www.bankofcanada.ca/rates/interest-rates/canadian-interest-rates/)). From 1980-03-19 to 1996-02-21 every weekly value stands a quarter point above that week's average yield at the 3-month treasury-bill auction (measured), so the line changes nearly every week in those years.
- **Official, from 1996-02-22: the target for the overnight rate.** From that day the Bank Rate stands a quarter point above the target. So to 2000 the program draws the weekly Bank Rate less 0.25, which shows a change from the following Wednesday; from 2001-01-01 the Bank's daily series of the target (CBC20210, [Key interest rate](https://www.bankofcanada.ca/rates/interest-rates/key-interest-rates/)). The weekly Bank Rate less 0.25 equals the daily target on every Wednesday since 2001 (1,346 of them when measured, 2026-10-21), and the program's source checks compare the two again.
- **Market, from 1997-08-12: CORRA.** The Canadian Overnight Repo Rate Average, a measure of the cost of overnight funding in Canadian dollars secured by Government of Canada bills and bonds, daily ([CORRA](https://www.bankofcanada.ca/rates/interest-rates/corra/)). The Bank publishes it every business day between 9:00 and 11:00 Eastern time; on 2026-10-28 the latest was the 27th's.

## The United States

target, ticked at the start: the effective federal funds rate's monthly average from 1954-07, the Federal Reserve's target from 1982-09-27 and its target range from 2008-12-16, drawn as a band; a change announced but not yet at FRED is drawn from the day it takes effect. market (fed funds): the effective federal funds rate, daily from 1954-07-01. All from FRED.

- **Official, before 1982-09-27: the effective rate's monthly average.** FRED's series of the target begins on that day; before it the chart draws the federal funds effective rate's monthly average, from 1954-07 ([FEDFUNDS](https://fred.stlouisfed.org/series/FEDFUNDS)), each held for its month.
- **Official, 1982-09-27 to 2008-12-15: the target.** The federal funds target rate, daily ([DFEDTAR](https://fred.stlouisfed.org/series/DFEDTAR), discontinued). Before 1994 FRED takes it from a working paper that reconstructed it (Thornton, Federal Reserve Bank of St. Louis, 2005), from 1994 from the FOMC's meeting transcripts and statements.
- **Official, from 2008-12-16: the target range.** The range's lower and upper limits, daily, the value in effect each day ([DFEDTARL](https://fred.stlouisfed.org/series/DFEDTARL), [DFEDTARU](https://fred.stlouisfed.org/series/DFEDTARU)), drawn as a band between them, as the legend shows it. FRED usually has a change on the morning it takes effect; it missed the rise in effect 2026-12-10 on that day, so a change the FOMC has announced and FRED doesn't have yet is read from the Federal Reserve's own statement and drawn from the day it takes effect.
- **Market, from 1954-07-01: the effective federal funds rate.** The rate at which depository institutions lend each other their balances at the Federal Reserve overnight, every day of the week ([DFF](https://fred.stlouisfed.org/series/DFF)). FRED had 2026-10-26's on 2026-10-27.

## The United Kingdom

target, ticked at the start: the Bank of England's Bank Rate from 1833, on each day it changed; a change announced is drawn from the day it takes effect. market (SONIA): the Sterling Overnight Index Average, daily from 1997-01-02.

- **Official, from 1833: Bank Rate.** The Bank of England's Bank Rate (Minimum Lending Rate from 1972 to 1981), on each day it changed, from the Bank's millennium dataset ([Research datasets](https://www.bankofengland.co.uk/statistics/research-datasets)) until 1974, then the Bank's daily series from 1975-01-02 (IUDBEDR, [Bank Rate history and data](https://www.bankofengland.co.uk/boeapps/database/Bank-Rate.asp)).
- **Market, from 1997-01-02: SONIA.** The Sterling Overnight Index Average, the average of the rates banks pay to borrow sterling overnight from other financial institutions and other institutional investors, based on actual transactions, daily ([SONIA](https://www.bankofengland.co.uk/markets/sonia-benchmark)). Each day's rate is in the Bank's database by 10:00 on the business day after it is first published.

## Germany

target, ticked at the start: the Bundesbank's discount rate from 1948-07 (the Bank deutscher Länder's until 1957), then the ECB's main refinancing rate from 1999-01-01. market (€STR): the euro area's overnight rate, EONIA from 1999-01-04, €STR from 2019-10-01. From 1999 both are the euro area's.

- **Official, 1948-07 to 1998: the Bundesbank's discount rate.** The rate on the days it changed: the Bank deutscher Länder's until the Bundesbank took its place in 1957 ([BBIN1.M.DE.BBK.BBKDIS.DEM.ME](https://www.bundesbank.de/dynamic/action/en/statistics/time-series-databases/time-series-databases/759784/759784?tsId=BBIN1.M.DE.BBK.BBKDIS.DEM.ME)). The series gives each month's end; the day of each change comes from its own notes ("From 31 March 4.00%"), checked against the month ends. Its last change was on 1996-04-19, to 2.50.
- **Official, from 1999-01-01: the ECB's main refinancing rate.** On the days it changed ([Official interest rates](https://www.ecb.europa.eu/stats/policy_and_exchange_rates/key_ecb_interest_rates/html/index.en.html)): the rate of the fixed-rate tenders ([MRR_FR](https://data.ecb.europa.eu/data/datasets/FM/FM.B.U2.EUR.4F.KR.MRR_FR.LEV)); from 2000-06-28 to 2008-10-14, while the tenders were variable, the minimum bid rate ([MRR_MBR](https://data.ecb.europa.eu/data/datasets/FM/FM.B.U2.EUR.4F.KR.MRR_MBR.LEV)); fixed again from 2008-10-15. From 2009 the euro area's overnight rate has stood below it on all but 58 of 4,563 days, by a median 0.41 points (measured 2026-10-28): on 2026-10-27 €STR was 2.44 and the main refinancing rate 2.65.
- **Market, 1999 to 2019: EONIA.** The euro overnight index average, daily from 1999-01-04 ([EON.D.EONIA_TO.RATE](https://data.ecb.europa.eu/data/datasets/EON/EON.D.EONIA_TO.RATE)). From 2019-10 it was €STR plus 8.5 basis points, as the ECB's name for the series says, on every day both were published, and it ended on 2021-12-31.
- **Market, from 2019-10-01: €STR.** The euro short-term rate, published each TARGET2 business day from the transactions of the business day before ([Euro short-term rate](https://www.ecb.europa.eu/stats/financial_markets_and_interest_rates/euro_short-term_rate/html/index.en.html), [EST.B.EU000A2X2A25.WT](https://data.ecb.europa.eu/data/datasets/EST/EST.B.EU000A2X2A25.WT)). At the join the line steps down by 0.085. The panel's box says €STR, though EONIA is drawn before 2019-10.

The German rates are the euro area's from 1999.

## France, Portugal, Italy, Spain, the Netherlands, Finland and Ireland

target, ticked at the start: the ECB's main refinancing rate, the euro area's, from 1999-01-01; nothing is drawn before 1999, the program having none of the national central banks' own rates. market (€STR): the euro area's overnight rate, EONIA from 1999-01-04, €STR from 2019-10-01. Both are the lines Germany's chart draws from 1999.

- **Official, from 1999-01-01: the ECB's main refinancing rate.** The euro area's, on the days it changed ([Official interest rates](https://www.ecb.europa.eu/stats/policy_and_exchange_rates/key_ecb_interest_rates/html/index.en.html)): the rate of the fixed-rate tenders ([MRR_FR](https://data.ecb.europa.eu/data/datasets/FM/FM.B.U2.EUR.4F.KR.MRR_FR.LEV)); from 2000-06-28 to 2008-10-14 the minimum bid rate ([MRR_MBR](https://data.ecb.europa.eu/data/datasets/FM/FM.B.U2.EUR.4F.KR.MRR_MBR.LEV)).
- **Market, 1999 to 2019: EONIA.** The euro overnight index average, daily from 1999-01-04 ([EON.D.EONIA_TO.RATE](https://data.ecb.europa.eu/data/datasets/EON/EON.D.EONIA_TO.RATE)).
- **Market, from 2019-10-01: €STR.** The euro short-term rate ([Euro short-term rate](https://www.ecb.europa.eu/stats/financial_markets_and_interest_rates/euro_short-term_rate/html/index.en.html), [EST.B.EU000A2X2A25.WT](https://data.ecb.europa.eu/data/datasets/EST/EST.B.EU000A2X2A25.WT)). At the join the line steps down by 0.085. The panel's box says €STR, though EONIA is drawn before 2019-10.

## Japan

target and market (call rate) draw the same rate, the Bank of Japan's uncollateralized overnight call rate: daily from 1998-01-05, its monthly averages from 1985-07, and the collateralized call rate's monthly averages from 1960-01. target is ticked at the start; with both ticked the rate is drawn once.

- **Daily from 1998-01-05: the uncollateralized overnight call rate.** The Bank of Japan's average of each day's (its series FM01 STRDCLUCON), its operating target most years since 1995 and since 2024; the Bank publishes no series of the target itself.
- **1985-07 to 1997-12: its monthly averages** (FM02 STRACLUCON), each drawn across its month.
- **1960-01 to 1985-06: the collateralized overnight call rate's monthly averages** (FM02 STRACLCOON).

The call rate is also Japan's overnight market rate: "market" alone draws the same rate, named as the overnight rate, and with "target" ticked it is drawn once.

## Australia

target (the cash rate target) and market (the interbank overnight cash rate), from the Reserve Bank of Australia's table F1, both daily. target is ticked at the start.

- **target, from 1990-01-23: the cash rate target.** The Reserve Bank's target for the overnight interbank rate (its series FIRMMCRTD): from 2011 the table's CSV ([f1-data.csv](https://www.rba.gov.au/statistics/tables/csv/f1-data.csv)), before it its old history (f01dhist.xls), built into the program. Until 1990-08-01 the target was a range half a point wide (17.00 to 17.50 at first), drawn at its midpoint.
- **market, from 1976-04-07: the interbank overnight cash rate** (FIRMMCRID), each day's. In the 1980s it jumped on a few days of tight money, end-of-June days among them: 12 days above 25 %, the highest 85 % on 1983-03-08. They are drawn as the Bank gives them; a Max set on the left axis keeps them off the chart.

## Denmark

target, ticked at the start: Danmarks Nationalbank's discount rate from 1987-08-03, then its rate on certificates of deposit from 1992-04-01. market (DESTR): the Danish overnight rate, from 2017-03-01. Both daily, from Statistics Denmark.

- **Official, from 1992-04-01: the rate on certificates of deposit.** What the Nationalbank pays banks on the week's deposits it takes from them, each business day (table [DNRENTD](https://www.statbank.dk/DNRENTD), series OIBNAA). Since 2021-03-19 the rate on the banks' current accounts with it is the same, and is the one it calls its leading rate. The line equals the Bank for International Settlements' Danish policy rate on every day both have (measured 2026-12-10). It rose to 15% on 1992-11-20, while the krone was under attack, and was below zero from 2012 to 2014 and from 2014 to 2022.
- **Official, 1987-08-03 to 1992-03-31: the discount rate.** The table's first years (ODKNAA), before the certificates began. The line steps up by 0.4 where they do.
- **Market, from 2022-04-01: DESTR.** The Denmark Short-Term Rate, what banks paid for overnight deposits in kroner, published by the Nationalbank each business day for the day before (DESNAA).
- **Market, 2017-03-01 to 2022-03-31: pre-DESTR.** The Nationalbank's trial of the same rate, worked out the same way before it was published (PDRNAA). None before it.

The Nationalbank sets its rates to hold the krone to the euro, so they follow the ECB's, some tenths of a point apart ([Denmark](?help=denmark)).

## Norway

target, ticked at the start: Norges Bank's credit facility rate from 1986-03-03, then its sight deposit rate from 1993-06-11, daily, as the Bank for International Settlements publishes and joins them (its central bank policy rates, [WS_CBPOL](https://data.bis.org/topics/CBPOL/BIS%2CWS_CBPOL%2C1.0/D.NO), Norway's daily series). market (none): no overnight rate is drawn for Norway.

- **Official, from 1993-06-11: the sight deposit rate.** What Norges Bank pays on banks' deposits with it up to a quota, the rate it calls its policy rate, set at its meetings; 4.5% from 2026-09-25 (147 changes in all to 2026-12-09). It was 0 from 2020-05-08 to 2021-09-23, and never below.
- **Official, 1986-03-03 to 1993-06-10: the credit facility rate.** The rate at which banks borrowed overnight from Norges Bank, as the BIS notes it. It stood at 30% on 1986-05-05 and 50% on 1986-05-07, back to 14% on 1986-05-12, and at 17 to 25% from 1992-11-20 to 1992-12-09, while the krone was defended; drawn as published, a chart starting before then gets a yield axis up to 50% or 25%. The line does not step where the deposit rate takes over: both stood at 7.5%.
- **Market: none.** Norway's overnight rate, NOWA, is published on Norges Bank's data host alone, which the program does not ask, so its market box says "(none)" and draws nothing.

## South Korea

target, ticked at the start: the Bank of Korea's base rate, daily from 1999-05-06, as the Bank for International Settlements publishes it (its central bank policy rates, [WS_CBPOL](https://data.bis.org/topics/CBPOL/BIS%2CWS_CBPOL%2C1.0/D.KR), South Korea's daily series). market (call rate): the overnight call rate's monthly average, from 1991-01.

- **Official, from 1999-05-06: the base rate.** To 2008-03-06 it was the Bank's target for the overnight call rate, from 2008-03-07 the rate of its seven-day repurchase agreements; both stood at 5% where one gave way to the other, and the BIS gives them as one rate, so the line is one. 3.25% from 2026-11-26 (61 changes since 1999). It was lowest at 0.5%, from 2020-05-28 to 2021-08-25. It equals the Bank's own list of changes on every day from 2008-08-07 (measured 2026-12-24).
- **Before 1999-05: none.** The Bank published no target for the call rate in the first year of its [inflation target](?help=south-korea).
- **Market, from 1991-01: the call rate.** What banks pay each other for overnight money, the OECD's monthly average on FRED ([IRSTCI01KRM156N](https://fred.stlouisfed.org/series/IRSTCI01KRM156N)), each drawn across its month: 25% in January 1998, during the Asian financial crisis. Since 1999-05 it has stood within 0.23 point of the base rate's average over the month.

## India

target, ticked at the start: the Reserve Bank of India's Bank Rate from 1946-01-01, then its repo rate from 2001-04-03, daily, as the Bank for International Settlements publishes and joins them (its central bank policy rates, [WS_CBPOL](https://data.bis.org/topics/CBPOL/BIS%2CWS_CBPOL%2C1.0/D.IN), India's daily series), and the Reserve Bank's own at the end of each week after the BIS's last day. market (call rate): the overnight call money rate's monthly average, from 2010-04.

- **⚠ The last weeks are the Reserve Bank's, by the week.** India's days reach the BIS late: on 2026-12-24 they ended with 2026-10-19, at 5.5%. After them the line is the policy repo rate the Bank gives for the end of each week, a Friday, in [its Weekly Statistical Supplement](https://www.rbi.org.in/Scripts/BS_ViewWSS.aspx), as the program's daily job reads it: so the rise to 6% of 2026-12-04 is drawn, and a change made on another day of the week is drawn from that week's Friday until the BIS gives its day. The line stops at the last week published, where another nation's is carried on to the chart's End.
- **Official, from 2001-04-03: the repo rate.** What banks pay to borrow overnight from the Reserve Bank against government securities, the rate it calls its policy rate, set at its meetings. 71 changes to 2026-10-19: at its highest 9%, in 2001-04 and from 2008-07-30 to 2008-10-19, at its lowest 4%, from 2020-05-22 to 2022-05-03.
- **Official, 1946-01-01 to 2001-04-02: the Bank Rate.** The rate at which the Reserve Bank lent to banks or bought their bills, 3% in 1946 and 12% from 1991-10-09 to 1997-04-15. The BIS notes that India had no single policy rate before 2001. The line steps from 7% to 8.5% where the repo rate takes over: a change of rate, not of policy.
- **Market, from 2010-04: the call money rate.** What banks pay each other for overnight money, notice money of up to a fortnight in it: its weighted average over the month, the Reserve Bank's, from [its Handbook of Statistics on the Indian Economy](https://www.rbi.org.in/Scripts/AnnualPublications.aspx?head=Handbook%20of%20Statistics%20on%20Indian%20Economy) ("Weighted Average Call Money Rates"), each drawn across its month, to 2026-06 until the next Handbook. It has stood 0.05 point below the repo rate's average over the month on average, and 2.65 points above it in 2013-08, when the Bank tightened money to defend the rupee. FRED's series of that name for India ([IRSTCI01INM156N](https://fred.stlouisfed.org/series/IRSTCI01INM156N)) is the Bank Rate again, so it isn't used.

## China

lending rate, ticked at the start: ⚠ not a policy rate, but what banks charge for a one-year loan, daily from 1996-01-01. The People's Bank of China's own rate is far lower, some 1.75 points at the end of 2026 by press accounts, and its site doesn't let programs in. market (none): no overnight rate of China's is on a source a program may read.

The Bank for International Settlements lists the lending rate as China's policy rate (its central bank policy rates, [WS_CBPOL](https://data.bis.org/topics/CBPOL/BIS%2CWS_CBPOL%2C1.0/D.CN), China's daily series): "From 20 Aug 2019 onwards: Loan Prime Rate (1 year): from 1 Jan 1996 till 19 Aug 2019: Official lending rate (1 year)". Beside other nations' policy rates it would mislead, so [the comparison chart](?help=compare) leaves China off that measure, with a note.

- **From 2019-08-20: the one-year loan prime rate.** The rate banks quote for their best customers, published on the 20th of the month or the working day after. 4.25% on the first day and 3% since 2025-05-20, twelve changes, every one down (to 2026-12-19).
- **1996-01-01 to 2019-08-19: the one-year benchmark lending rate.** Set by the central bank: 12.06% in 1996, 4.35% from 2015-10-24, 35 changes.
- **A month without a figure.** The BIS gives none from 2025-03-20 to 2025-04-19; the rate was 3.1% before and after, and is drawn across.
- **Its end.** The line stops at the BIS's last day, where another nation's is carried on to the chart's End.

FRED's "Call Money/Interbank Rate" of China isn't an overnight rate: in every one of the 423 months both have, it equals the central bank's lending rate to banks (measured 2026-12-24), so it isn't used.

## Mexico

target, ticked at the start: Banco de México's target for the overnight rate, daily from 2008-01-21, when it began to set one: 6.25% since 2026-11-06, between 3% (2014 to 2015) and 11.25% (2023 to 2024). market (TIIE): the overnight rate on loans against government paper, TIIE de Fondeo, daily from 2006-01-02, and before it the rate between banks from 1998-11-03. Both are Banco de México's (<https://www.banxico.org.mx>).

- **⚠ No policy rate before 2008.** Until then Banco de México steered the market by the "corto", an amount of reserves it held the banks short of. The Bank for International Settlements lists the bank funding rate as Mexico's policy rate for 1998 to 2008 (its [WS_CBPOL](https://data.bis.org/topics/CBPOL/BIS%2CWS_CBPOL%2C1.0/D.MX)); that is a market rate, 30.75% on its first day, and is drawn as one here. From 2008-01-21 the two agree on every day (6,814 days, measured 2026-12-24).
- **The overnight rate** has stood 0.02 points above the target on average since 2008, 1.85 from it at most (2008-10-24). At the join, 2006-01-02, both rates are 8.27%.

A change is dated by the day it takes effect: the decision of 2026-11-05 by 11-06. FRED's "Call Money/Interbank Rate" of Mexico is the banks' average cost of deposits, 1.9 points under the overnight rate on average, so it isn't used.

## South Africa

target, ticked at the start: the South African Reserve Bank's rate for lending to the banks, daily from 1983-12-12, as the Bank for International Settlements publishes it (its central bank policy rates, [WS_CBPOL](https://data.bis.org/topics/CBPOL/BIS%2CWS_CBPOL%2C1.0/D.ZA)): 7.25% since 2026-09-25. market (money market): the IMF's money market rate, a figure a month from 1976-04. The BIS calls its series the official repo rate throughout; by its figures it is three rates, and the legend names those the chart shows:

- **1983-12-12 to 1998-03-08: the Bank Rate**, 21.75% at its highest (1984-08), 9.50% at its lowest (1986-12).
- **1998-03-09 to 1999-11-24: the repo rate as set at auctions**, not a rate the Bank set: it moved by hundredths on most days, and stood at 23.99% on 1998-06-22, in a run on the rand.
- **From 1999-11-25: the repo rate the Bank sets**, 13.50% at its highest (2002-09 to 2003-06), 3.50% at its lowest (2020-07 to 2021-11). The fall of a point on 2001-09-05 was technical: the prime lending rate did not follow it.
- **⚠ Nothing before 1983-12-12.** The BIS holds 13.50% through 1982 and 1983, when FRED's discount rate of South Africa went from 16.76 to 10.06 and 17.24.
- **The money market rate** ([ZAF.MMRT_RT_PT_A_PT.M](https://api.imf.org/external/sdmx/2.1/data/IMF.STA,MFS_IR/ZAF.MMRT_RT_PT_A_PT.M)) is drawn under the IMF's own name. The IMF gives no definition, and none was found; since 2010 it has stood 0.08 points from the policy rate on average, 0.26 at most, as a rate between banks does.

A change is dated by the day it takes effect, the day after the decision. FRED's "Call Money/Interbank Rate" of South Africa is the policy rate under another name, so it isn't used.

## Brazil

target, ticked at the start: the Central Bank of Brazil's target for the Selic rate, daily from 1999-03-05, when it began to set one: 13.75% since 2026-09-17. market (Selic): the Selic itself, the rate of loans overnight between banks against government bonds, daily from 1995-01-02. Both are from Banco Central do Brasil, under the Open Database License.

- **The target** ([series 432](https://api.bcb.gov.br/dados/serie/bcdata.sgs.432/dados?formato=json&dataInicial=01/01/2019&dataFinal=31/12/2027)) was 45% on its first day; since 2000 it has been between 26.5% (2003-02-20 to 06-19) and 2% (2020-08-06 to 2021-03-17). The bank's series runs on to the day of its next decision, at the rate in force; nothing after today is drawn.
- **The Selic** ([series 1178](https://api.bcb.gov.br/dados/serie/bcdata.sgs.1178/dados?formato=json&dataInicial=01/01/2019&dataFinal=31/12/2027)) has stood 0.10 points under the target since 2013, 0.14 at most. Its highest since 1995 is 85.74% (1995-04-03); it was 46.39% on 1997-11-14 and 42.75% on 1998-11-10. The legend names it "Overnight Rate (Selic)".
- **⚠ No policy rate before 1999-03-05.** The Bank for International Settlements lists the central bank's rediscount rate for 1996-07 to then. It was held at 19% from 1998-09-03 to 12-16, while the Selic went from 19 to over 40%, so it doesn't show what the bank was doing. The Selic does.

A change is dated by the day it takes effect, the day after the decision. FRED's "Call Money/Interbank Rate" of Brazil ([IRSTCI01BRM156N](https://fred.stlouisfed.org/series/IRSTCI01BRM156N)) is the target, not a rate between banks, and its "discount rate" ([INTDSRBRM193N](https://fred.stlouisfed.org/series/INTDSRBRM193N)) stands some 6.5 points above the target, so neither is used.

## Switzerland

target, ticked at the start: the Swiss National Bank's official rate, daily from 1946-01-01, in three parts, which the legend names: 0% since 2025-06-20. market (none): draws nothing.

- **1946 to 1999: the discount rate.** What the bank charged banks for a loan against bills, as the Bank for International Settlements publishes it (its central bank policy rates, [WS_CBPOL](https://data.bis.org/topics/CBPOL)). 7% at its highest, from 1991-08-16 to 1992-09-14.
- **2000-01-03 to 2019-06-12: the middle of the target range.** From 2000 the bank steered the three-month Libor within a range, mostly a point wide; the line is its middle, by the same source: 1.75% on its first day, where the discount rate had been 0.5, so the step there is a change of rate, not of policy alone.
- **From 2019-06-13: the SNB policy rate**, the bank's own series ([snbgwdzid](https://data.snb.ch/en/topics/snb/cube/snbgwdzid)). It began at the -0.75% the range's middle stood at. The BIS's figures and the bank's are equal on every day since.
- **Below zero** from 2014-12-18 to 2022-09-22, at -0.75% from 2015-01-15 to 2022-06-16.
- **⚠ Market: none.** Switzerland's overnight rate, SARON, belongs to SIX, the Swiss exchange. The Swiss National Bank shows it, but its terms let nobody take it from its pages for another use, so the program doesn't. FRED's "Call Money/Interbank Rate" of Switzerland ([IRSTCI01CHM156N](https://fred.stlouisfed.org/series/IRSTCI01CHM156N)) is one figure a month, a quarter of a point under the policy rate on average and up to 2.9 points away in a month, so it would mislead.

## Sweden

target, ticked at the start: the Riksbank's main rate, daily from 1907-11-11, in three parts, which the legend names: 2% since 2026-11-11. market (SWESTR): the Swedish overnight rate, daily from 2021-09-01. Both are the Riksbank's own ([its interest rates](https://www.riksbank.se/en-gb/statistics/interest-rates-and-exchange-rates/), [SWESTR](https://www.riksbank.se/en-gb/statistics/swestr/)).

- **1907-11-11 to 1987-01-29: the discount rate.** 6.5% on its first day, 12% at its highest (from 1981-01-21) and 2.5% at its lowest (from 1933-12-01).
- **1987-01-30 to 1994-05-31: the marginal rate**, at which banks borrowed from the Riksbank, or left money with it, at the margin. It was the Riksbank's key rate from December 1985, but its figures begin on 1987-01-30, so the discount rate is drawn to the day before. The line steps up there, from 7.5 to 8.7%.
- **⚠ 500% in September 1992.** 75% from 1992-09-10, 20% on 09-15 and 09-16, 500% from 09-17 to 09-20, 50% on 09-21, while the krona was defended. It is drawn as published: a chart starting before then gets a yield axis up to 500%, and `--swe:max:16` keeps the peak off it.
- **From 1994-06-01: the policy rate**, at which banks borrow from the Riksbank or leave money with it for seven days, called the repo rate until 2022-06-08. It was 0 or below from 2014-10-29 to 2022-05-03, and at -0.5%, its lowest, from 2016-02-17 to 2019-01-08.
- The Bank for International Settlements gives the same rate on every day from 1946.
- **Market, from 2021-09-01: SWESTR.** The Swedish krona short term rate, which the Riksbank works out from the banks' own overnight loans and publishes at 09:00 the next working day: 1.932% on 2026-12-22. It stands some 0.11 points under the policy rate. The Riksbank is its administrator, and [its conditions](https://www.riksbank.se/en-gb/statistics/swestr/conditions-for-use-and-re-publishing/) apply to it.
- **⚠ SWESTR at the turn of the year.** On the last working day of each year it drops far below zero for that night alone: -2.97% in 2021, -9.04% in 2022, -5.41% in 2023, -4.35% in 2024 and -6.03% in 2025, each worked out from loans of 15 to 28 billion kronor. They are drawn as published; a Min on the left keeps them off the chart.
- **Market before 2021-09: none.** The Riksbank published STIBOR's shortest rate until 2020, one at which banks offered to lend, which another body sets.

## New Zealand

target, ticked at the start: daily from 1985-01-04, as the Bank for International Settlements publishes it (its central bank policy rates, [WS_CBPOL](https://data.bis.org/topics/CBPOL/BIS%2CWS_CBPOL%2C1.0/D.NZ)): 3% since 2026-12-10. It is two rates, by the BIS's own note, and the legend names those the chart shows. market (money market): the IMF's money market rate, a figure a month from 1999-03.

- **1985-01-04 to 1999-03-16: the overnight cash rate.** ⚠ A market's rate, not one the Reserve Bank of New Zealand set: the Bank steered it by the money it left with the banks and by what it said, so it moves on most days. 13.4% on its first day, 4.1% on its last, 2% at its lowest (1999-02-09).
- **⚠ 265% in March 1985.** It stood at 154% to 265% on five days from 1985-03-05 to 03-11, the dollar having been floated on 03-04, and over 30% on 32 days in all, the last on 1987-04-27. It is drawn as published: a chart starting before then gets a yield axis up to 265%, and `--nz:max:30` keeps the peaks off it.
- **From 1999-03-17: the Official Cash Rate**, which the Bank sets. 4.5% at first, 8.25% at its highest (2007-07-26 to 2008-07-23), 0.25% at its lowest (2020-03-17 to 2021-10-06); it was never below zero. Each change stands on the day after the decision, when it takes effect.
- **The money market rate** ([NZL.MMRT_RT_PT_A_PT.M](https://api.imf.org/external/sdmx/2.1/data/IMF.STA,MFS_IR/NZL.MMRT_RT_PT_A_PT.M)) is drawn under the IMF's own name, by the month: 2.82% in 2026-11. Since 2010 it has stood 0.05 points under the Official Cash Rate on average, and 0.22 from it at most. ⚠ The IMF has figures from 1985, but until 1999-02 they are the overnight cash rate above averaged by the month, the same line twice, so they are left out; so is its 0 for 2025-01, a blank.

## Iceland

target, ticked at the start: the Central Bank of Iceland's, daily from 1998-03-02, as the Bank for International Settlements publishes it (its central bank policy rates, [WS_CBPOL](https://data.bis.org/topics/CBPOL/BIS%2CWS_CBPOL%2C1.0/D.IS)): 8% since 2026-08-19. market (overnight): the rate between banks, a figure a month from 1998-06.

- **Four instruments in turn, one line**, by the BIS's own note: the Bank's rate on 7-day collateralised lending to 2009-03-31; the rate on the banks' current accounts with it to September 2009; the mean of that rate and of the one on its 28-day certificates of deposit to 2014-05-20; the rate on 7-day term deposits since.
- **18% from 2008-10-28 to 2009-03-18**, its highest, after the three large banks failed. It had been cut from 15.5% to 12 on 2008-10-15, two weeks before. 0.75% at its lowest, from 2020-11-18.
- **market (overnight): the OECD's rate between banks on FRED** ([IRSTCI01ISM156N](https://fred.stlouisfed.org/series/IRSTCI01ISM156N)): 7.89% in 2026-11. Since 2009-06 it has stood 0.11 points under the policy rate on average, and 1.05 from it at most (2009-09).
- **⚠ The overnight rate's peaks to 2002.** 15.9% in 1999-02, 20.9 in 2000-02, 37.8 in 2001-02 and 36.6 in 2002-02, over a policy rate of 7 to 11. They are drawn as published; `--is:max:20` keeps the three highest off the chart.

## Poland

target, ticked at the start: Narodowy Bank Polski's main rate, daily from 1993-01-16, as the Bank for International Settlements publishes it (its central bank policy rates, [WS_CBPOL](https://data.bis.org/topics/CBPOL/BIS%2CWS_CBPOL%2C1.0/D.PL)): 3.75% since 2026-03-05. It is two rates, by the BIS's own note, and the legend names those the chart shows. market (POLONIA): the overnight rate, a month's average from 1995-01 and, by the day from 2005-01-24, POLONIA.

- **1993-01-16 to 1998-02-25: the Lombard rate.** 37% on its first day, its highest, and 27% on its last.
- **From 1998-02-26: the reference rate.** The line steps down to 24% there. 0.1% at its lowest, from 2020-05-29 to 2021-10-06, and 6.75% from 2022-09-08 to 2023-09-06.
- **Market, 1995-01 to 2005-01: Eurostat's monthly average** of the day-to-day rate ([irt_st_m](https://ec.europa.eu/eurostat/databrowser/view/irt_st_m/default/table?lang=en)): 28.4% at its highest (1995-03).
- **Market, from 2005-01-24: POLONIA**, the rate of overnight loans between banks, every working day, from [Narodowy Bank Polski (nbp.pl)](https://static.nbp.pl/dane/polonia/Stawka_POLONIA.xlsx): 3.55% on 2026-12-18. It stands 0.20 points under the reference rate on average, and 0.16 under Eurostat's months, so the line steps down a little where its days begin. 0.00 on eight days of 2020 and 2021 is its rate, not a blank. On 21 days the bank gives the rate of the day before, marked with a star, and it is drawn.

## Czechia

target, ticked at the start: the Czech National Bank's two-week repo rate, daily from 1995-12-08, as the Bank for International Settlements publishes it (its central bank policy rates, [WS_CBPOL](https://data.bis.org/topics/CBPOL/BIS%2CWS_CBPOL%2C1.0/D.CZ)): 4% since 2026-11-06. market (CZEONIA): the overnight rate, a month's average from 1993-01 and, by the day from 2002-01-02, CZEONIA. ⚠ Both rates have a peak in 1997 that flattens a chart reaching back to it; `--cz:max:20` keeps it off.

- **⚠ Before 1998 the policy rate is an approximation.** The BIS says of those years that the two-week repo rate is "just an approximation of the policy stance".
- **⚠ The peaks of 1997.** The policy rate stood at 39% from 1997-06-04 to 06-10, and was down to 18.2% by the end of the month. The overnight rate averaged 71.5% in 1997-05 and 31.6% in 1997-06. They are drawn as published.
- **0.05% at its lowest**, from 2012-11-02 to 2017-08-03, and 7% from 2022-06-23 to 2023-12-21. It was never below zero. The BIS's figures equal the Czech National Bank's own list on every day.
- **Market, 1993-01 to 2002-01: Eurostat's monthly average** of the day-to-day rate ([irt_st_m](https://ec.europa.eu/eurostat/databrowser/view/irt_st_m/default/table?lang=en)).
- **Market, from 2002-01-02: CZEONIA**, the rate of overnight loans between banks, from the [Czech National Bank](https://www.cnb.cz/en/financial-markets/money-market/czeonia-reference-interest-rate/yearly.html): 3.34% on 2026-12-22. It stands 0.19 points under the policy rate on average, 0.39 in 2026, and 0.20 under Eurostat's months. ⚠ 142 days of 2018 to 2020 had no loan and so no rate, and are left out.
- The Czech National Bank has announced a new overnight rate, CZESTR, with no figure yet on 2026-12-27, so CZEONIA may end.

## Hungary

target, ticked at the start: the Magyar Nemzeti Bank's, daily from 1987-01-02, as the Bank for International Settlements publishes it (its central bank policy rates, [WS_CBPOL](https://data.bis.org/topics/CBPOL/BIS%2CWS_CBPOL%2C1.0/D.HU)): 5.5% since 2026-08-26. market (HUFONIA): the overnight rate, a month's average from 1993-01 and, by the day from 2002-01-02, HUFONIA.

- **Several instruments in turn, one line**, by the BIS's own note: the bank's deposit or bill rates.
- 28% at its highest, from 1995-02-01 to 1996-01-31; 0.6% at its lowest, from 2020-07-22 to 2021-06-22; 13% from 2022-09-28 to 2023-10-24.
- **⚠ A notch in June 2026.** The BIS gives 6% for 2026-06-24, 6.25 again from 06-25 to 06-30, and 6 from 07-01. HUFONIA fell on 06-24 and didn't return to where it had been, so the cut is likely of that day, and the 6.25% of the four working days after it a slip. The line is drawn as the BIS gives it.
- **Market, 1993-01 to 2002-01: Eurostat's monthly average** of the day-to-day rate ([irt_st_m](https://ec.europa.eu/eurostat/databrowser/view/irt_st_m/default/table?lang=en)): 35.1% at its highest (1995-03).
- **Market, from 2002-01-02: HUFONIA**, the rate of overnight loans between banks, from the [Magyar Nemzeti Bank](https://www.mnb.hu/letoltes/hufonia.xls): 5.467% on 2026-12-22. It is within 0.03 points of Eurostat's months on average.
- **⚠ HUFONIA above the policy rate.** It stood over 13.5% every day from 2022-10-14 to 2023-09-12, and at 18% on four, while the policy rate was 13%. It was below zero at times from 2016-12-30 to 2019-03-26, -0.473% at its lowest (2016-12-30).

## Romania

target, ticked at the start: the National Bank of Romania's, daily from 2003-01-06, as the Bank for International Settlements publishes it (its central bank policy rates, [WS_CBPOL](https://data.bis.org/topics/CBPOL/BIS%2CWS_CBPOL%2C1.0/D.RO)): 6.5% since 2024-08-08. market (interbank): a month's average of the overnight rate from 1999-02 and, from 2005-01-03, the average rate of each day's deals between banks. ⚠ The bank doesn't say that those deals are for one night, so the legend doesn't call their rate overnight: "Interbank Deals (daily avg.)".

- **21.25% at its highest**, from 2003-11-20 to 2004-06-06; 1.25% at its lowest, from 2021-01-18 to 2021-10-05. The BIS's figures equal the bank's own list but on 11 days of 2003.
- **Market, 1999-02 to 2005-01: Eurostat's monthly average** of the day-to-day rate ([irt_st_m](https://ec.europa.eu/eurostat/databrowser/view/irt_st_m/default/table?lang=en)), the middle between the rates at which banks offer to borrow and to lend. ⚠ 114% in 1999-04, 61% in 2000-01. They are drawn as published; `--ro:max:25` keeps them off the chart.
- **Market, from 2005-01-03: the deals between banks**, from the National Bank of Romania's [interactive database](https://www.bnr.ro/1074-baza-de-date-interactiva), its series PMZ_RT: 5.65% on 2026-12-23. It is 0.17 points from Eurostat's months on average, and 4.67 at most (2008-10). 31 days without a deal are left out.
- **⚠ October 2008.** The deals' rate went to 43.56% on 2008-10-22, its highest, with the policy rate at 10.25%. 0.03% at its lowest (2016-01-21).

## The European Union

target, ticked at the start: the European Central Bank's main refinancing rate, from 1999-01-01. market (€STR): the overnight rate, EONIA from 1999-01-04, €STR from 2019-10-01. ⚠ Both are the euro area's. 21 of the Union's 27 members use the euro; the six others, Sweden, Denmark, Poland, Czechia, Hungary and Romania, have currencies and central banks of their own, and nobody sets a policy rate for all 27. So these two rates hold in the euro countries alone, while the chart's debt, GDP, interest, prices and average 10-year yield are of all 27. The euro area had fewer members in earlier years: 11 in 1999.

- **Which countries, and since when.** The European Central Bank lists them ([Our money](https://www.ecb.europa.eu/euro/intro/html/index.en.html), read 2026-12-27): 11 took the euro in 1999, Greece in 2001, and nine more from 2007 (Slovenia) to 2026 (Bulgaria).
- **Official, from 1999-01-01: the ECB's main refinancing rate.** The line the [euro nations'](?help=germany) charts draw from 1999, on the days it changed ([Official interest rates](https://www.ecb.europa.eu/stats/policy_and_exchange_rates/key_ecb_interest_rates/html/index.en.html)): the rate of the fixed-rate tenders ([MRR_FR](https://data.ecb.europa.eu/data/datasets/FM/FM.B.U2.EUR.4F.KR.MRR_FR.LEV)); from 2000-06-28 to 2008-10-14 the minimum bid rate ([MRR_MBR](https://data.ecb.europa.eu/data/datasets/FM/FM.B.U2.EUR.4F.KR.MRR_MBR.LEV)).
- **Market: EONIA, then €STR.** The euro nations' line too: the euro overnight index average, daily from 1999-01-04 ([EON.D.EONIA_TO.RATE](https://data.ecb.europa.eu/data/datasets/EON/EON.D.EONIA_TO.RATE)), then the euro short-term rate from 2019-10-01 ([EST.B.EU000A2X2A25.WT](https://data.ecb.europa.eu/data/datasets/EST/EST.B.EU000A2X2A25.WT)).
- **The names say so.** In the legend and the read-out, "ECB Main Refinancing Rate (euro area)" and "Overnight Rate (€STR) (euro area)"; in the chart's title, "Euro Area Policy Rate"; on [the Compare tab](?help=compare), "European Union (euro area's rate)". The six others' own rates are on their charts: [Denmark's](?help=denmark), [Sweden's](?help=sweden), [Poland's](?help=poland), [Czechia's](?help=czechia), [Hungary's](?help=hungary) and [Romania's](?help=romania).

## How the program keeps these figures

Each source's figures are kept in the program as the source published them. A job on GitHub asks every live source each day and adds the new figures; a revision of older ones waits for review before it is taken. When a chart is drawn, the program takes only the newest figures from each source and draws the older ones from what it holds: those from 24 months before the last figure it holds where the source revises its figures (GDP, debt, interest, population and the mortgage rates from surveys), from two months before where it doesn't (the yields, and the rates that are set or traded). If a source doesn't answer, the chart is drawn from what the program holds, with a warning naming the source and its last date. Statistics Canada is checked once a day: on a day it doesn't answer, it is asked nothing more until the next day in Ottawa, and where another source publishes the same figures (the consumer price index at the Bank of Canada, GDP in the IMF's copy at FRED, interest, consolidated and federal, at the IMF itself), that source's newer figures follow Statistics Canada's last, and the warning names them. The sources that have stopped (Statistics Canada's old tables, Historical Statistics of Canada, the Bank of Canada's historical tables, the Bank of England's dataset, and the series the Federal Reserve, the Bundesbank and the ECB no longer update) are kept as they were last published, and asked nothing.

# Mortgage rates

Rates on loans for buying a home, in percent a year, drawn on the left axis as dashed steps: each in the colour of the bond yield of its term where the program has one (the 5-year mortgage as the 5-year yield), the variable rates dash-dotted, the prime rate dotted. Mortgage rates draws them; Mortgage terms chooses the terms: by default one for each nation, the one most taken: the U.S. 30-year, Canada's 5-year, the UK's 2-year fixed, the one fixed for over 5 to 10 years of Germany and the Netherlands, for over 10 years of France, Italy and Denmark, for over 1 to 5 years of Ireland, Poland, Czechia, Hungary and Romania, the variable rate of Portugal, Spain, Finland and Sweden, the floating rate of Norway, India's and Brazil's one, of every new home loan, Mexico's one, over 15 years, Switzerland's 10-year fixed, and South Africa's prime rate, which is no mortgage rate but what its home loans are priced from. A term is drawn on its own nation's chart only.

The kind of rate differs from nation to nation, so a level on one chart isn't the same measure as on another: survey averages of the rates offered in the U.S., the major banks' posted rates in Canada, quoted rates in the UK, a mean of the rates offered in Mexico and of those the banks publish in Switzerland, and averages of the rates on new loans in Germany, the other euro nations, Sweden, Poland, Czechia, Hungary, Romania, India and Brazil.

The prime rate is a term too, for Canada, the U.S. and South Africa: the base rate banks price variable loans from. Prime margin (points) draws it plus a margin, as in "Prime Rate + 0.50", which the legend shows; a negative margin is allowed. On South Africa's chart, whose home loans are said to be at "prime less 0.5" and the like, it draws such a loan's rate. Tracker margin (points) does the same for the UK's tracker mortgage, below.

## Canada

5y, ticked at the start, 3y and 1y: the major chartered banks' posted rates, weekly, the 5-year from 1975 (CMHC's rate from 1951 before it), the 3- and 1-year from 1980. 5y var.: the Bank of Canada's estimated 5-year variable rate, a brokers' average, from 2011-01-06. prime: the chartered banks' prime rate from 1975, drawn plus Prime margin.

- **5-year, 1951 to 1974: the CMHC rate.** Canada Mortgage and Housing Corporation's conventional mortgage lending rate for a 5-year term, monthly from 1951, Statistics Canada's table [34-10-0145](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3410014501). It is drawn only before the posted rate begins, so the program draws it from what it holds, without asking. At the join there is no jump: 11.88 in 1974-12, then 12.00.
- **5-, 3- and 1-year: the posted rates.** The major chartered banks' posted rates for conventional mortgages, weekly (Wednesdays): the 5-year from 1975-01-01 (V80691335), the 3- and 1-year from 1980-01-02 (V80691334, V80691333) ([Interest rates posted for selected products by the major chartered banks](https://www.bankofcanada.ca/rates/banking-and-financial-statistics/posted-interest-rates-offered-by-chartered-banks/)). The Bank of Canada typically publishes them on Wednesdays by 14:30 Eastern time. The legend says "(posted)".
- **5-year variable, from 2011-01-06: the estimated rate.** The Bank of Canada's estimated 5-year variable mortgage rate, weekly (Thursdays), an average of brokers' rates, as the series' code (BROKER_AVERAGE_5YR_VRM) says ([Canadian interest rates and monetary policy variables](https://www.bankofcanada.ca/rates/interest-rates/canadian-interest-rates/)); the legend says "(broker avg.)". It is missing for 28 days from 2013-05-30 and 14 days from 2014-12-04, breaks in the line.
- **Prime, from 1975: the chartered banks' prime rate.** Weekly (Wednesdays, V80691311), from the same page of posted rates. Each bank sets its own prime rate from its cost of funding, which the Bank of Canada's target for the overnight rate influences. It has stood 2.20 above the target on every Wednesday since 2020-03-11, and since 2022 it has moved with each change of the target by the next Wednesday. Valet has a Wednesday's value the day after (2026-10-21's by 12:32 Eastern time on the 22nd). So a change of the target after the prime's last Wednesday, in the Bank's series or announced ([Policy rates](?help=policy-rates)), is drawn on the prime rate from the day it takes effect, 2.20 above the target, named "Announced from" in the legend, until the prime's own series has it; from then the change is drawn from the Wednesday the series dates it by, as every earlier one is. If the prime no longer stands 2.20 above the target on its last Wednesday, nothing is carried, with a warning.

## The United States

30y, ticked at the start, and 15y: Freddie Mac's Primary Mortgage Market Survey on FRED, weekly, the 30-year from 1971-04-02, the 15-year from 1991-08-30. prime: the bank prime loan rate from the Federal Reserve's H.15, daily from 1955-08-04, drawn plus Prime margin.

- **30- and 15-year: Freddie Mac's survey.** The Primary Mortgage Market Survey ([PMMS](https://www.freddiemac.com/pmms)), read from FRED: the 30-year fixed rate from 1971-04-02 ([MORTGAGE30US](https://fred.stlouisfed.org/series/MORTGAGE30US)), the 15-year from 1991-08-30 ([MORTGAGE15US](https://fred.stlouisfed.org/series/MORTGAGE15US)), weekly. Freddie Mac publishes it each Thursday at noon Eastern time, the average of the rates on loans offered from the Thursday before through Wednesday. Since 2022-11-17 it has been based on the applications lenders across the country submit to Freddie Mac.
- **Prime, from 1955-08-04: the bank prime loan rate.** The rate posted by a majority of the top 25 insured U.S.-chartered commercial banks, daily, from the Federal Reserve's H.15 release ([DPRIME](https://fred.stlouisfed.org/series/DPRIME)).

## The United Kingdom

2y ticked at the start, the others offered beside it. 2y, 3y, 5y and SVR: the Bank of England's quoted rates, monthly from 1995-01, the SVR carried back to 1939-09 by the Bank's millennium dataset. tracker: Bank Rate plus Tracker margin (1.75 at the start), from 1997-01.

- **2-, 3- and 5-year fixed, and the standard variable rate, from 1995-01.** The Bank of England's quoted rates, monthly weighted averages of the rates offered to households ([Quoted household interest rates](https://www.bankofengland.co.uk/statistics/visual-summaries/quoted-household-interest-rates)): fixed for 2, 3 or 5 years on a loan of 75 % of the property's value (IUMBV34, IUMBV37, IUMBV42), and the standard variable rate a fixed rate reverts to (IUMTLMV). Each month is drawn from its first day. On 2026-10-28 the latest month was 2026-09.
- **The standard variable rate, 1939 to 1994: the millennium dataset.** The Bank of England's dataset ([Research datasets](https://www.bankofengland.co.uk/statistics/research-datasets)) has a spliced variable mortgage rate, monthly from 1939-09; it carries the standard variable rate back until the quoted rate begins. The line is labelled "Standard Variable Rate (SVR)" throughout.
- **Tracker, from 1997-01-01: Bank Rate plus a margin.** A tracker mortgage follows Bank Rate at a fixed margin, so the program draws Bank Rate ([Policy rates](?help=policy-rates)) plus Tracker margin (points), by default 1.75, from 1997-01, the first month of the Bank's quoted lifetime tracker rate (IUMBV24). That rate stood 1.71 above Bank Rate in its last month, 2025-03. A change of Bank Rate the Bank of England has announced but not yet put in its series is drawn on the tracker from the same day, as on Bank Rate.

## Germany

1–5y, 5–10y (ticked at the start) and over 10y: the ECB's rates on new loans to households in Germany for house purchase, monthly from 2003-01; before it the Bundesbank's older rates from 1982-06 for the first two, the ECB's estimates from 2000-01 for over 10y. variable, from 2000-01, is offered beside them.

- **Over 1 to 5 and over 5 to 10 years from 1982-06, over 10 years from 2000-01.** From 2003-01, the ECB's bank interest rate statistics for Germany: the rates on new loans to households for house purchase, by the period the rate is fixed for, monthly ([over 1 to 5](https://data.ecb.europa.eu/data/datasets/MIR/MIR.M.DE.B.A2C.I.R.A.2250.EUR.N), [over 5 to 10](https://data.ecb.europa.eu/data/datasets/MIR/MIR.M.DE.B.A2C.O.R.A.2250.EUR.N), [over 10](https://data.ecb.europa.eu/data/datasets/MIR/MIR.M.DE.B.A2C.P.R.A.2250.EUR.N)). The legend says "(new loans, avg.)". Each month is drawn from its first day. On 2026-10-28 the latest month was 2026-08.
- **Before 2003-01.** The ECB flags its figures for 2000-01 to 2002-12 as estimates. For the two shorter periods the program draws instead, from 1982-06 to 2002-12, the Bundesbank's older lending rate statistics: the effective rate on new mortgages fixed for [5 years](https://www.bundesbank.de/dynamic/action/en/statistics/time-series-databases/time-series-databases/759784/759784?tsId=BBIB1.M.DE.B.S.DNB.HYP.F05J.A.E1.11A) as over 1 to 5, and for [10 years](https://www.bundesbank.de/dynamic/action/en/statistics/time-series-databases/time-series-databases/759784/759784?tsId=BBIB1.M.DE.B.S.DNB.HYP.F10J.A.E1.11A) as over 5 to 10, each an average of what the banks reported in the two middle weeks of the month, including the banks of the new Länder from 1991-01. A rate fixed for one term is not a whole period's average and the two statistics were collected differently, so a small step remains at 2003-01: about 0.2 of a point on the first, 0.03 on the second, beyond that month's own fall. Over 10 years has no older figures. It begins with the ECB's estimates, which are the Bundesbank's 10-year rate plus 0.02 in all 36 months, so until 2003 it runs along the line of over 5 to 10.
- **Variable, from 2000-01.** The same statistics' rate on new loans at a variable rate or fixed for up to a year ([variable](https://data.ecb.europa.eu/data/datasets/MIR/MIR.M.DE.B.A2C.F.R.A.2250.EUR.N)), every month there, the ECB's estimates to 2002-12 as for the fixed periods. The legend says "Variable-Rate Mortgage (new loans, avg.)". It is offered beside the fixed periods, not ticked at the start, and drawn dash-dotted in the 1-year yield's colour. On the command line it is `var`: `--ger:mo:var,1-5`.

## France

1–5y, 5–10y and over 10y (ticked at the start): the ECB's rates on new loans to households in France for house purchase, by the period the rate is fixed for, monthly from 2000-01. variable, a variable rate or one fixed for up to a year, from 2000-01, is offered beside them.

- **Over 1 to 5, over 5 to 10 and over 10 years, from 2000-01.** The ECB's bank interest rate statistics for France, as Germany's: the rates on new loans to households for house purchase, by the period the rate is fixed for, monthly ([over 1 to 5](https://data.ecb.europa.eu/data/datasets/MIR/MIR.M.FR.B.A2C.I.R.A.2250.EUR.N), [over 5 to 10](https://data.ecb.europa.eu/data/datasets/MIR/MIR.M.FR.B.A2C.O.R.A.2250.EUR.N), [over 10](https://data.ecb.europa.eu/data/datasets/MIR/MIR.M.FR.B.A2C.P.R.A.2250.EUR.N)). The legend says "(new loans, avg.)". Each month is drawn from its first day. No older figures are joined.
- **Variable, from 2000-01.** The rate on new loans at a variable rate or fixed for up to a year ([variable](https://data.ecb.europa.eu/data/datasets/MIR/MIR.M.FR.B.A2C.F.R.A.2250.EUR.N)), every month there, offered beside the fixed periods as Germany's is: `--fr:mo:var`.

## Portugal

variable, ticked at the start: the ECB's rate on new loans to households in Portugal for house purchase at a variable rate or fixed for up to a year, monthly from 2000-01, no month missing. 1–5y and 5–10y from 2003-01 and over 10y from 2003-07 are offered; each misses 57 or 58 months and jumps by several points before 2013.

- **Variable, from 2000-01.** The same statistics for Portugal: the rate on new loans to households for house purchase at a variable rate or fixed for up to a year ([variable](https://data.ecb.europa.eu/data/datasets/MIR/MIR.M.PT.B.A2C.F.R.A.2250.EUR.N)), monthly, every month there. The legend says "Variable-Rate Mortgage (new loans, avg.)". It is ticked at the start, drawn dash-dotted in the 1-year yield's colour, as the fixed periods take the colour of their longest term.
- **Over 1 to 5 and over 5 to 10 years from 2003-01, over 10 years from 2003-07.** The fixed periods ([over 1 to 5](https://data.ecb.europa.eu/data/datasets/MIR/MIR.M.PT.B.A2C.I.R.A.2250.EUR.N), [over 5 to 10](https://data.ecb.europa.eu/data/datasets/MIR/MIR.M.PT.B.A2C.O.R.A.2250.EUR.N), [over 10](https://data.ecb.europa.eu/data/datasets/MIR/MIR.M.PT.B.A2C.P.R.A.2250.EUR.N)). Each misses 57 or 58 months, mostly before 2013, and jumps by up to several points from one month to the next before 2013 (8.7 points at most, over 5 to 10 in 2012-07), the over-10-year rate until 2015 too (measured 2026-11-22). On the command line the variable rate is `var`: `--pt:mo:var,1-5`.

## Italy

1–5y, 5–10y and over 10y (ticked at the start): the ECB's rates on new loans to households in Italy for house purchase, monthly, 1–5y and 5–10y from 2003-01, over 10y from 2000-01, none missing a month; the ECB flags over 10y's figures to 2002 as estimates. variable, from 2000-01, is offered beside them.

- **Over 1 to 5 and over 5 to 10 years from 2003-01, over 10 years from 2000-01.** The ECB's bank interest rate statistics for Italy, as Germany's and France's: the rates on new loans to households for house purchase, by the period the rate is fixed for, monthly ([over 1 to 5](https://data.ecb.europa.eu/data/datasets/MIR/MIR.M.IT.B.A2C.I.R.A.2250.EUR.N), [over 5 to 10](https://data.ecb.europa.eu/data/datasets/MIR/MIR.M.IT.B.A2C.O.R.A.2250.EUR.N), [over 10](https://data.ecb.europa.eu/data/datasets/MIR/MIR.M.IT.B.A2C.P.R.A.2250.EUR.N)), every month there. The legend says "(new loans, avg.)". Each month is drawn from its first day. Over 10y is ticked at the start. The ECB flags over 10 years' figures for 2000-01 to 2002-12 as estimates; no older figures are joined.
- **Variable, from 2000-01.** The rate on new loans at a variable rate or fixed for up to a year ([variable](https://data.ecb.europa.eu/data/datasets/MIR/MIR.M.IT.B.A2C.F.R.A.2250.EUR.N)), every month there, the ECB's estimates to 2002-12, offered beside the fixed periods as Germany's and France's are: `--it:mo:var`.

## Spain

variable, ticked at the start: the ECB's rate on new loans to households in Spain for house purchase at a variable rate or fixed for up to a year, monthly from 2000-01. 1–5y and 5–10y from 2000-01 and over 10y from 2003-01 are offered, 5–10y jumping by up to 2 points in a month. The ECB flags the figures before 2003 as estimates.

- **Variable, from 2000-01.** The ECB's bank interest rate statistics for Spain, as Germany's and France's: the rate on new loans to households for house purchase at a variable rate or fixed for up to a year ([variable](https://data.ecb.europa.eu/data/datasets/MIR/MIR.M.ES.B.A2C.F.R.A.2250.EUR.N)), monthly, every month there. The legend says "(new loans, avg.)". Each month is drawn from its first day. It is ticked at the start, as Portugal's is: it moves by under 1 point from one month to the next (0.86 at most, 2024-01). The ECB flags its figures for 2000-01 to 2002-12 as estimates; no older figures are joined.
- **Over 1 to 5 and over 5 to 10 years from 2000-01, over 10 years from 2003-01.** The rates by the period the rate is fixed for ([over 1 to 5](https://data.ecb.europa.eu/data/datasets/MIR/MIR.M.ES.B.A2C.I.R.A.2250.EUR.N), [over 5 to 10](https://data.ecb.europa.eu/data/datasets/MIR/MIR.M.ES.B.A2C.O.R.A.2250.EUR.N), [over 10](https://data.ecb.europa.eu/data/datasets/MIR/MIR.M.ES.B.A2C.P.R.A.2250.EUR.N)), every month there, offered beside the variable rate: `--es:mo:1-5,5-10,over10`. The rate over 5 to 10 years is the least steady, jumping by up to 2 points from one month to the next (2012-06).

## The Netherlands

1–5y, 5–10y (ticked at the start) and over 10y: the ECB's rates on new loans to households in the Netherlands for house purchase, monthly, 1–5y and 5–10y from 2000-01, over 10y from 2003-01, none missing a month. variable, from 2000-01, is offered beside them. The ECB flags the figures before 2003 as estimates.

- **Over 1 to 5 and over 5 to 10 years from 2000-01, over 10 years from 2003-01.** The ECB's bank interest rate statistics for the Netherlands, as Germany's and France's: the rates on new loans to households for house purchase by the period the rate is fixed for ([over 1 to 5](https://data.ecb.europa.eu/data/datasets/MIR/MIR.M.NL.B.A2C.I.R.A.2250.EUR.N), [over 5 to 10](https://data.ecb.europa.eu/data/datasets/MIR/MIR.M.NL.B.A2C.O.R.A.2250.EUR.N), [over 10](https://data.ecb.europa.eu/data/datasets/MIR/MIR.M.NL.B.A2C.P.R.A.2250.EUR.N)), monthly, every month there. The legend says "(new loans, avg.)". Each month is drawn from its first day. 5–10y is ticked at the start, as Germany's is; none moves by a point from one month to the next. The comparison chart's mortgage rate is the one over 5 to 10 years, the longest band complete from 2000. The ECB flags its figures for 2000-01 to 2002-12 as estimates; no older figures are joined.
- **Variable, from 2000-01.** The rate at a variable rate or fixed for up to a year ([variable](https://data.ecb.europa.eu/data/datasets/MIR/MIR.M.NL.B.A2C.F.R.A.2250.EUR.N)), every month there, offered beside them: `--nl:mo:var`. It moves by 0.58 point at most from one month to the next (2009-01).

## Japan

None. Japan's mortgage rates are published by the Japan Housing Finance Agency (its Flat 35 rates), a host the program does not ask; the comparison of mortgage rates leaves Japan off, with a note.

## Australia

None for now (Terry, 2026-12-01). The Reserve Bank's tables of lending rates carry other firms' data, CANSTAR's (F5) and APRA's (F6), which the Bank's terms leave to them; the comparison of mortgage rates leaves Australia off, with a note.

## Finland

variable, ticked at the start: the ECB's rate on new loans to households in Finland for house purchase, at a variable rate or one fixed for up to a year, monthly from 2000-01, none missing. 1–5y from 2000-01, 5–10y and over 10y from 2003-01 are offered beside it. The ECB flags the figures before 2003 as estimates.

- **The variable rate, from 2000-01.** The ECB's bank interest rate statistics for Finland, as Portugal's: the rate on new loans to households for house purchase at a variable rate or fixed for up to a year ([variable or up to 1 year](https://data.ecb.europa.eu/data/datasets/MIR/MIR.M.FI.B.A2C.F.R.A.2250.EUR.N)). It is what most Finnish borrowers take: 94% of new housing loans in January 2026 had a Euribor as their reference rate ([the Bank of Finland](https://www.suomenpankki.fi/en/statistics/statistical-news/mfi-balance-sheet/2026/average-interest-rate-on-housing-loans-has-levelled-off/)). The legend says "(new loans, avg.)". It moves by 0.91 points at most from one month to the next (2008-12), and is the comparison chart's mortgage rate for Finland.
- **The fixed rates.** The same statistics by the period the rate is fixed for: [over 1 to 5 years](https://data.ecb.europa.eu/data/datasets/MIR/MIR.M.FI.B.A2C.I.R.A.2250.EUR.N) from 2000-01, [over 5 to 10](https://data.ecb.europa.eu/data/datasets/MIR/MIR.M.FI.B.A2C.O.R.A.2250.EUR.N) and [over 10](https://data.ecb.europa.eu/data/datasets/MIR/MIR.M.FI.B.A2C.P.R.A.2250.EUR.N) from 2003-01, every month there. Few loans are made at them, and they jump about more: over 5 to 10 years by up to 1.57 points from one month to the next (2023-10).

## Ireland

variable and 1–5y (ticked at the start): the ECB's rates on new loans to households in Ireland for house purchase, at a variable rate or one fixed for up to a year, monthly from 2000-01, none missing, and at one fixed for over 1 to 5 years, 2000-01 to 2002-12 and again from 2017-07, its line broken between. 5–10y from 2017-07 is offered beside them; there is none for over 10 years. The ECB flags the figures before 2003 as estimates.

- **The variable rate, from 2000-01.** The ECB's bank interest rate statistics for Ireland, as Portugal's: the rate on new loans to households for house purchase at a variable rate or fixed for up to a year ([variable or up to 1 year](https://data.ecb.europa.eu/data/datasets/MIR/MIR.M.IE.B.A2C.F.R.A.2250.EUR.N)), the only band the ECB has for Ireland from 2003 to 2017-06. The legend says "(new loans, avg.)". It moves by 0.63 points at most from one month to the next (2009-04), and is the comparison chart's mortgage rate for Ireland, as the one without a gap.
- **Fixed for over 1 to 5 years.** The same statistics ([over 1 to 5 years](https://data.ecb.europa.eu/data/datasets/MIR/MIR.M.IE.B.A2C.I.R.A.2250.EUR.N)). It is what most borrowers take now: 94% of new mortgage agreements were at a fixed rate in October 2026 ([the Central Bank of Ireland](https://www.centralbank.ie/statistics/data-and-analysis/credit-and-banking-statistics/retail-interest-rates)), and worked out from the ECB's rate for all new loans and its three bands, about nine tenths of them were fixed for over 1 to 5 years.
- **Fixed for over 5 to 10 years, from 2017-07.** The same statistics ([over 5 to 10](https://data.ecb.europa.eu/data/datasets/MIR/MIR.M.IE.B.A2C.O.R.A.2250.EUR.N)), every month there. Few loans are made at it. The ECB has no series for over 10 years (measured 2026-12-10).

## Denmark

over 10y (ticked at the start) and 1–5y: the ECB's rates on new loans in kroner to households in Denmark for house purchase, at a rate fixed for over 10 years and at one fixed for over 1 to 5, monthly from 2003-01, none missing. variable and 5–10y, from 2003-01 too, are offered beside them.

Most Danish home loans come from mortgage banks, which sell bonds of the same terms to pay for them, so each rate follows its bonds' yield, plus the administration charge the borrower pays the bank (0.63% a year on loans fixed for over 10 years in October 2026). The ECB's figures count that charge in, and the ordinary banks' loans too: on average from 2013-10 they are within 0.09 point of the mortgage banks' own rates with the charge, in Statistics Denmark's table [DNRNURI](https://www.statbank.dk/DNRNURI), in each of the three fixed periods (measured 2026-12-10).

- **Fixed for over 10 years.** The ECB's bank interest rate statistics for Denmark ([over 10 years](https://data.ecb.europa.eu/data/datasets/MIR/MIR.M.DK.B.A2C.P.R.A.2250.DKK.N)): mostly the 30-year loan at a fixed rate, which the borrower may repay early, the largest part of the mortgage banks' new loans to households in every year from 2014 to 2024, and 31% of them in January to October 2026. It moves by 0.80 points at most from one month to the next (2022-10), and is the comparison chart's mortgage rate for Denmark. The legend says "(new loans, avg.)".
- **Fixed for over 1 to 5 years.** The same statistics ([over 1 to 5 years](https://data.ecb.europa.eu/data/datasets/MIR/MIR.M.DK.B.A2C.I.R.A.2250.DKK.N)): loans whose rate is set anew every three or five years, above all.
- **The variable rate.** A variable rate, or one fixed for up to a year ([variable or up to 1 year](https://data.ecb.europa.eu/data/datasets/MIR/MIR.M.DK.B.A2C.F.R.A.2250.DKK.N)). It jumps from month to month, by up to 1.94 points (2014-12), mostly before 2019: the cheaper mortgage banks' loans and the dearer ones of ordinary banks are averaged by how much of each was lent that month.
- **Fixed for over 5 to 10 years.** The same statistics ([over 5 to 10](https://data.ecb.europa.eu/data/datasets/MIR/MIR.M.DK.B.A2C.O.R.A.2250.DKK.N)). Few loans are made at it; it lacks June 2025 and June 2026, where its line breaks.

## Norway

variable, ticked at the start: Statistics Norway's rate on new loans to households secured on dwellings, at a floating rate (fixed for up to 3 months), monthly from 2013-12, none missing (table [10748](https://www.ssb.no/en/statbank/table/10748)). 1–3y, 3–5y and over 5y, the rates fixed for 1 to 3 years, 3 to 5 years and over 5 years, from 2013-12 too, are offered beside it, Norway's own periods (`1-3`, `3-5`, `over5`).

Almost all new home loans in Norway are at a floating rate: the rate on all new loans secured on dwellings has stood within 0.12 point of the floating one in every month from 2013-12 (measured 2026-12-15). Each is an average over the banks' and mortgage companies' new loans that month, repayment loans and credit lines together. The ECB publishes no Norwegian rates.

- **Floating.** Fixed for up to 3 months. It moves by 0.54 points at most from one month to the next (2020-04), and is the comparison chart's mortgage rate for Norway. The legend says "(new loans, avg.)".
- **Fixed for 1 to 3 years, 3 to 5 years, over 5 years.** The same table's other periods, each coloured as the yield of its top (the 3-, 5- and 10-year). Over 5 years has stood 0.21 point above 3 to 5 years on average. The table's rate fixed for 3 to 12 months stopped in 2017-06 and is not drawn.

## South Korea

None. The Bank of Korea publishes the rate on households' housing loans in its own statistics service, a host the program does not ask, and the IMF's lending rate for South Korea is of loans of every kind; the comparison of mortgage rates leaves South Korea off, with a note.

## India

new loans, ticked at the start: the average rate of the scheduled commercial banks on new housing loans in rupees, weighted by the amounts sanctioned in the month, monthly from 2020-04, whatever period the rate is fixed for (`new`). It is the comparison chart's mortgage rate for India.

The Reserve Bank of India's, from [its monthly release of lending and deposit rates](https://www.rbi.org.in/Scripts/Pr_DataRelease.aspx?SectionID=369&DateFilter=Year) (table 9 of its workbook, fresh rupee loans sanctioned, housing), as the program's daily job reads it. 7.72% in 2026-10; at its lowest 7.01% in 2022-03, at its highest 9.02% in 2023-03, and it has never moved by 0.5 point from one month to the next. The last months are provisional. Earlier figures are of loans of every kind together, so none is drawn before 2020-04.

## China

None: no rate on loans for buying a home is on a source a program may read, the People's Bank of China publishing it on a site that doesn't let programs in. The rate drawn as China's [lending rate](?help=policy-rates) is for one-year loans. The comparison of mortgage rates leaves China off, with a note.

## Mexico

15y, ticked at the start: the mean of the rates lenders offer on a loan of 15 years at a fixed rate, by month from 2004-12, Banco de México's (<https://www.banxico.org.mx>, series SF43426), from its own search page for mortgages: 11.29% in 2026-10, 14.15% at its highest (2004-12), 9.93% at its lowest (2020-10).

⚠ It is a simple mean of offers, not of loans made, by banks and other regulated lenders, for one case: a loan of 800,000 pesos on a home of 1,000,000 in Mexico City. In 2026-10 the offer of the lowest cost had a rate of 9.0%, that of the highest 21.1%. The legend says so: "15-Year Mortgage (rates offered, avg.)". 2026-10's was the last one out on 2026-12-24. It shares its term with the U.S.' 15-year, a survey's average, drawn in the same colour on each one's chart; the comparison of mortgage rates draws Mexico's beside the others' headline rates.

## South Africa

No mortgage rate: the South African Reserve Bank has one, on a site a program may not read. The prime lending rate is drawn in its place, under its own name, dotted, and ticked at the start: the rate the banks price home loans and other variable loans from, a loan at prime plus or minus so many points. 10.75% since 2026-09-25, 25.50% at its highest (1998-08 and 09), 5.50% at its lowest (from 1962-12).

- **1957-01 to 2001-08: the IMF's figure for the end of each month** ([ZAF.MFS162_RT_PT_A_PT.M](https://api.imf.org/external/sdmx/2.1/data/IMF.STA,MFS_IR/ZAF.MFS162_RT_PT_A_PT.M)).
- **⚠ From 2001-09-05: worked out by the program, day by day**, as the repo rate ([Policy rates](?help=policy-rates)) plus 3.50 points. No source it may ask publishes the prime rate by the day. The IMF's figure is exactly that at the end of all 302 months from 2001-09 to 2026-10. At every drawing the program compares the two again, and from the first month that differs it draws the IMF's own months, with a note in the message log.
- **On the comparison chart** South Africa is left off the mortgage rates, with a note, since a prime rate isn't what is charged on a home loan.

## Brazil

new loans, ticked at the start: the mean rate of every new loan to persons for housing, weighted by the amounts lent, monthly from 2011-03, whatever its term and however its rate is set (`new`): 10.69% in 2026-10. It is the comparison chart's mortgage rate for Brazil. From Banco Central do Brasil ([series 20774](https://api.bcb.gov.br/dados/serie/bcdata.sgs.20774/dados?formato=json)), under the Open Database License.

⚠ Most of it is lent at rates the state regulates. In 2026-10 those loans averaged 10.26% and the ones at market rates 14.05%, so about nine tenths of the money went out at regulated rates (worked out from where the mean lies between the two). So the line moves less than the policy rate: it was 3.06 points under it in 2026-10, under it in 127 of the 188 months, and above it in all but one from 2017-09 to 2022-01, when the policy rate was at 9.25% or under. It was at its highest, 11.56%, in 2026-03 and at its lowest, 6.64%, in 2021-05.

## Switzerland

10y, ticked at the start, 2y, 3y, 5y and variable: the mean of the rates the banks publish for a new mortgage, by the month, the Swiss National Bank's ([zikrepro](https://data.snb.ch/en/topics/ziredev/cube/zikrepro)). The 10-year is the comparison chart's mortgage rate for Switzerland too. In 2026-10: 1.67% fixed for 2 years, 1.79 for 3, 1.91 for 5, 2.09 for 10, and 2.79% variable.

- **⚠ Asked, not agreed on.** They are the rates the banks publish, the reason the legend says "published rates, avg."; what a borrower settles on isn't in them.
- **Fixed, from 2007-12.** Each month's figure is that of its end, drawn across the month. The 10-year was at its highest, 4.70%, in 2008-06 and at its lowest, 1.20%, in 2020-02: it never went below zero, as the Confederation's 10-year did.
- **Variable, from 1980-01.** 7.99% at its highest (1991-02). ⚠ It has hardly moved since 2009, between 2.6 and 3.0%, while the policy rate went from 0.5 to -0.75 and up to 1.75.
- **A month's figures come out a month after its end:** 2026-10's on 2026-12-01.

## Sweden

variable, ticked at the start: the ECB's rate on new loans in kronor to households in Sweden for house purchase, at a variable rate or one fixed for up to a year, monthly from 2005-08, none missing. 1–5y and 5–10y, the rates fixed for over 1 to 5 and for over 5 to 10 years, from 2005-08 too, are offered beside it. In 2026-10: 2.77% variable, 3.51% over 1 to 5 years, 3.78% over 5 to 10.

- **The variable rate** ([variable or up to 1 year](https://data.ecb.europa.eu/data/datasets/MIR/MIR.M.SE.B.A2C.F.R.A.2250.SEK.N)): 89 % of new loans by amount in 2026, so it is the comparison chart's mortgage rate for Sweden. 6.08% at its highest (2008-09) and 1.35% at its lowest (2021-11). It moves by 1.66 points at most from one month to the next (2008-12). The legend says "(new loans, avg.)".
- **Fixed for over 1 to 5 years** ([over 1 to 5 years](https://data.ecb.europa.eu/data/datasets/MIR/MIR.M.SE.B.A2C.I.R.A.2250.SEK.N)): 11 % of new loans.
- **⚠ Fixed for over 5 to 10 years** ([over 5 to 10](https://data.ecb.europa.eu/data/datasets/MIR/MIR.M.SE.B.A2C.O.R.A.2250.SEK.N)): under 1 % of new loans, so it is an average of few.
- **Over 10 years: none.** The ECB's rate for Sweden ended in 2010-07.

## New Zealand

None. The Reserve Bank of New Zealand publishes the rates on new home loans on its own site, which asks programs like the one that wrote this chart not to read it. The IMF has a "lending rate" for New Zealand, which it doesn't say is for homes and which ends in zeros. The comparison of mortgage rates leaves New Zealand off, with a note.

## Iceland

None. The IMF has a "lending rate" for Iceland, which is the banks' average on all their loans, not on homes. The comparison of mortgage rates leaves Iceland off, with a note.

## Poland

1–5y, ticked at the start, and variable: the ECB's rates on new loans in złotys to households in Poland for house purchase, those fixed for over 1 to 5 years, and variable or fixed for up to a year. ⚠ The first is drawn from 2021-05 alone (below); the second is monthly from 2005-01, none missing. In 2026-10: 6.13% over 1 to 5 years, 5.74% variable.

- **Fixed for over 1 to 5 years** ([over 1 to 5 years](https://data.ecb.europa.eu/data/datasets/MIR/MIR.M.PL.B.A2C.I.R.A.2250.PLN.N)): 58 % of new loans by amount in the year to 2026-10, so it is the comparison chart's mortgage rate for Poland. 9.10% at its highest (2022-11) and 2.92% at its lowest (2021-11). It moves by 1.59 points at most from one month to the next (2021-12). The legend says "(new loans, avg.)".
- **⚠ Not before 2021-05.** The ECB's figures begin in 2005-01, but of the 196 months to 2021-04 they lack 144, and those there are jump by up to 4.8 points from one to the next, being averages of few loans. The program leaves them out.
- **The variable rate** ([variable or up to 1 year](https://data.ecb.europa.eu/data/datasets/MIR/MIR.M.PL.B.A2C.F.R.A.2250.PLN.N)): 31 % of new loans. 9.64% at its highest (2022-11), 2.79% at its lowest (2021-02).
- **Over 5 years: not offered.** 11 % of new loans are fixed for over 5 to 10 years and next to none for longer, and the ECB has no figure for most months since 2016.

## Czechia

1–5y, ticked at the start, 5–10y, over 10y and variable: the ECB's rates on new loans in koruny to households in Czechia for house purchase, those fixed for over 1 to 5 years, over 5 to 10 and over 10, and variable or fixed for up to a year, monthly from 2006-01. In 2026-10: 5.18% over 1 to 5 years, 4.24% over 5 to 10, 6.53% over 10, 5.08% variable.

- **Fixed for over 1 to 5 years** ([over 1 to 5 years](https://data.ecb.europa.eu/data/datasets/MIR/MIR.M.CZ.B.A2C.I.R.A.2250.CZK.N)): 90 % of new loans by amount in the year to 2026-10, so it is the comparison chart's mortgage rate for Czechia. 5.73% at its highest (2009-01) and 2.09% at its lowest (2021-01). It moves by 0.35 points at most from one month to the next (2022-01). The legend says "(new loans, avg.)".
- **The variable rate** ([variable or up to 1 year](https://data.ecb.europa.eu/data/datasets/MIR/MIR.M.CZ.B.A2C.F.R.A.2250.CZK.N)): 5 % of new loans, 7.40% at its highest (2023-03).
- **Fixed for over 5 to 10 years** ([over 5 to 10](https://data.ecb.europa.eu/data/datasets/MIR/MIR.M.CZ.B.A2C.O.R.A.2250.CZK.N)): 4 % of new loans.
- **⚠ Fixed for over 10 years** ([over 10 years](https://data.ecb.europa.eu/data/datasets/MIR/MIR.M.CZ.B.A2C.P.R.A.2250.CZK.N)): 1 % of new loans, so it is an average of few. 41 months between 2010-09 and 2015-01 are missing, and it jumped by 2.02 points in 2026-05.

## Hungary

1–5y, ticked at the start, 5–10y, over 10y and variable: the ECB's rates on new loans in forints to households in Hungary for house purchase, those fixed for over 1 to 5 years, over 5 to 10 and over 10, and variable or fixed for up to a year, monthly from 2010-01. In 2026-10: 7.00% over 1 to 5 years, 6.06% over 5 to 10, 6.61% over 10, 7.04% variable.

- **Fixed for over 1 to 5 years** ([over 1 to 5 years](https://data.ecb.europa.eu/data/datasets/MIR/MIR.M.HU.B.A2C.I.R.A.2250.HUF.N)): 71 % of new loans by amount in the year to 2026-10, so it is the comparison chart's mortgage rate for Hungary. 16.41% at its highest (2023-01) and 3.90% at its lowest (2019-12). It moves by 2.60 points at most from one month to the next (2024-03). The legend says "(new loans, avg.)".
- **The variable rate** ([variable or up to 1 year](https://data.ecb.europa.eu/data/datasets/MIR/MIR.M.HU.B.A2C.F.R.A.2250.HUF.N)): 8 % of new loans. 12.55% at its highest (2012-04), 2.82% at its lowest (2018-12).
- **⚠ Fixed for over 5 to 10 years** ([over 5 to 10](https://data.ecb.europa.eu/data/datasets/MIR/MIR.M.HU.B.A2C.O.R.A.2250.HUF.N)), 13 % of new loans, **and for over 10** ([over 10 years](https://data.ecb.europa.eu/data/datasets/MIR/MIR.M.HU.B.A2C.P.R.A.2250.HUF.N)), 8 %: both jump about in 2010 and 2011, the first up to 19.3% (2010-06), the second down to 0.2% (2010-11). They are drawn as published. The second lacks 2013-09 and 2013-10.

## Romania

1–5y, ticked at the start, and variable: the ECB's rates on new loans in lei to households in Romania for house purchase, those fixed for over 1 to 5 years, and variable or fixed for up to a year, monthly from 2007-01. In 2026-10: 5.44% over 1 to 5 years, 6.22% variable.

- **Fixed for over 1 to 5 years** ([over 1 to 5 years](https://data.ecb.europa.eu/data/datasets/MIR/MIR.M.RO.B.A2C.I.R.A.2250.RON.N)): 72 % of new loans by amount in the year to 2026-10, so it is the comparison chart's mortgage rate for Romania. 15.06% at its highest (2010-07) and 4.10% at its lowest (2022-01). The legend says "(new loans, avg.)". ⚠ Seven months are missing: 2010-02 to 2010-05, 2011-12, 2012-07 and 2017-01. In 2009 and 2010 it jumps by up to 5.7 points from one month to the next (2010-08).
- **The variable rate** ([variable or up to 1 year](https://data.ecb.europa.eu/data/datasets/MIR/MIR.M.RO.B.A2C.F.R.A.2250.RON.N)): 23 % of new loans, none missing. 12.99% at its highest (2009-09), 3.16% at its lowest (2016-04).
- **Over 5 years: not offered.** The ECB's rate for over 5 to 10 years ended in 2023-08; that for over 10 years, 5 % of new loans, lacks 95 of its 238 months.

## The European Union

None. The European Central Bank's averages of banks' mortgage rates are the euro area's, not the Union's. The comparison of mortgage rates leaves the Union off, with a note.

## How the program keeps these figures

Each source's figures are kept in the program as the source published them. A job on GitHub asks every live source each day and adds the new figures; a revision of older ones waits for review before it is taken. When a chart is drawn, the program takes only the newest figures from each source and draws the older ones from what it holds: those from 24 months before the last figure it holds where the source revises its figures (GDP, debt, interest, population and the mortgage rates from surveys), from two months before where it doesn't (the yields, and the rates that are set or traded). If a source doesn't answer, the chart is drawn from what the program holds, with a warning naming the source and its last date. Statistics Canada is checked once a day: on a day it doesn't answer, it is asked nothing more until the next day in Ottawa, and where another source publishes the same figures (the consumer price index at the Bank of Canada, GDP in the IMF's copy at FRED, interest, consolidated and federal, at the IMF itself), that source's newer figures follow Statistics Canada's last, and the warning names them. The sources that have stopped (Statistics Canada's old tables, Historical Statistics of Canada, the Bank of Canada's historical tables, the Bank of England's dataset, and the series the Federal Reserve, the Bundesbank and the ECB no longer update) are kept as they were last published, and asked nothing.

The ECB's rates are asked for only once a month newer than those the program holds can be out, about five weeks after that month ends, and then every nation's in one request: on some days the ECB takes up to a minute to answer, or does not. Until then a chart draws them from what the program holds, brought up to date each day.

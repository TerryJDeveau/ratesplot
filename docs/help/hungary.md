# Hungary

Hungary's chart is drawn only when it is asked for: while its box is ticked, or when the command line names it, `--nations:hu` (or `hun`) alone or with others, as in `--nations:ca,us,hu`. Its amounts are in Hungarian forints (Ft), its rates in percent a year. Hungary is in the European Union but not in the euro area: it has kept the forint, and its central bank, the Magyar Nemzeti Bank, sets its own rates. This page says what the chart holds for Hungary; the page of each curve, linked below, gives its sources in full.

## Whose figures these are

- **The bond and bill yields from 2002-01-03 are from Hungary's Government Debt Management Agency** (Államadósság Kezelő Központ, ÁKK): its benchmark yields of [2002 to 2021](https://documents.akk.hu/history/BENCHMARK_2021.xlsx) and [since 2022](https://documents.akk.hu/history/BENCHMARK.xlsx). Its [terms, in Hungarian](https://www.akk.hu/hu/jogi-nyilatkozatok), forbid only a use that doesn't name the source.
- **The yields before 2002, at month ends, and the overnight rate from 2002-01-02, HUFONIA, are from the Magyar Nemzeti Bank**: [its table of the ÁKK's yields](https://statisztika.mnb.hu/timeseries/en0904_benchmark.xls) and [HUFONIA](https://www.mnb.hu/letoltes/hufonia.xls). Its [terms](https://www.mnb.hu/en/the-central-bank/practical-issues/disclaimer) let the information on its site be distributed freely, unchanged, the source named.
- **The rest** are Eurostat's, the European Central Bank's (ECB), the Bank for International Settlements' (BIS), the International Monetary Fund's (IMF) and, on FRED, the OECD's and the BIS's; each curve's page says whose.

The message log names the ÁKK or the Magyar Nemzeti Bank when a chart draws from it, and a data file or a picture saved from the chart does too. A figure the program works out from theirs, such as a spread, is the program's, not theirs.

**No chart asks either of them for anything.** A job run once a day asks for the newest workbooks and keeps a copy, and the charts are drawn from that copy. The one that comes with the program is brought up to date from GitHub as a chart is drawn.

## The inflation target from 2028

The Magyar Nemzeti Bank aims at a rise in prices of 3% a year. In September 2026 it decided on 2.5% from 2028-01-01 ([its page](https://www.mnb.hu/en/monetary-policy/monetary-policy-framework/inflation-targeting)). A yield less later inflation takes the years still to come at 3% to the end of 2027 and at 2.5% after it, and says so: "Years to come at the 3% target, 2.5% from 2028". A yield less the target takes each day's own target, so it is less 3% today.

## What the chart draws

At the start it draws the 10-year bond yield, the policy rate, the mortgage rate fixed for over 1 to 5 years and inflation on the left, each with its latest value at its end; GDP, debt and interest on the right axis, other yields and mortgage rates, the overnight rate, yield spreads, the price index or the population when they are ticked.

- [TTM nominal GDP](?help=gdp), from the end of 1995 the sum of four quarters of gross domestic product at current prices, not seasonally adjusted, Eurostat's: Ft 90,449 billion in the year to 2026-Q3. Before it, from 1980, the IMF's figure for each year.
- [Aggregate public debt](?help=debt), by the quarter from the end of 1969: general government gross debt, Eurostat's from 1995-Q1 and before it the BIS's, as FRED copies it: Ft 67,864 billion in 2026-Q2, 76 % of GDP. At market value too, the BIS's, from 1969-Q4, when ticked under Aggregate debts.
- [TTM interest outlays](?help=interest), from 1995: general government's, Eurostat's: Ft 3,351 billion in the year to 2026-Q2, 3.7 % of GDP.
- [Debt and interest by level](?help=levels): central or local government instead of the total, the debt by the quarter from 1995, the interest by the year from 1995. Hungary has no state level.
- [Balance of payments](?help=payments), from 1995: Eurostat's, not seasonally adjusted: the current account's credits and debits, or exports and imports of goods and services. The four-quarter sums begin at the end of 1995.
- [Listed companies' value](?help=listed-companies), from 1990: the OECD's financial balance sheets: the listed shares of the companies resident in Hungary, by the quarter from 1998-12, by the year before it.
- [Bond yields](?help=yields): bills of 3, 6 and 12 months and bonds of 3, 5 and 10 years, daily from 2002-01-03, and 20 years from 2020-05-20: 5.34% at 10 years on 2026-12-23. ⚠ Before 2002 they are the yields at each month's end, a step a month, from 1997-02, the 10-year from 1999-01.
- [Yields less the inflation target](?help=yields): t5 and t10 from the end of 2001, t20 from 2020-05-20.
- [Yields less later inflation](?help=yields): i5, i10 and i20, the years still to come at the targets above.
- [Yield spreads](?help=spreads): 10y–3m, ticked at the start, since there is no 2-year; 10y–5y, 20y–10y and 20y–5y.
- [Policy rate](?help=policy-rates), from 1987-01-02: the Magyar Nemzeti Bank's: 5.5% since 2026-08-26. The overnight rate is a box beside it: by the month from 1993-01, and HUFONIA by the day from 2002-01-02.
- [Mortgage rates](?help=mortgages), monthly from 2010-01: the ECB's rates on new loans in forints to households in Hungary for house purchase: the one fixed for over 1 to 5 years, ticked at the start, 7.00% in 2026-10; the variable rate, and those fixed for over 5 to 10 and for over 10 years.
- [Inflation](?help=inflation), from 1981-01: the 12-month rise of consumer prices, Eurostat's harmonised index from 1996 and the national index before it, scaled to it: 2.6% in 2026-11.
- [Per capita](?help=per-capita): divided by the population the Population box draws, so from 1995.
- [Inflation adjusted](?help=constant-prices): at the consumer prices of one month, by the same index, from 1980-01.
- [Price index (CPI)](?help=price-index): the harmonised index from 1996-01, 2025 = 100, and before it, from 1980-01, the national index, scaled to it; unadjusted; no seasonally adjusted index is offered.
- [Population](?help=population): Eurostat's quarterly figures from 1995: 9.46 million in 2026-Q3. Its density is on [the Compare tab](?help=compare).
- [Share prices](?help=share-prices), from 1991-01: the nation's index, by the month, from the OECD.
- [Latest values](?help=latest-values): no quotes during the day for Hungary; its yields end with the last working day the daily job has read.

## What this chart leaves out

- **The 15-year yield**, which the ÁKK publishes: the program has no such term.
- **Yields of 2 and 7 years.** Neither source has them.
- **Yields between the month ends before 2002.** The ÁKK's days begin on 2002-01-03.

## Its own controls

Under Hungary's chart in the window, and under "Hungary only" on the page, are the controls that set its chart alone: its yields and spreads, the policy rates and mortgage terms it draws, its debt at face value or market value or both under Aggregate debts, its levels of government, and the [limits of its axes](?help=limits): Min and Max on the left, Top and Bottom on the right, in Ft unless another currency is named by its code (USD200b). On the command line each is written after Hungary's prefix, `--hu:` or `--hun:`, as in `--hu:max:12`.

## The other nations

[Canada](?help=canada), [the United States](?help=united-states), [the United Kingdom](?help=united-kingdom), [Germany](?help=germany), [France](?help=france), [Portugal](?help=portugal), [Italy](?help=italy), [Spain](?help=spain), [the Netherlands](?help=netherlands), [Japan](?help=japan), [Australia](?help=australia), [Finland](?help=finland), [Ireland](?help=ireland), [Denmark](?help=denmark), [Norway](?help=norway), [South Korea](?help=south-korea), [India](?help=india), [China](?help=china), [Mexico](?help=mexico), [South Africa](?help=south-africa), [Brazil](?help=brazil), [Switzerland](?help=switzerland), [Sweden](?help=sweden), [New Zealand](?help=new-zealand), [Iceland](?help=iceland), [Poland](?help=poland), [Czechia](?help=czechia), [Romania](?help=romania), [the European Union](?help=european-union).

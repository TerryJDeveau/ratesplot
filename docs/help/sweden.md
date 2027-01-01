# Sweden

Sweden's chart is drawn only when it is asked for: while its box is ticked, or when the command line names it, `--nations:se` (or `swe`) alone or with others, as in `--nations:ca,us,se`. Its amounts are in Swedish kronor (SKr), its rates in percent a year. Sweden is in the European Union but not in the euro area: it has kept the krona, and its central bank, the Riksbank, sets its own rates. This page says what the chart holds for Sweden; the page of each curve, linked below, gives its sources in full.

## Whose figures these are

- **The bond and bill yields, the policy rate and the overnight rate are from Sveriges Riksbank**: its [interest rates and exchange rates](https://www.riksbank.se/en-gb/statistics/interest-rates-and-exchange-rates/) and [SWESTR](https://www.riksbank.se/en-gb/statistics/swestr/). Its terms let the first be [used and adapted freely](https://www.riksbank.se/en-gb/statistics/interest-rates-and-exchange-rates/retrieving-interest-rates-and-exchange-rates-via-api/faq--the-api-for-interest-rates-and-exchange-rates/), the Riksbank named as the source. SWESTR, whose administrator the Riksbank is, comes under [conditions of its own](https://www.riksbank.se/en-gb/statistics/swestr/conditions-for-use-and-re-publishing/), which allow the same. A figure the program works out from them, such as a spread, is the program's, not the Riksbank's. The message log names the Riksbank when a chart draws from it, and a data file or a picture saved from the chart does too.
- **The rest** are Eurostat's, the ECB's, the IMF's and, on FRED, the OECD's and the Federal Reserve's; each curve's page says whose.

**No chart asks the Riksbank for anything.** It answers five requests a minute from one address, and everyone who opens the web page shares the page's. So a job run once a day asks for each series' newest days and keeps a copy, and the charts are drawn from that copy. The one that comes with the program is brought up to date from GitHub as a chart is drawn.

## The krona's defence in 1992

In September 1992, while the krona was tied to the ecu and under attack, the Riksbank put its marginal rate up to 75% on 09-10 and to 500% from 09-17 to 09-20. It let the krona float on 1992-11-19. The 1-month bill stood at 99% and the 3-month at 35. They are drawn as published, so a chart with the policy rate that begins before then has a yield axis up to 500%, on which every other line lies flat. A Max on the left keeps the peak off the chart: `--swe:max:16`.

## What the chart draws

At the start it draws the 10-year bond yield, the policy rate, the variable mortgage rate and inflation on the left, each with its latest value at its end; GDP, debt and interest on the right axis, other yields and mortgage rates, yield spreads, the price index or the population when they are ticked.

- [TTM nominal GDP](?help=gdp), from the end of 1993 the sum of four quarters of gross domestic product at current prices, not seasonally adjusted, Eurostat's: SKr 6,871 billion in the year to 2026-Q3. Before it, from 1980, the IMF's figure for each year.
- [Aggregate public debt](?help=debt), from the end of 1995: general government consolidated gross debt, the ECB's year end, then Eurostat's quarters from 1996-Q1: SKr 2,396 billion in 2026-Q2, 35 % of GDP. At market value too, the BIS's, from 1996-Q1, when ticked under Aggregate debts.
- [TTM interest outlays](?help=interest), from the end of 1995: general government's, four quarters' sums, Eurostat's: SKr 40.5 billion in the year to 2026-Q2, 0.6 % of GDP.
- [Debt and interest by level](?help=levels): central or local government instead of the total, both by the quarter. Sweden has no state level.
- [Balance of payments](?help=payments), from 1992: Eurostat's, by quarter, not seasonally adjusted, in kronor: the current account's credits and debits, or exports and imports of goods and services. The four-quarter sums begin at the end of 1992.
- [Listed companies' value](?help=listed-companies), from 1995: the OECD's financial balance sheets: the listed shares of the companies resident in Sweden, by the quarter from 1998-12, by the year before it.
- [Bond yields](?help=yields), daily: the state's bonds of 5 years from 1985-01-02 and of 2, 7 and 10 years from January 1987, its bills of 1 and 3 months from 1983-01-03 and 6 months from 1984-01-02: 3.002% at 10 years on 2026-12-23. ⚠ None of any term from 1990-01-25 to 02-18, a break in every line. Every term has been below zero, the 10-year from 2019 to 2020, at -0.514% at its lowest (2020-03-09).
- [Yields less the inflation target](?help=yields): 5, 7 and 10 years, from 1995-01-01, when the Riksbank's target of 2% began to apply.
- [Yield spreads](?help=spreads): 10y–2y, 10y–3m, 2y–3m, 5y–2y and 10y–5y.
- [Policy rate](?help=policy-rates), from 1907-11-11: the Riksbank's discount rate, its marginal rate from 1987, and its policy rate from 1994-06-01: 2% since 2026-11-11. Its overnight rate, SWESTR, from 2021-09-01.
- [Mortgage rates](?help=mortgages), monthly from 2005-08: the ECB's rates on new loans in kronor to households in Sweden for house purchase: the variable rate, ticked at the start, 2.77% in 2026-10; and those fixed for over 1 to 5 and over 5 to 10 years.
- [Inflation](?help=inflation), from 1956-01: the 12-month rise of Sweden's consumer prices, Eurostat's harmonised index from 1996 and the national index before it, scaled to it: 1.6% in 2026-11. ⚠ The harmonised index leaves out mortgage interest, as the index the Riksbank's target is set on does.
- [Per capita](?help=per-capita): divided by the population the Population box draws.
- [Inflation adjusted](?help=constant-prices): at the consumer prices of one month, by the same index, from 1955-01.
- [Price index (CPI)](?help=price-index): Eurostat's harmonised index of consumer prices for Sweden from 1996-01, 2025 = 100, and before it, from 1955-01, the national index as the OECD published it, scaled to it; unadjusted; no seasonally adjusted index is offered.
- [Population](?help=population): Eurostat's quarterly figures from 1993: 10.7 million in 2026-Q3. Its density is on [the Compare tab](?help=compare).
- [Share prices](?help=share-prices), from 1950-01: the nation's index, by the month, from the OECD.
- [Latest values](?help=latest-values): no quotes during the day for Sweden; its yields end with the working day before.

## What this chart leaves out

- **Yields over ten years.** The Riksbank publishes none.
- **An overnight rate before 2021-09.** What it published until 2020 was STIBOR's shortest rate, one at which banks offered to lend, not what they paid, and another body's.
- **The months of the balance of payments.** Eurostat has them from 2008, but the current account's three months add up to as much as 2.3 % more or less than their quarter, so only the quarters are drawn.

## Its own controls

Under Sweden's chart in the window, and under "Sweden only" on the page, are the controls that set its chart alone: the policy rates and mortgage terms it draws, its debt at face value or market value or both under Aggregate debts, its levels of government, and the [limits of its axes](?help=limits): Min and Max on the left, Top and Bottom on the right, in SKr unless another currency is named by its code (USD600b). On the command line each is written after Sweden's prefix, `--swe:`, as in `--swe:max:8`; `se` names it in `--nations` alone, since `--se` begins `--settings`.

## The other nations

[Canada](?help=canada), [the United States](?help=united-states), [the United Kingdom](?help=united-kingdom), [Germany](?help=germany), [France](?help=france), [Portugal](?help=portugal), [Italy](?help=italy), [Spain](?help=spain), [the Netherlands](?help=netherlands), [Japan](?help=japan), [Australia](?help=australia), [Finland](?help=finland), [Ireland](?help=ireland), [Denmark](?help=denmark), [Norway](?help=norway), [South Korea](?help=south-korea), [India](?help=india), [China](?help=china), [Mexico](?help=mexico), [South Africa](?help=south-africa), [Brazil](?help=brazil), [Switzerland](?help=switzerland), [New Zealand](?help=new-zealand), [Iceland](?help=iceland), [Poland](?help=poland), [Czechia](?help=czechia), [Hungary](?help=hungary), [Romania](?help=romania), [the European Union](?help=european-union).

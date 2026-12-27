# Finland

Finland's chart is drawn only when it is asked for: while its box is ticked, or when the command line names it, `--nations:fi` (or `fin`) alone or with others, as in `--nations:ca,us,fi`. Its amounts are in euros (€), its rates in percent a year. Figures before 1999 are Finnish markkas converted to euros at 5.94573, as the ECB and Eurostat publish them in national currency. This page says what the chart holds for Finland; the page of each curve, linked below, gives its sources in full.

## What the chart draws

At the start it draws the 10-year bond yield, the policy rate, inflation and the variable mortgage rate on the left, each with its latest value at its end; GDP, debt and interest on the right axis, other yields and mortgage rates, yield spreads, the price index or the population when they are ticked.

- [TTM nominal GDP](?help=gdp), from 1990: four-quarter sums of Eurostat's quarterly national accounts at current prices.
- [Aggregate public debt](?help=debt), from 1995: general government consolidated gross debt, the ECB's year ends 1995 to 1999, then Eurostat's quarters from 2000-Q1.
- [TTM interest outlays](?help=interest), from 1999: four-quarter sums of general government interest payable, Eurostat's quarters from 1999-Q1.
- [Balance of payments](?help=payments), from 1995-Q1: Eurostat's quarterly balance of payments, not seasonally adjusted, then its monthly figures for the quarters after the last one published: the current account's credits and debits, or exports and imports of goods and services.
- [Debt and interest by level](?help=levels): the debt and interest of central or local government instead of the total, from Eurostat's figures by subsector: the debt quarterly from 2000, the interest yearly from 1975 (each year's at its last day). Finland has no state level; its social security funds are no level of the chart. In 2026-Q2 central government owed €220 billion and local government €40 billion, of a total of €260 billion. Local government's interest rises from €188 million in 2022 to €755 million in 2023, Eurostat's yearly figures.
- [Bond yields](?help=yields), from 1987-11: the 10-year alone, Eurostat's EMU convergence-criterion bond yield ([irt_lt_mcby_m](https://ec.europa.eu/eurostat/databrowser/view/irt_lt_mcby_m/default/table?lang=en)), a monthly average drawn across its month. The chart's End is then the first day of the last month published, where its last average is drawn as a point, so the yield ends a month or more back. The other euro nations' monthly yields are the OECD's on FRED; for Finland that copy ([IRLTLT01FIM156N](https://fred.stlouisfed.org/series/IRLTLT01FIM156N)) lacks 1990-02, stands up to 0.63 points from Eurostat's in ten months of 1990 and 1991, and gives 2.41 for 2022-12, where Eurostat and the ECB give 2.71. No daily yields are drawn: the Bank of Finland's open data hold none (measured 2026-12-09). No other terms, no real yields, and so no yield spreads.
- [Policy rates](?help=policy-rates): the euro area's, the ECB's main refinancing rate from 1999-01-01; the overnight market's rate, EONIA from 1999-01-04, €STR from 2019-10-01. None before 1999.
- [Inflation](?help=inflation), from 1956-01: the 12-month rise of Finland's consumer prices, Eurostat's harmonised index from 1996 and the national index before it, scaled to it where it begins; the rises from 1997 are the harmonised index's alone.
- [Mortgage rates](?help=mortgages), monthly: the ECB's rates on new loans to households in Finland for house purchase. The variable rate (a variable rate or one fixed for up to a year), from 2000-01, is ticked at the start, as Portugal's and Spain's are: most Finnish housing loans follow a Euribor, 94% of the new ones in January 2026 ([the Bank of Finland](https://www.suomenpankki.fi/en/statistics/statistical-news/mfi-balance-sheet/2026/average-interest-rate-on-housing-loans-has-levelled-off/)). The rates fixed for over 1 to 5 years, from 2000-01, and over 5 to 10 and over 10 years, from 2003-01, can be ticked beside it; few loans are made at them, and they jump about more. The ECB flags the figures before 2003 as estimates.
- [Per capita](?help=per-capita): divided by the population the Population box draws.
- [Inflation adjusted](?help=constant-prices): at the consumer prices of one month, by the same index.
- [Price index (CPI)](?help=price-index): Eurostat's harmonised index of consumer prices for Finland from 1996-01, 2025 = 100, and before it, from 1955-01, the national index as the OECD published it, scaled to it; unadjusted; no seasonally adjusted index is offered.
- [Population](?help=population): Eurostat's quarterly figures from 1990.
- [Latest values](?help=latest-values): no quotes during the day for Finland; its yield is a monthly average, so the chart ends at the last month published.

## Its own controls

Under Finland's chart in the window, and under "Finland only" on the page, are the controls that set its chart alone: the policy rates and mortgage terms it draws, its levels of government, and the [limits of its axes](?help=limits): Min and Max on the left, Top and Bottom on the right, in € unless another currency is named by its code (USD200b). On the command line each is written after Finland's prefix, `--fi:` or `--fin:`, as in `--fi:max:8`.

## The other nations

[Canada](?help=canada), [the United States](?help=united-states), [the United Kingdom](?help=united-kingdom), [Germany](?help=germany), [France](?help=france), [Portugal](?help=portugal), [Italy](?help=italy), [Spain](?help=spain), [the Netherlands](?help=netherlands), [Japan](?help=japan), [Australia](?help=australia), [Ireland](?help=ireland), [Denmark](?help=denmark), [Norway](?help=norway), [South Korea](?help=south-korea), [India](?help=india), [China](?help=china), [Mexico](?help=mexico), [South Africa](?help=south-africa), [Brazil](?help=brazil), [Switzerland](?help=switzerland), [Sweden](?help=sweden), [New Zealand](?help=new-zealand).

# Ireland

Ireland's chart is drawn only when it is asked for: while its box is ticked, or when the command line names it, `--nations:ie` (or `irl`) alone or with others, as in `--nations:ca,us,ie`. Its amounts are in euros (€), its rates in percent a year. Figures before 1999 are Irish pounds converted to euros at 0.787564, as the ECB and Eurostat publish them in national currency. This page says what the chart holds for Ireland; the page of each curve, linked below, gives its sources in full.

## Ireland's GDP and what it leaves out of sight

Ireland's GDP is swollen by multinational companies whose profits, patents and leased aircraft are booked there: it rose by 36% in 2015 alone, when some moved their assets to Ireland. So a share of GDP reads low. The Central Statistics Office publishes a measure of its own for the domestic economy, modified gross national income (GNI*), which was €334 billion in 2025, 55.4% of GDP's €602 billion ([its annual accounts](https://www.cso.ie/en/releasesandpublications/ep/p-ana/annualnationalaccounts2025/gniandde-globalisedresults/)). General government debt at the end of 2025 was 35% of GDP and 63% of GNI*. The chart draws GDP and divides by it, as for every nation; GNI*, a yearly figure, is not drawn.

## What the chart draws

At the start it draws GDP, debt and interest on the right axis, and the 10-year bond yield on the left; the policy rate, inflation, mortgage rates, the price index or the population when they are ticked.

- [TTM nominal GDP](?help=gdp), from 1995: four-quarter sums of Eurostat's quarterly national accounts at current prices.
- [Aggregate public debt](?help=debt), from 1995: general government consolidated gross debt, the ECB's year ends 1995 to 1999, then Eurostat's quarters from 2000-Q1.
- [TTM interest outlays](?help=interest), from 2002: four-quarter sums of general government interest payable, Eurostat's quarters from 2002-Q1, so the chart finds its own start at the end of 2002.
- [Balance of payments](?help=payments), from 2002-Q1: Eurostat's quarterly balance of payments, not seasonally adjusted: the current account's credits and debits, or exports and imports of goods and services; the four-quarter sums begin at the end of 2002. Eurostat's monthly figures hold neither for Ireland, so both end at their last quarter. The multinationals' purchases of patents abroad, counted as imports of services, put the current account far below zero in a few quarters, by €59 billion in 2019-Q4 alone.
- [Debt and interest by level](?help=levels): the debt and interest of central or local government instead of the total, from Eurostat's figures by subsector: the debt quarterly from 2000, the interest yearly from 1995 (each year's at its last day). Ireland has no state level, and its social security funds owe nothing. In 2026-Q2 central government owed €212 billion and local government €15 billion, of a total of €206 billion: each subsector's debt is consolidated within it but not with the others, so central government's alone runs above the total.
- [Bond yields](?help=yields), from 1970-12: the 10-year alone, the OECD's long-term interest rate on FRED ([IRLTLT01IEM156N](https://fred.stlouisfed.org/series/IRLTLT01IEM156N)), a monthly average drawn across its month. The chart's End is then the first day of the last month published, where its last average is drawn as a point: the OECD publishes each month's average early in the month after, so the yield ends a month back. From 1993 it equals the ECB's and Eurostat's figures; before that it stands above Eurostat's, by 0.36 points on average from 1988-08 to 1992-12 and 0.94 at most (1992-09). No daily yields are drawn: the Central Bank of Ireland publishes none (measured 2026-12-08). No other terms, no real yields, and so no yield spreads.
- [Policy rates](?help=policy-rates): the euro area's, the ECB's main refinancing rate from 1999-01-01; the overnight market's rate, EONIA from 1999-01-04, €STR from 2019-10-01. None before 1999.
- [Inflation](?help=inflation), from 1956-01: the 12-month rise of Ireland's consumer prices, Eurostat's harmonised index from 1996 and the national index before it, scaled to it; the rises from 1997 are the harmonised index's alone. The national index was measured once a quarter until 1996, so before then the rise changes once a quarter.
- [Mortgage rates](?help=mortgages), monthly: the ECB's rates on new loans to households in Ireland for house purchase. The variable rate (a variable rate or one fixed for up to a year), from 2000-01, and the rate fixed for over 1 to 5 years are ticked at the start: the first is the only one without a gap, the second what most borrowers take now, 94% of new mortgage agreements being at a fixed rate in October 2026 ([the Central Bank of Ireland](https://www.centralbank.ie/statistics/data-and-analysis/credit-and-banking-statistics/retail-interest-rates)). The ECB has no rate fixed for over 1 to 5 years from 2003 to 2017-06, so its line breaks there. The rate fixed for over 5 to 10 years, from 2017-07, can be ticked beside them; there is none for over 10 years. The ECB flags the figures before 2003 as estimates.
- [Per capita](?help=per-capita): divided by the population the Population box draws.
- [Inflation adjusted](?help=constant-prices): at the consumer prices of one month, by the same index.
- [Price index (CPI)](?help=price-index): Eurostat's harmonised index of consumer prices for Ireland from 1996-01, 2025 = 100, and before it, from 1955, the national index as the OECD published it, scaled to it, each quarter's figure held for its three months; unadjusted; no seasonally adjusted index is offered.
- [Population](?help=population): Eurostat's quarterly figures from 1995.
- [Latest values](?help=latest-values): no quotes during the day for Ireland; its yield is a monthly average, so the chart ends at the last month published.

## Its own controls

Under Ireland's chart in the window, and under "Ireland only" on the page, are the controls that set its chart alone: the policy rates and mortgage terms it draws, its levels of government, and the [limits of its axes](?help=limits): Min and Max on the left, Top and Bottom on the right, in € unless another currency is named by its code (USD600b). On the command line each is written after Ireland's prefix, `--ie:` or `--irl:`, as in `--ie:max:8`.

## The other nations

[Canada](?help=canada), [the United States](?help=united-states), [the United Kingdom](?help=united-kingdom), [Germany](?help=germany), [France](?help=france), [Portugal](?help=portugal), [Italy](?help=italy), [Spain](?help=spain), [the Netherlands](?help=netherlands), [Japan](?help=japan), [Australia](?help=australia), [Finland](?help=finland), [Denmark](?help=denmark), [Norway](?help=norway).

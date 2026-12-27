# Norway

Norway's chart is drawn only when it is asked for: while its box is ticked, or when the command line names it, `--nations:no` (or `nor`) alone or with others, as in `--nations:ca,us,no`. Its amounts are in Norwegian kroner (NKr), its rates in percent a year. Norway is not in the European Union; it has a currency, the krone, and a central bank, Norges Bank, of its own, and Eurostat publishes its national and government accounts as it does the Union's nations'. This page says what the chart holds for Norway; the page of each curve, linked below, gives its sources in full.

## A floating krone and an inflation target

The krone floats, and Norges Bank sets its policy rate to keep inflation near a target: "approximately 2.5 per cent over time" from the mandate of 2001-03-29, and close to 2% from the Regulation on Monetary Policy in force 2018-03-02 ([Norges Bank Papers 3/2024](https://www.norges-bank.no/en/news-events/publications/Norges-Bank-Papers/2024/Papers-3-2024-monetary-handbook/web-report-papers-3-2024-monetary-handbook/), [its strategy page](https://www.norges-bank.no/en/topics/monetary-policy/monetary-policy-strategy/)). So t10, the 10-year less that target, is offered from 2001-03-29, and the years to come of i10 are taken at 2%.

## What the chart draws

At the start it draws the 10-year bond yield, the policy rate, inflation and the floating mortgage rate on the left, each with its latest value at its end; GDP, debt and interest on the right axis, other yields and mortgage rates, yield spreads, the price index or the population when they are ticked.

- [TTM nominal GDP](?help=gdp), from 1978: four-quarter sums of Eurostat's quarterly national accounts at current prices, the whole economy, its oil and gas included. Norway's own fiscal rule is measured on mainland GDP, without them, which is not drawn.
- [Aggregate public debt](?help=debt), from 2000: general government consolidated gross debt, Eurostat's quarters from 2000-Q1 (the ECB publishes no year ends for Norway), NKr 3,427 billion in 2026-Q2, 61% of the year's GDP. As published, it jumps by 23 to 31% in some quarters, the fourth quarters of 2021 and of 2023 to 2025 and 2026-Q2, and each year-end jump falls back a quarter later (Statistics Norway's own figures show the swings in central government's loans, not its bonds). So its [projection to today](?help=projections) stays level at the last figure, and so does central government's.
- [TTM interest outlays](?help=interest), from 2002: four-quarter sums of general government interest payable, Eurostat's quarters from 2002-Q1, so the chart finds its own start at the end of 2002.
- [Balance of payments](?help=payments), from 2012: Eurostat's balance of payments, not seasonally adjusted: the current account's credits and debits, or exports and imports of goods and services, by quarter from 2012-Q1; Eurostat has no months for Norway. The four-quarter sums begin at the end of 2012.
- [Debt and interest by level](?help=levels): the debt and interest of central or local government instead of the total, from Eurostat's figures by subsector: the debt quarterly from 2000, the interest yearly from 1995 (each year's at its last day). Norway has no state level and no social security funds in Eurostat's tables. In 2026-Q2 central government owed NKr 2,538 billion and local government NKr 895 billion, of a total of NKr 3,427 billion.
- [Bond yields](?help=yields), from 1985-01: the 10-year alone, the OECD's long-term interest rate on FRED ([IRLTLT01NOM156N](https://fred.stlouisfed.org/series/IRLTLT01NOM156N)), a monthly average drawn across its month, none missing. The chart's End is then the first day of the last month published, where its last average is drawn as a point. Eurostat and the ECB have no Norwegian 10-year, and Norges Bank's daily yields are on its data host alone, which is not asked. No other terms, and so no yield spreads; t10 and i10 are offered.
- [Policy rates](?help=policy-rates): Norges Bank's credit facility rate from 1986-03-03, then its sight deposit rate, its policy rate, from 1993-06-11, as the Bank for International Settlements joins them. No overnight market rate is drawn: Norway's, NOWA, is published on Norges Bank's data host alone, so the market box says "(none)".
- [Inflation](?help=inflation), from 1956-01: the 12-month rise of Norway's consumer prices, Eurostat's harmonised index from 2000 and the national index before it, scaled to it; the rises from 2001 are the harmonised index's alone.
- [Mortgage rates](?help=mortgages), monthly from 2013-12: Statistics Norway's rates on new loans to households secured on dwellings. The floating rate is ticked at the start; the rates fixed for 1 to 3 years, 3 to 5 years and over 5 years can be ticked beside it (`1-3`, `3-5`, `over5`).
- [Per capita](?help=per-capita): divided by the population the Population box draws.
- [Inflation adjusted](?help=constant-prices): at the consumer prices of one month, by the same index.
- [Price index (CPI)](?help=price-index): Eurostat's harmonised index of consumer prices for Norway from 2000-01, 2025 = 100, and before it, from 1955-01, the national index as the OECD published it, scaled to it; unadjusted; no seasonally adjusted index is offered.
- [Population](?help=population): Eurostat's quarterly figures from 1995.
- [Latest values](?help=latest-values): no quotes during the day for Norway; its yield is a monthly average, so the chart ends at the last month published.

## Its own controls

Under Norway's chart in the window, and under "Norway only" on the page, are the controls that set its chart alone: the policy rates and mortgage terms it draws, its levels of government, and the [limits of its axes](?help=limits): Min and Max on the left, Top and Bottom on the right, in NKr unless another currency is named by its code (USD600b). On the command line each is written after Norway's prefix, `--nor:`, as in `--nor:max:8`; `no` names it in `--nations` alone, since `--no:` would begin the options that start with `--no-`.

## The other nations

[Canada](?help=canada), [the United States](?help=united-states), [the United Kingdom](?help=united-kingdom), [Germany](?help=germany), [France](?help=france), [Portugal](?help=portugal), [Italy](?help=italy), [Spain](?help=spain), [the Netherlands](?help=netherlands), [Japan](?help=japan), [Australia](?help=australia), [Finland](?help=finland), [Ireland](?help=ireland), [Denmark](?help=denmark), [South Korea](?help=south-korea), [India](?help=india), [China](?help=china), [Mexico](?help=mexico), [South Africa](?help=south-africa), [Brazil](?help=brazil), [Switzerland](?help=switzerland), [Sweden](?help=sweden), [New Zealand](?help=new-zealand), [Iceland](?help=iceland), [the European Union](?help=european-union).

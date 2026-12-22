# Australia

Australia's chart is drawn only when it is asked for: while its box is ticked, or when the command line names it, `--nations:au` (or `aus`) alone or with others, as in `--nations:ca,us,au`. Its amounts are in Australian dollars (A$), its rates in percent a year. This page says what the chart holds for Australia; the page of each curve, linked below, gives its sources in full.

## What the chart draws

At the start it draws the 10-year bond yield, the policy rate and inflation on the left, each with its latest value at its end; GDP, debt and interest on the right axis, other yields, yield spreads, the price index or the population when they are ticked.

- [TTM nominal GDP](?help=gdp), from 1960-Q2: the sum of four quarters of the ABS's gross domestic product at current prices, original (not seasonally adjusted), from its data API ([ANA_AGG M3.GPM.10.AUS.Q](https://data.api.abs.gov.au/rest/data/ABS,ANA_AGG,1.0.0/M3.GPM.10.AUS.Q), quarterly from 1959-Q3). A$2.93 trillion in the year to 2026-Q2.
- [Aggregate public debt](?help=debt), from 1988-Q2: general government's loans and debt securities in the ABS's financial accounts (5232.0, table 28), amounts outstanding at each quarter's end, held by every counterparty sector: one name paper, bonds issued in Australia and offshore, and short- and long-term loans. A$1,477.2 billion in 2026-Q2, 50 % of GDP. Monetary gold and SDRs, currency, unfunded superannuation and other accounts payable are not debts here.
- [TTM interest outlays](?help=interest), from 1960-Q2: general government's interest payable on its debt in the ABS's national accounts (5206.0, table 17, "other interest"), the sum of four quarters; the interest on unfunded superannuation is left out. A$58.1 billion in the year to 2026-Q2, 2.0 % of GDP.
- [Balance of payments](?help=payments), from 1960-Q2: the ABS's balance of payments, quarterly from 1959-Q3, original: the current account's credits (goods and services, primary and secondary income received) and debits, or exports and imports of goods and services; four quarters' sums. Credits less debits equal the ABS's current account balance within $1 million in every quarter.
- [Debt and interest by level](?help=levels): the national government's, or state and local government's together, instead of the total: debt from 1988-Q2 (tables 30 and 32), interest from 1973-Q2 (tables 18 and 19). Each level is consolidated within itself, the total across them, so the two add up to more than the total by the levels' loans to each other: 0.2 % in 2026-Q2, as much as 22 % in 1989 and 1990.
- [Bond yields](?help=yields): the Reserve Bank of Australia's yields on Australian Government bonds at 2, 3, 5 and 10 years, interpolated: daily from 1995-01-03, and before 1995 each month's last business day (the 10-year from 1969-07, the 5-year from 1972-01, the 3-year from 1992-06). The 2-, 3- and 5-year have no figure from 2013-05-20 to 2013-08-30, so their lines break there. The indexed bond is not drawn: its term is not constant.
- [Policy rates](?help=policy-rates): the Reserve Bank's cash rate target, daily from 1990-01-23 (to 1990-08-01 a range half a point wide, drawn at its midpoint), and, as the market's rate, the interbank overnight cash rate, daily from 1976-04-07.
- [Inflation](?help=inflation), from 1949-07: the 12-month rise of the ABS's consumer price index, quarterly until 2025-Q3 and monthly from 2024-04 (below).
- [Mortgage rates](?help=mortgages): none for Australia for now. The Reserve Bank's tables of lending rates carry other firms' data (CANSTAR's, APRA's), which its terms leave to them.
- [Per capita](?help=per-capita): divided by the population the Population box draws.
- [Inflation adjusted](?help=constant-prices): at the consumer prices of one month, by the same index, from 1948-07.
- [Price index (CPI)](?help=price-index): the ABS's monthly consumer price index, all groups, Sep 2025 = 100, from 2024-04; before it its quarterly index (all groups, the eight capital cities' weighted average) from 1948-Q3, scaled to the monthly one at 2024-Q2 and each quarter's figure held for its three months. Unadjusted; no seasonally adjusted index is offered.
- [Population](?help=population): the ABS's estimated resident population at each quarter's end from 1981-Q3 ([ERP_Q](https://data.api.abs.gov.au/rest/data/ABS,ERP_Q,1.0.0/1.3.TOT.AUS.Q)), and before it the World Bank's figure each June 30 from 1960 on FRED ([POPTOTAUA647NWDB](https://fred.stlouisfed.org/series/POPTOTAUA647NWDB)), within 0.05 % of the ABS's June figure in each of the 44 years both have.
- [Latest values](?help=latest-values): no quotes during the day for Australia; its yields end at the Reserve Bank's last day published, some days back.

## Its own controls

Under Australia's chart in the window, and under "Australia only" on the page, are the controls that set its chart alone: the yield terms, spreads and policy rates it draws, its levels of government, and the [limits of its axes](?help=limits): Min and Max on the left, Top and Bottom on the right, in A$ unless another currency is named by its code (USD20t). On the command line each is written after Australia's prefix, `--aus:`, as in `--aus:max:8`; `--au` alone is Automatic refresh's.

## The other nations

[Canada](?help=canada), [the United States](?help=united-states), [the United Kingdom](?help=united-kingdom), [Germany](?help=germany), [France](?help=france), [Portugal](?help=portugal), [Italy](?help=italy), [Spain](?help=spain), [the Netherlands](?help=netherlands), [Japan](?help=japan), [Finland](?help=finland), [Ireland](?help=ireland), [Denmark](?help=denmark), [Norway](?help=norway).

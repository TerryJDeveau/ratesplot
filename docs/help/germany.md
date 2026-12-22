# Germany

Germany's chart is drawn only when it is asked for: while its box is ticked, or when the command line names it, `--nations:de` (or `ger`, `deu`) alone or with others, as in `--nations:ca,us,de`. Its amounts are in euros (€), its rates in percent a year. Figures before 1999 are Deutsche Marks converted to euros at 1.95583, as the ECB and Eurostat publish them in national currency. Germany's GDP, debt and interest are West Germany's from 1950 until unification, the interest of each level of government from 1970. This page says what the chart holds for Germany; the page of each curve, linked below, gives its sources in full.

## What the chart draws

At the start it draws the 10-year bond yield, the policy rate, inflation and the mortgage rate fixed for over 5 to 10 years on the left, each with its latest value at its end; GDP, debt and interest on the right axis, other yields and mortgage rates, yield spreads, the price index or the population when they are ticked.

- [TTM nominal GDP](?help=gdp), from 1950: West Germany's from the Federal Statistical Office, yearly to 1969 and its quarters from 1970, then Eurostat's quarterly national accounts for all of Germany from the end of 1991.
- [Aggregate public debt](?help=debt), from 1950: West Germany's to 1990, from the Federal Statistical Office; then general government consolidated gross debt, the ECB's year ends to 1999, Eurostat's quarters from 2000.
- [TTM interest outlays](?help=interest), from 1950: general government interest paid, West Germany's to 1990 (to 1969 from an older edition) and all of Germany's to 1994 from the Federal Statistical Office's yearly national accounts, then Eurostat's years to 2001 and its quarters from 2002.
- [Balance of payments](?help=payments), from 1971: the Bundesbank's balance of payments, monthly, West Germany's to 1990-06: the current account's credits and debits, or exports and imports of goods and services.
- [Debt and interest by level](?help=levels): the debt and interest of the federal government, the Länder or local government, or of the Länder and local government together, instead of the total, from Eurostat's figures by subsector; debt before 2000 from the Federal Statistical Office's table, from 1950, and interest before 2002 from its national accounts, from 1970.
- [Bond yields](?help=yields), from 1956: the Bundesbank's. The yield of public debt securities outstanding, drawn as the 10-year, from 1956-05; then the yields of Federal securities from its term structure, the 1-, 2-, 3-, 5-, 7- and 10-year from 1972-09, the 20-year from 1986-06 and the 30-year from 2000-01, at month ends until they are daily from 1997-08-07 (the 30-year from 2000-08-01). No 1-, 3- or 6-month. The real yields, worked out by the program between the inflation-linked Federal bonds, daily: r10 from 2014-04, r7 from 2016-04, r5 from 2018-04.
- [Yield spreads](?help=spreads): 10y–2y from 1972-09 ticked at the start, 30y–10y from 2000-01 offered.
- [Policy rates](?help=policy-rates): the Bundesbank's discount rate from 1948-07 (the Bank deutscher Länder's until 1957), then the ECB's main refinancing rate from 1999-01-01; the overnight market's rate, EONIA from 1999-01-04, €STR from 2019-10-01. From 1999 the rates are the euro area's.
- [Inflation](?help=inflation), from 1949-06: the 12-month rise of the Federal Statistical Office's consumer price index: West Germany's to 1990, then the index for all of Germany, from the Bundesbank.
- [Mortgage rates](?help=mortgages), monthly: the ECB's rates on new loans to households in Germany for house purchase, fixed for over 1 to 5, over 5 to 10 and over 10 years, from 2003-01. Before it, the Bundesbank's older rates on new mortgages fixed for 5 and for 10 years, drawn as the first two, from 1982-06; the third from 2000-01, on the ECB's estimates. Over 5 to 10 years is ticked at the start. The variable rate (a variable rate or one fixed for up to a year), from 2000-01, is offered beside them.
- [Per capita](?help=per-capita): divided by the population the Population box draws, but for West Germany's GDP and interest before 1960 and through 1990 and 1991, its debt before 1960, and the balance of payments' twelve-month sums through 1990 and the first half of 1991, where the two cover different territories and each has a population of its own.
- [Inflation adjusted](?help=constant-prices): at the consumer prices of one month, by the Federal Statistical Office's index, West Germany's before 1991.
- [Price index (CPI)](?help=price-index): the Federal Statistical Office's consumer price index from 1948-06, 2020 = 100: West Germany's to 1990, scaled to the index for all of Germany, from the Bundesbank; calendar and seasonally adjusted from 1991-01.
- [Population](?help=population): the Bundesbank's yearly averages from 1950, Eurostat's counts on 1 January from 1960, West Germany's until 1990, its quarterly figures from 1991.
- [Latest values](?help=latest-values): the Bundesbank publishes the day's yields during the day, so once they are out the chart ends at them; before then, the day's yields quoted by CNBC's feed, their time given in Frankfurt time.

## Its own controls

Under Germany's chart in the window, and under "Germany only" on the page, are the controls that set its chart alone: the yield terms, spreads, policy rates and mortgage terms it draws (only those it has are offered), its levels of government, and the [limits of its axes](?help=limits): Min and Max on the left, Top and Bottom on the right, in € unless another currency is named by its code (USD20t). On the command line each is written after Germany's prefix, `--ger:` or `--deu:`, as in `--ger:max:8` or `--ger:yields:2y,10y`; never `--de:`, which the command line reads as `--debt:`.

## The other nations

[Canada](?help=canada), [the United States](?help=united-states), [the United Kingdom](?help=united-kingdom), [France](?help=france), [Portugal](?help=portugal), [Italy](?help=italy), [Spain](?help=spain), [the Netherlands](?help=netherlands), [Japan](?help=japan), [Australia](?help=australia), [Finland](?help=finland), [Ireland](?help=ireland), [Denmark](?help=denmark), [Norway](?help=norway).

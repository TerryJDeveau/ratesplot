# The United Kingdom

The UK's chart is drawn while its box is ticked, as it is at the start, beside Canada's and the United States' (since the factory settings of 9.50; before, only when asked for), or when the command line names no nation, or names it, `--nations:gb` (or `uk`, `gbr`) alone or with others, as in `--nations:ca,us,gb`. Its amounts are in pounds sterling (£), its rates in percent a year. This page says what the chart holds for the UK; the page of each curve, linked below, gives its sources in full.

## What the chart draws

At the start it draws the 10-year gilt yield, the policy rate, inflation and the 2-year fixed mortgage rate on the left, each with its latest value at its end; GDP, debt and interest on the right axis, other yields and mortgage rates, yield spreads, the price index or the population when they are ticked.

- [TTM nominal GDP](?help=gdp), from 1700: the Bank of England's dataset "A millennium of macroeconomic data", yearly, to 1954; the ONS's quarterly GDP from 1955.
- [Aggregate public debt](?help=debt), from 1691: central government's national debt at each financial year's end, from the Bank of England's dataset, drawn as a dotted curve of its own until general government gross debt, the Maastricht measure, begins in March 1975 (the ONS, monthly). Under Aggregate debts two more can be ticked: public sector net debt excluding the public sector banks, also from March 1975, which only the UK has, and the gross debt at market value, the BIS's, each March from 1987 and each quarter from 1997.
- [TTM interest outlays](?help=interest), from 1946: the ONS's general government interest and dividends paid to the private sector and the rest of the world.
- [Balance of payments](?help=payments), from 1955: the ONS's balance of payments, quarterly: the current account's credits and debits, or exports and imports of goods and services.
- [Listed companies' value](?help=listed-companies), from 1995: the OECD's financial balance sheets: the listed shares of the companies resident in the UK, by the quarter.
- [Debt and interest by level](?help=levels): the debt and interest of central or local government instead of the total. The devolved governments of Scotland, Wales and Northern Ireland are inside central government in the UK's accounts.
- [Bond yields](?help=yields), from 1935: every term from 1 month to 30 years but the 6-month, the 10-year ticked at the start. The 10-year from 1935 and the 20-year from 1963, monthly, from the Bank of England's dataset; then the Bank's daily par yields, the 10-year from 1993-11, the 5-year from 1993-12 and the 20-year from 2000-01. The 1-, 2-, 3- and 7-year, daily from 1979, and the 30-year, from 2016, are worked out by the program from the Bank's curve; the 3-month is Treasury bills' from 1975 to 2008, and it and the 1-month overnight index swaps' from 2009. The real yields too, the Bank's real spot curve, daily: r5, r7 and r10 from 1985, r20 from 1986-06 with two breaks, r30 from 2016.
- [Yield spreads](?help=spreads): 10y–2y from 1979 ticked at the start; 10y–3m from 1975, 20y–10y from 1963, and those with the 5- and 30-year offered.
- [Policy rates](?help=policy-rates): Bank Rate from 1833, on each day it changed, and SONIA, the overnight market's rate, from 1997-01-02.
- [Inflation](?help=inflation), from 1915-07: the 12-month rise of the Bank of England's spliced consumer price index (the ONS's CPI estimates from 1949), then the ONS's own CPI rate from 1989-01.
- [Mortgage rates](?help=mortgages): the Bank of England's quoted 2-, 3- and 5-year fixed rates and standard variable rate from 1995-01, the standard variable rate carried back to 1939 by the Bank's dataset; and a tracker rate from 1997-01-01, Bank Rate plus the margin in Tracker margin. The 2-year fixed is ticked at the start, the one most taken; the others can be ticked beside it.
- [Per capita](?help=per-capita): divided by the population in the Bank of England's dataset from 1707, the ONS's mid-year estimates from 1955.
- [Inflation adjusted](?help=constant-prices): at the consumer prices of one month, by the Bank of England's spliced index from 1914-07, the ONS's CPI index from 1988-01.
- [Price index (CPI)](?help=price-index): the Bank of England's spliced consumer price index from 1914-07, the ONS's CPI index from 1988-01, 2015 = 100; the ONS publishes no seasonally adjusted index.
- [Population](?help=population): the Bank of England's yearly figures from 1707, the ONS's quarterly figures from 1955.
- [Share prices](?help=share-prices), from 1957-12: the nation's index, by the month, from the OECD.
- [Latest values](?help=latest-values): the day's yields from 1 to 30 years quoted by CNBC's feed, their time given in London time.

## Its own controls

Under the UK's chart in the window, and under "United Kingdom only" on the page, are the controls that set its chart alone: the yield terms, spreads, policy rates and mortgage terms it draws (only those it has are offered), the tracker's margin, its debts, at face value, net or at market value, under Aggregate debts, its levels of government, and the [limits of its axes](?help=limits): Min and Max on the left, Top and Bottom on the right, in £ unless another currency is named by its code (USD20t). On the command line each is written after the UK's prefix, `--uk:` or `--gb:`, as in `--uk:max:8` or `--uk:aggregate:gross,net`.

## The other nations

[Canada](?help=canada), [the United States](?help=united-states), [Germany](?help=germany), [France](?help=france), [Portugal](?help=portugal), [Italy](?help=italy), [Spain](?help=spain), [the Netherlands](?help=netherlands), [Japan](?help=japan), [Australia](?help=australia), [Finland](?help=finland), [Ireland](?help=ireland), [Denmark](?help=denmark), [Norway](?help=norway), [South Korea](?help=south-korea), [India](?help=india), [China](?help=china), [Mexico](?help=mexico), [South Africa](?help=south-africa), [Brazil](?help=brazil), [Switzerland](?help=switzerland), [Sweden](?help=sweden), [New Zealand](?help=new-zealand), [Iceland](?help=iceland), [Poland](?help=poland), [Czechia](?help=czechia), [Hungary](?help=hungary), [Romania](?help=romania), [the European Union](?help=european-union).

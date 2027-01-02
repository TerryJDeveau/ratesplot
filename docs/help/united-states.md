# The United States

The U.S. chart is drawn while its box is ticked, as it is at the start, beside Canada's and the UK's. On the command line `--us` (or `--usa`) draws the U.S. chart alone, `--cdn --us` both, and `--nations:us,gb` (or `usa`) names it with others. Its amounts are in U.S. dollars ($), its rates in percent a year. This page says what the chart holds for the United States; the page of each curve, linked below, gives its sources in full.

## What the chart draws

At the start it draws the 10-year bond yield, the policy rate, inflation and the 30-year mortgage rate on the left, each with its latest value at its end; GDP, debt and interest on the right axis, other yields and mortgage rates, yield spreads, the price index or the population when they are ticked.

- [TTM nominal GDP](?help=gdp), from 1947: the Bureau of Economic Analysis' GDP, read from FRED.
- [Aggregate public debt](?help=debt), from 1966: the federal government's total public debt, from the Treasury, plus the state and local governments' debt securities and loans, from the Federal Reserve's Financial Accounts. What one government owes another isn't netted out, as it is in the other three nations' totals. From the end of 1945 also with the federal debt at market value, the Federal Reserve Bank of Dallas's, when ticked under Aggregate debts.
- [TTM interest outlays](?help=interest), from 1947: the national accounts' interest payments of all levels of government.
- [Balance of payments](?help=payments), from 1960: the Bureau of Economic Analysis' international transactions, quarterly, from FRED: the current account's credits and debits, or exports and imports of goods and services.
- [Listed companies' value](?help=listed-companies), from 1945: the Federal Reserve's, less the shares of funds, by the quarter from 1952, by the year before it.
- [Debt and interest by level](?help=levels): the debt and interest of the federal, state or local governments, or of the state and local together, instead of the total; the split between state and local comes from yearly figures.
- [Bond yields](?help=yields), from 1962: the Treasury's constant-maturity yields, daily, read from FRED; from 1962 the 1-, 3-, 5-, 10- and 20-year, the others later. Every term: the 1-, 3- and 6-month, and the 1-, 2-, 3-, 5-, 7-, 10-, 20- and 30-year. The real yields, the Treasury's inflation-indexed securities, daily: r5, r7 and r10 from 2003, r20 from 2004-07, r30 from 2010-02.
- [Yield spreads](?help=spreads): 10y–2y from 1976-06 ticked at the start; 30y–10y from 1977-02 and 10y–3m from 1981-09 offered; daily.
- [Policy rates](?help=policy-rates): the effective federal funds rate's monthly average from 1954-07, the Federal Reserve's target from 1982-09-27 and its target range from 2008-12-16, drawn as a band; and the effective federal funds rate, the overnight market's rate, from 1954-07-01.
- [Inflation](?help=inflation), from 1914: the 12-month rise of the CPI for all urban consumers, from FRED; none for 2025-10 or 2026-10, as the index has no October 2025.
- [Mortgage rates](?help=mortgages): Freddie Mac's survey, the 30-year fixed rate from 1971-04-02 and the 15-year from 1991-08-30; and the bank prime loan rate from 1955-08-04, drawn plus a margin with Prime margin. The 30-year is ticked at the start.
- [Per capita](?help=per-capita): divided by the Bureau of Economic Analysis' population, quarterly from 1947.
- [Inflation adjusted](?help=constant-prices): at the consumer prices of one month, by the CPI for all urban consumers from 1913-01; or, with "Each level's own prices (U.S.)" ticked under it, debt and interest by the prices of what each level of government buys, from 1929.
- [Price index (CPI)](?help=price-index): the CPI for all urban consumers from 1913-01, 1982–84 = 100, from FRED; seasonally adjusted from 1947-01.
- [Population](?help=population): the Bureau of Economic Analysis' population, quarterly from 1947, from FRED.
- [Share prices](?help=share-prices), from 1957-01: the nation's index, by the month, from the OECD.
- [Latest values](?help=latest-values): for the days FRED doesn't have yet, the Treasury's own daily yields, and its daily Debt to the Penny for federal debt; then the day's yields quoted by CNBC's feed, their time given in New York time.

## FRED

Most of these series, and some of the other nations', are read from FRED, the Federal Reserve Bank of St. Louis' database. Since December 2026 its graph download refuses programs, so the program reads FRED through its API, which takes a key of your own: free from FRED ([its API keys](https://fred.stlouisfed.org/docs/api/api_key.html)), put in the environment variable `FRED_API_KEY`. Without one, FRED's series are drawn to the last values of the program's own copy of their history. The web page asks FRED nothing: it draws FRED's series from that copy, which RatesPlot brings up to date each day.

This product uses the FRED® API but is not endorsed or certified by the Federal Reserve Bank of St. Louis. [FRED® API Terms of Use](https://fred.stlouisfed.org/docs/api/terms_of_use.html).

## Its own controls

Under the U.S. chart in the window, and under "United States only" on the page, are the controls that set its chart alone: the yield terms, spreads, policy rates and mortgage terms it draws (only those it has are offered), the prime rate's margin, its debt at face value or market value or both under Aggregate debts, its levels of government, and the [limits of its axes](?help=limits): Min and Max on the left, Top and Bottom on the right, in $ unless another currency is named by its code (CAD20t). On the command line each is written after the U.S. prefix, `--us:`, as in `--us:max:8` or `--us:yields:2y,10y`.

## The other nations

[Canada](?help=canada), [the United Kingdom](?help=united-kingdom), [Germany](?help=germany), [France](?help=france), [Portugal](?help=portugal), [Italy](?help=italy), [Spain](?help=spain), [the Netherlands](?help=netherlands), [Japan](?help=japan), [Australia](?help=australia), [Finland](?help=finland), [Ireland](?help=ireland), [Denmark](?help=denmark), [Norway](?help=norway), [South Korea](?help=south-korea), [India](?help=india), [China](?help=china), [Mexico](?help=mexico), [South Africa](?help=south-africa), [Brazil](?help=brazil), [Switzerland](?help=switzerland), [Sweden](?help=sweden), [New Zealand](?help=new-zealand), [Iceland](?help=iceland), [Poland](?help=poland), [Czechia](?help=czechia), [Hungary](?help=hungary), [Romania](?help=romania), [the European Union](?help=european-union).

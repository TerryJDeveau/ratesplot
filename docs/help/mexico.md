# Mexico

Mexico's chart is drawn only when it is asked for: while its box is ticked, or when the command line names it, `--nations:mx` (or `mex`) alone or with others, as in `--nations:ca,us,mx`. Its amounts are in pesos, written MX$ so that they aren't taken for dollars, its rates in percent a year. The pesos are today's throughout: one is 1,000 of those used before 1993. This page says what the chart holds for Mexico; the page of each curve, linked below, gives its sources in full.

## Whose figures these are

The yields, the interest rates, consumer prices, the federal government's interest and the exchange rate before 1993-11 are from Banco de México's data service, the Sistema de Información Económica: Banco de México (<https://www.banxico.org.mx>). It lets the public use and reproduce its information, its name and address given ([its terms](https://www.banxico.org.mx/footer-en/disclaimer-usage-policies-ban.html)); a data file exported from the chart names it too. The debts are the World Bank's, from its [Quarterly Public Sector Debt](https://www.worldbank.org/en/programs/debt-statistics/qpsd) database, under [its licence](https://www.worldbank.org/ext/en/legal/terms-conditions/datasets) (CC BY 4.0), and the Bank for International Settlements' on FRED; GDP and the balance of payments are the IMF's.

⚠ **The bonds' yields are worked out by the program.** Banco de México publishes each day's price of a bond, not its yield ([Bond yields](?help=yields) says how, and how near it comes to the auctions).

Banco de México's service answers only with a token, each user's own. In the window and on the command line the program takes it from the environment variable `BOM_QUERY_TOKEN` and asks for the last two months of all the chart's series at once. Without a token, and on the web page always, nothing is asked: the chart draws what the program's daily job last read, a day or two behind.

## What this chart leaves out

- **A policy rate before 2008.** Banco de México set none: it steered the market by an amount of reserves held short, the "corto". What the Bank for International Settlements lists as Mexico's policy rate for those years is a market rate, drawn here as the overnight rate it is.
- **The states' and municipalities' interest, in the total.** It is published once a year, nearly two years late, so the interest drawn is the federal government's, and is named so. The levels have both.
- **Mortgage rates before 2004-12, or of the loans made**: what Banco de México publishes, from then, is a mean of the rates offered.
- **Quotes during the day.** The yields end at the last business day.

## What the chart draws

At the start it draws the 10-year bond yield, the target rate, the mortgage rate and inflation on the left, each with its latest value at its end; GDP, debt and interest on the right axis, other yields, yield spreads, the price index or the population when they are ticked.

- [TTM nominal GDP](?help=gdp), from the end of 1993 the sum of four quarters of gross domestic product at current prices, not seasonally adjusted, the IMF's ([MEX.B1GQ.V.NSA.XDC.Q](https://api.imf.org/external/sdmx/2.1/data/IMF.STA,QNEA/MEX.B1GQ.V.NSA.XDC.Q)): MX$37.5 trillion in the year to 2026-Q3. Before it each year's, from 1950, the IMF's too ([MEX.B1GQ_V_XDC.A](https://api.imf.org/external/sdmx/2.1/data/IMF.FAD,GDD/MEX.B1GQ_V_XDC.A)); the two agree in 1993.
- [Aggregate public debt](?help=debt), two to choose from. **General government**, ticked at the start, from 2008-Q1: the federal government's, the states' and the municipalities', MX$18.8 trillion in 2026-Q2, 51 % of GDP; before it the federal government's alone from the end of 1990, a dotted curve of its own. **Public sector**, from 2008-Q1: with Pemex, the electricity company and the development banks, MX$21.0 trillion in 2026-Q2, 57 % of GDP.
- [TTM interest outlays](?help=interest), from the end of 1977: what the federal government pays, twelve months' sums at each month's end: MX$1.19 trillion in the year to 2026-10, 3.2 % of GDP.
- [Debt and interest by level](?help=levels): the federal government, or the states and municipalities together, instead of the total.
- [Balance of payments](?help=payments), from 1979: the IMF's, by quarter, not seasonally adjusted, in U.S. dollars, each quarter turned into pesos at its average exchange rate: the current account's credits (goods and services, primary and secondary income received) and debits, or exports and imports of goods and services. The four-quarter sums begin at the end of 1979.
- [Listed companies' value](?help=listed-companies), from 2003: the OECD's financial balance sheets: the listed shares of the companies resident in Mexico, by the quarter from 2007-12, by the year before it.
- [Bond yields](?help=yields), every business day from 2003-05-16: 1, 3 and 6 months, 1, 2, 3, 5, 10, 20 and 30 years, and the real yields of 10, 20 and 30. 9.27% at 10 years on 2026-12-23, 4.61% above inflation. Before it the auctions' monthly means, the 3-month from 1978.
- [Policy rate](?help=policy-rates), from 2008-01-21: Banco de México's target for the overnight rate, 6.25% since 2026-11-06. The overnight rate itself is a box beside it, from 1998-11.
- [Mortgage rates](?help=mortgages), from 2004-12: the mean of the rates offered on a 15-year loan at a fixed rate, by month: 11.29% in 2026-10.
- [Inflation](?help=inflation), from 1958-01: the 12-month rise of Mexico's consumer price index, 3.9% in 2026-11; 179.7% in 1988-02.
- [Per capita](?help=per-capita): divided by the population the Population box draws.
- [Inflation adjusted](?help=constant-prices): at the consumer prices of one month, by the same index, from 1957-01. ⚠ In the years of fast inflation GDP and interest come out too low; that page says by how much.
- [Price index (CPI)](?help=price-index): the consumer price index, all items, the second half of July 2018 = 100, monthly from 1957-01; unadjusted; no seasonally adjusted index is offered.
- [Population](?help=population): the World Bank's midyear estimates on FRED ([POPTOTMXA647NWDB](https://fred.stlouisfed.org/series/POPTOTMXA647NWDB)), yearly from 1960, each year's drawn at its middle: 131.9 million in 2025. Its density is on [the Compare tab](?help=compare).
- [Share prices](?help=share-prices), from 1970-01: the nation's index, by the month, from the OECD.
- [Latest values](?help=latest-values): no quotes during the day for Mexico.

## Beside other nations, before 1996

The peso went from 0.0125 to the dollar in 1976 to 3.1 in 1993 and 7.7 at the end of 1995. Mexico's amounts of those years, turned into another currency at the rate of the End date, are therefore far too small: untick [Use End date exchange rates](?help=general-options) to have each at its own date's rate, or compare them [as % of GDP](?help=percent-of-gdp).

## Its own controls

Under Mexico's chart in the window, and under "Mexico only" on the page, are the controls that set its chart alone: the yields and spreads it draws, its target or overnight rate, general government's debt or the public sector's or both under Aggregate debts, its levels of government, and the [limits of its axes](?help=limits): Min and Max on the left, Top and Bottom on the right, in MX$ unless another currency is named by its code (USD3t). On the command line each is written after Mexico's prefix, `--mx:`, as in `--mx:max:12`.

## The other nations

[Canada](?help=canada), [the United States](?help=united-states), [the United Kingdom](?help=united-kingdom), [Germany](?help=germany), [France](?help=france), [Portugal](?help=portugal), [Italy](?help=italy), [Spain](?help=spain), [the Netherlands](?help=netherlands), [Japan](?help=japan), [Australia](?help=australia), [Finland](?help=finland), [Ireland](?help=ireland), [Denmark](?help=denmark), [Norway](?help=norway), [South Korea](?help=south-korea), [India](?help=india), [China](?help=china), [South Africa](?help=south-africa), [Brazil](?help=brazil), [Switzerland](?help=switzerland), [Sweden](?help=sweden), [New Zealand](?help=new-zealand), [Iceland](?help=iceland), [Poland](?help=poland), [Czechia](?help=czechia), [Hungary](?help=hungary), [Romania](?help=romania), [the European Union](?help=european-union).

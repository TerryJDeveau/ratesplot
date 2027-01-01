# Czechia

Czechia's chart is drawn only when it is asked for: while its box is ticked, or when the command line names it, `--nations:cz` (or `cze`) alone or with others, as in `--nations:ca,us,cz`. Its amounts are in Czech koruny (Kč), its rates in percent a year. Czechia is in the European Union but not in the euro area: it has kept the koruna, and its central bank, the Czech National Bank, sets its own rates. This page says what the chart holds for Czechia; the page of each curve, linked below, gives its sources in full.

## Whose figures these are

- **The overnight rate from 2002-01-02, CZEONIA, is from the Czech National Bank**, [its file for each year](https://www.cnb.cz/en/financial-markets/money-market/czeonia-reference-interest-rate/yearly.html). Its [terms](https://www.cnb.cz/en/privacy-statement-and-disclaimer/disclaimer-copyright/) let the information on its site be stored, distributed and reproduced, the bank named as the source. The message log names it when a chart draws from it, and a data file or a picture saved from the chart does too. A figure the program works out from them is the program's, not the bank's.
- **The rest** are Eurostat's, the European Central Bank's (ECB), the Bank for International Settlements' (BIS) and the International Monetary Fund's (IMF); each curve's page says whose.

**No chart asks the Czech National Bank for anything.** A job run once a day asks for the year's file and keeps a copy, and the charts are drawn from that copy. The one that comes with the program is brought up to date from GitHub as a chart is drawn.

## ⚠ The rates of 1997

The overnight rate averaged 71.5% in May 1997 and 31.6% in June, and the policy rate stood at 39% from 1997-06-04 to 06-10. They are drawn as published, so a chart with either rate that reaches back to them has a yield axis on which the other lines lie flat. A Max on the left keeps the peaks off the chart: `--cz:max:20`.

## What the chart draws

At the start it draws the 10-year bond yield, the policy rate, the mortgage rate fixed for over 1 to 5 years and inflation on the left, each with its latest value at its end; GDP, debt and interest on the right axis, the overnight rate, the other mortgage rates, the price index or the population when they are ticked.

- [TTM nominal GDP](?help=gdp), from the end of 1995: the sum of four quarters of gross domestic product at current prices, not seasonally adjusted, Eurostat's: Kč 8,852 billion in the year to 2026-Q3. The IMF has nothing earlier either.
- [Aggregate public debt](?help=debt), from the end of 1995: general government consolidated gross debt, the ECB's year ends, then Eurostat's quarters from 2000-Q1: Kč 3,842 billion in 2026-Q2, 44 % of GDP. At market value too, the BIS's, from 1998-Q4, when ticked under Aggregate debts.
- [TTM interest outlays](?help=interest), from 1995: general government's, Eurostat's: Kč 116.5 billion in the year to 2026-Q2, 1.3 % of GDP.
- [Debt and interest by level](?help=levels): central or local government instead of the total, the debt by the quarter from 2000, the interest by the year from 1995. Czechia has no state level.
- [Balance of payments](?help=payments), from 1993: Eurostat's, not seasonally adjusted: the current account's credits and debits, or exports and imports of goods and services. The four-quarter sums begin at the end of 1993.
- [Listed companies' value](?help=listed-companies), from 1995: the OECD's financial balance sheets: the listed shares of the companies resident in Czechia, by the quarter from 2004-06, by the year before it.
- [Bond yields](?help=yields): 10 years, a monthly average, from 2000-04: 5.24% in 2026-11.
- [Yields less the inflation target](?help=yields): t10, from 2002-01: 3.24% in 2026-11, the target being 2%.
- [Yields less later inflation](?help=yields): i10, measured in full to the yield of 2016-11, in part from then on.
- [Policy rate](?help=policy-rates), from 1995-12-08: the Czech National Bank's: 4% since 2026-11-06. The overnight rate is a box beside it: by the month from 1993-01, and CZEONIA by the day from 2002-01-02.
- [Mortgage rates](?help=mortgages), monthly from 2006-01: the ECB's rates on new loans in koruny to households in Czechia for house purchase: the one fixed for over 1 to 5 years, ticked at the start, 5.18% in 2026-10; the variable rate, and those fixed for over 5 to 10 and for over 10 years.
- [Inflation](?help=inflation), from 1991-01: the 12-month rise of consumer prices, Eurostat's harmonised index from 1996 and the national index before it, scaled to it: 2.0% in 2026-11.
- [Per capita](?help=per-capita): divided by the population the Population box draws.
- [Inflation adjusted](?help=constant-prices): at the consumer prices of one month, by the same index.
- [Price index (CPI)](?help=price-index): the harmonised index from 1996-01, 2025 = 100, and before it, from 1990-01, the national index, scaled to it; unadjusted; no seasonally adjusted index is offered.
- [Population](?help=population): Eurostat's quarterly figures from 1995: 10.91 million in 2026-Q3. Its density is on [the Compare tab](?help=compare).
- [Share prices](?help=share-prices), from 1994-01: the nation's index, by the month, from the OECD.
- [Latest values](?help=latest-values): no quotes during the day for Czechia; its yield is monthly, so the line ends at the last month published.

## What this chart leaves out

- **Daily yields.** None was found that a program may read. The Czech National Bank's database has a section of yields, but gives its figures to a program only with a key, and wasn't looked into further.
- **Yields of other terms, and yield spreads.** Eurostat has the 10-year alone.
- **A 3-month yield.** Eurostat's 3-month rate is of loans between banks, not of the state's bills. PRIBOR, the banks' own, may be taken from the Czech National Bank's page for one's own use alone.
- **CZESTR**, a new overnight rate the Czech National Bank has announced. It had no figure yet on 2026-12-27.

## Its own controls

Under Czechia's chart in the window, and under "Czechia only" on the page, are the controls that set its chart alone: its yields, the policy rates and mortgage terms it draws, its debt at face value or market value or both under Aggregate debts, its levels of government, and the [limits of its axes](?help=limits): Min and Max on the left, Top and Bottom on the right, in Kč unless another currency is named by its code (USD200b). On the command line each is written after Czechia's prefix, `--cz:` or `--cze:`, as in `--cz:max:8`.

## The other nations

[Canada](?help=canada), [the United States](?help=united-states), [the United Kingdom](?help=united-kingdom), [Germany](?help=germany), [France](?help=france), [Portugal](?help=portugal), [Italy](?help=italy), [Spain](?help=spain), [the Netherlands](?help=netherlands), [Japan](?help=japan), [Australia](?help=australia), [Finland](?help=finland), [Ireland](?help=ireland), [Denmark](?help=denmark), [Norway](?help=norway), [South Korea](?help=south-korea), [India](?help=india), [China](?help=china), [Mexico](?help=mexico), [South Africa](?help=south-africa), [Brazil](?help=brazil), [Switzerland](?help=switzerland), [Sweden](?help=sweden), [New Zealand](?help=new-zealand), [Iceland](?help=iceland), [Poland](?help=poland), [Hungary](?help=hungary), [Romania](?help=romania), [the European Union](?help=european-union).

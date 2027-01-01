# Romania

Romania's chart is drawn only when it is asked for: while its box is ticked, or when the command line names it, `--nations:ro` (or `rou`) alone or with others, as in `--nations:ca,us,ro`. Its amounts are in Romanian lei (lei; one is a leu), its rates in percent a year. Romania is in the European Union but not in the euro area: it has kept the leu, and its central bank, the National Bank of Romania, sets its own rates. This page says what the chart holds for Romania; the page of each curve, linked below, gives its sources in full.

## ⚠ Its yields are midpoints the program works out

**From 2011-01-10 the yields are worked out from the fixing of the National Bank of Romania and LSEG.** Each working day the fixing gives a bid and an ask for the state's bills and bonds of 6 and 12 months, 3, 5 and 10 years. The bank organises it and LSEG works it out. No single yield is published, so the program takes the middle: the bid plus the ask, over two. The two columns are the ones the bank's table names BID and ASK, TSFZ_10YBID and TSFZ_10YASK for the 10-year. The midpoint is the program's figure, neither the bank's nor LSEG's.

- **Against Eurostat's.** Eurostat publishes a monthly average of Romania's 10-year. The midpoints' monthly averages are within 0.12 points of it by the year to 2022, and stand 0.33 to 0.54 above it since; the two were farthest apart in 2025-03, by 1.08.
- **Before 2011-01-10** the 10-year is Eurostat's, by the month, from 2005-04. The other terms begin with the fixing.
- **A notch at the join.** Eurostat's 10-year is 7.09% for 2010-12 and 6.66% for 2011-01, and the fixing begins at 7.21%, so the line dips for the first days of January 2011.

## Whose figures these are

- **The yields from 2011-01-10 are from the National Bank of Romania and LSEG**, as above, through the bank's [interactive database](https://www.bnr.ro/1074-baza-de-date-interactiva).
- **The rate between banks from 2005-01-03 is from the National Bank of Romania**, the same database. Its [terms, in Romanian](https://www.bnr.ro/2281-termeni-si-conditii), let its figures be passed on if the source is named.
- **The rest** are Eurostat's, the European Central Bank's (ECB), the Bank for International Settlements' (BIS) and the International Monetary Fund's (IMF); each curve's page says whose.

The message log names the National Bank of Romania and LSEG when a chart draws the yields, and says that they are midpoints; for the rate between banks it names the bank alone. A data file or a picture saved from the chart does too.

**No chart asks the National Bank of Romania for anything.** A job run once a day asks for the last weeks of the two tables and keeps a copy, and the charts are drawn from that copy. The one that comes with the program is brought up to date from GitHub as a chart is drawn.

## The leu of 2005

Romania took four zeros off the leu on 2005-07-01 ([the bank's page](https://www.bnr.ro/2444-redenomination)). Every amount and every exchange rate is in today's lei at every date, as each source gives it, so nothing is converted: GDP was lei 0.08 billion in 1980, and a U.S. dollar cost 0.0006 leu in 1957.

## ⚠ The 1990s

Consumer prices rose by 317% in the year to November 1993, and by 177% in the year to April 1997. The overnight rate averaged 114% in April 1999. They are drawn as published, so a chart with inflation or the market rate that reaches back to them has a yield axis on which the other lines lie flat. A Max on the left keeps the peaks off the chart: `--ro:max:25`.

## What the chart draws

At the start it draws the 10-year bond yield, the policy rate, the mortgage rate fixed for over 1 to 5 years and inflation on the left, each with its latest value at its end; GDP, debt and interest on the right axis, other yields, the variable mortgage rate, the rate between banks, yield spreads, the price index or the population when they are ticked.

- [TTM nominal GDP](?help=gdp), from the end of 1995 the sum of four quarters of gross domestic product at current prices, not seasonally adjusted, Eurostat's: lei 2,075 billion in the year to 2026-Q3. Before it, from 1980, the IMF's figure for each year.
- [Aggregate public debt](?help=debt), from the end of 1995: general government consolidated gross debt, the ECB's year ends, then Eurostat's quarters from 2000-Q1: lei 1,196 billion in 2026-Q2, 59 % of GDP.
- [TTM interest outlays](?help=interest), from the end of 1995: general government's, four quarters' sums, Eurostat's: lei 60.2 billion in the year to 2026-Q2, 3.0 % of GDP.
- [Debt and interest by level](?help=levels): central or local government instead of the total, both by the quarter. Romania has no state level.
- [Balance of payments](?help=payments), from 1999: Eurostat's, not seasonally adjusted: the current account's credits and debits, or exports and imports of goods and services. The four-quarter sums begin at the end of 1999.
- [Listed companies' value](?help=listed-companies), from 2007: the OECD's financial balance sheets: the listed shares of the companies resident in Romania, by the quarter.
- [Bond yields](?help=yields): 6 and 12 months, 3, 5 and 10 years, daily from 2011-01-10, the 10-year by the month from 2005-04: 6.995% at 10 years on 2026-12-24.
- [Yields less the inflation target](?help=yields): t5 from 2011-01-10, t10 from 2006-01.
- [Yields less later inflation](?help=yields): i5 and i10, the years still to come at the target of 2.5%.
- [Yield spreads](?help=spreads): 10y–3y, ticked at the start, since there is no 2-year; and 10y–5y.
- [Policy rate](?help=policy-rates), from 2003-01-06: the National Bank of Romania's: 6.5% since 2024-08-08. The market rate is a box beside it: the overnight rate by the month from 1999-02, and from 2005-01-03 the average rate of each day's deals between banks.
- [Mortgage rates](?help=mortgages), monthly from 2007-01: the ECB's rates on new loans in lei to households in Romania for house purchase: the one fixed for over 1 to 5 years, ticked at the start, 5.44% in 2026-10; and the variable rate, 6.22%.
- [Inflation](?help=inflation), from 1991-10: the 12-month rise of consumer prices, Eurostat's harmonised index from 1996 and the national index before it, scaled to it: 6.7% in 2026-11.
- [Per capita](?help=per-capita): divided by the population the Population box draws, so from 1995.
- [Inflation adjusted](?help=constant-prices): at the consumer prices of one month, by the same index, from 1990-10.
- [Price index (CPI)](?help=price-index): the harmonised index from 1996-01, 2025 = 100, and before it, from 1990-10, the national index, scaled to it; unadjusted; no seasonally adjusted index is offered.
- [Population](?help=population): Eurostat's quarterly figures from 1995: 19.04 million in 2026-Q3. Its density is on [the Compare tab](?help=compare).
- [Share prices](?help=share-prices), from 1997-09: the nation's index, by the month, from the OECD.
- [Latest values](?help=latest-values): no quotes during the day for Romania; its yields end with the last working day the daily job has read.

## What this chart leaves out

- **Yields of other terms.** The fixing has the five above alone.
- **ROBOR and ROBID**, the rates at which banks offer to lend and to borrow: the rate drawn is that of the deals they made.
- **Mortgage rates fixed for over 5 years.** The ECB's of over 5 to 10 years ended in 2023-08, and those of over 10 years lack 95 of their 238 months.

## Its own controls

Under Romania's chart in the window, and under "Romania only" on the page, are the controls that set its chart alone: its yields and spreads, the policy rates and mortgage terms it draws, its levels of government, and the [limits of its axes](?help=limits): Min and Max on the left, Top and Bottom on the right, in lei unless another currency is named by its code (USD200b). On the command line each is written after Romania's prefix, `--ro:` or `--rou:`, as in `--ro:max:12`.

## The other nations

[Canada](?help=canada), [the United States](?help=united-states), [the United Kingdom](?help=united-kingdom), [Germany](?help=germany), [France](?help=france), [Portugal](?help=portugal), [Italy](?help=italy), [Spain](?help=spain), [the Netherlands](?help=netherlands), [Japan](?help=japan), [Australia](?help=australia), [Finland](?help=finland), [Ireland](?help=ireland), [Denmark](?help=denmark), [Norway](?help=norway), [South Korea](?help=south-korea), [India](?help=india), [China](?help=china), [Mexico](?help=mexico), [South Africa](?help=south-africa), [Brazil](?help=brazil), [Switzerland](?help=switzerland), [Sweden](?help=sweden), [New Zealand](?help=new-zealand), [Iceland](?help=iceland), [Poland](?help=poland), [Czechia](?help=czechia), [Hungary](?help=hungary), [the European Union](?help=european-union).

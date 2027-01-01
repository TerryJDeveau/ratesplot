# Switzerland

Switzerland's chart is drawn only when it is asked for: while its box is ticked, or when the command line names it, `--nations:ch` (or `che`) alone or with others, as in `--nations:ca,us,ch`. Its amounts are in Swiss francs, written CHF, its rates in percent a year. This page says what the chart holds for Switzerland; the page of each curve, linked below, gives its sources in full.

## Whose figures these are

- **The bond yields, the policy rate, the mortgage rates and the balance of payments are from the Swiss National Bank**: its [data portal](https://data.snb.ch) and, for the newest days of the 10-year, its [feed of current interest rates](https://www.snb.ch/public/rss/en/interestRates). [Its terms](https://data.snb.ch/en/disclaimer_copyright) let its figures be saved, passed on and used for purposes that aren't commercial. The message log names the bank when a chart draws from it, and a data file or a picture saved from the chart does too.
- **The rest** are Eurostat's, the IMF's and, on FRED, the Bank for International Settlements', the OECD's, the World Bank's and the Federal Reserve's; each curve's page says whose.

⚠ **No chart asks the Swiss National Bank for anything.** It asks that programs not keep asking its portal for figures to see whether there are new ones. So a job run once a day asks which edition of each table is out, fetches a table only when its edition is new, and keeps a copy, and the charts are drawn from that copy. The copy that comes with the program is brought up to date from GitHub as a chart is drawn, once there can be something new.

## The yields come a month at a time

⚠ The bank publishes its yields once a month, on the first working day, for every day of the month before. So towards the end of a month the lines of most terms end some weeks back. The 10-year alone goes on, to the working day before, from the bank's feed, which gives that term and no other. When the month's table comes out, its days take the feed's place.

The feed goes back four or five days and was first read on 2026-12-26, so the 10-year has no yield from 2026-12-01 to 12-17 until January's table brings those days: a break in its line.

## What the chart draws

At the start it draws the 10-year bond yield, the policy rate, the 10-year mortgage rate and inflation on the left, each with its latest value at its end; GDP, debt and interest on the right axis, other yields, yield spreads, the price index or the population when they are ticked.

- [TTM nominal GDP](?help=gdp), from the end of 1995 the sum of four quarters of gross domestic product at current prices, not seasonally adjusted, Eurostat's: CHF892 billion in the year to 2026-Q3. Before it, from 1980, the IMF's figure for each year.
- [Aggregate public debt](?help=debt), from the end of 1990: general government's, the BIS's: CHF206 billion in 2026-Q2, 23.2 % of GDP. ⚠ To 2007 one figure a year, then one a quarter. At market value too, the BIS's, from the end of 1995, when ticked under Aggregate debts.
- [TTM interest outlays](?help=interest), from the end of 1995: general government's, four quarters' sums, Eurostat's: CHF2.17 billion in the year to 2026-Q2, 0.24 % of GDP.
- [Debt and interest by level](?help=levels): the Confederation (Federal), the cantons, the municipalities, or the last two together, instead of the total.
- [Balance of payments](?help=payments), from 1983: the Swiss National Bank's, by quarter, not seasonally adjusted, in francs: the current account's credits (goods and services, primary and secondary income received) and debits, or exports and imports of goods and services. The four-quarter sums begin at the end of 1983.
- [Listed companies' value](?help=listed-companies), from 1975: the World Bank's, by the year: the companies on Switzerland's own exchanges, turned into francs at the year's last rate.
- [Bond yields](?help=yields): 1, 2, 3, 5, 7, 10 and 20 years from 1988-01-04 and 30 years from 1997-12-29, daily since 1998, and the 10-year by the month from 1955: 0.592% at 10 years on 2026-12-23. ⚠ Every term has been below zero, the 10-year from 2015 to 2022, at -1.072% at its lowest (2019-08-16).
- [Yield spreads](?help=spreads): 10y–2y, 30y–10y, 5y–2y, 30y–2y, 10y–5y, 20y–10y and 20y–5y.
- [Policy rate](?help=policy-rates), from 1946: the Swiss National Bank's discount rate, the middle of its target range from 2000, and the SNB policy rate from 2019-06-13: 0% since 2025-06-20.
- [Mortgage rates](?help=mortgages): the mean of the rates the banks publish, by month, fixed for 2, 3, 5 and 10 years from 2007-12 and variable from 1980: 2.09% over 10 years in 2026-10. ⚠ They are the rates asked, not those agreed on.
- [Inflation](?help=inflation), from 1956-01: the 12-month rise of Switzerland's consumer price index, 1.4% in 2026-11; 3.5% in 2022-08, the highest since 2000.
- [Per capita](?help=per-capita): divided by the population the Population box draws.
- [Inflation adjusted](?help=constant-prices): at the consumer prices of one month, by the same index, from 1955-01.
- [Price index (CPI)](?help=price-index): all items, December 2025 = 100, monthly from 1955-01; unadjusted; no seasonally adjusted index is offered.
- [Population](?help=population): the World Bank's midyear estimates on FRED ([POPTOTCHA647NWDB](https://fred.stlouisfed.org/series/POPTOTCHA647NWDB)), yearly from 1960, each year's drawn at its middle: 9.09 million in 2025. Its density is on [the Compare tab](?help=compare).
- [Share prices](?help=share-prices), from 1955-01: the nation's index, by the month, from the OECD.
- [Latest values](?help=latest-values): no quotes during the day for Switzerland.

## What this chart leaves out

- **An overnight rate.** Switzerland's is SARON. It belongs to SIX, the Swiss exchange, and the Swiss National Bank, which shows it, lets nobody take it from its pages for another use. So "market (none)" draws nothing. FRED's "call money rate" of Switzerland, one figure a month, isn't a stand-in for it: it is a quarter of a point under the policy rate on average, and as much as 2.9 points away in a month.
- **A yield less the inflation target.** The Swiss National Bank has no such target. It counts a rise of consumer prices of less than 2 % a year as stable prices, and falling prices as not, and aims at no figure within that.
- **A 3-month yield.** The Confederation's 3-month bill has one rate a month, with some months lacking, so it could be set beside none of the daily yields.

## Its own controls

Under Switzerland's chart in the window, and under "Switzerland only" on the page, are the controls that set its chart alone: the yields and spreads it draws, the mortgage rates, its debt at face value or market value or both under Aggregate debts, its levels of government, and the [limits of its axes](?help=limits): Min and Max on the left, Top and Bottom on the right, in CHF unless another currency is named by its code (USD1t). On the command line each is written after Switzerland's prefix, `--ch:` or `--che:`, as in `--ch:max:4`.

## The other nations

[Canada](?help=canada), [the United States](?help=united-states), [the United Kingdom](?help=united-kingdom), [Germany](?help=germany), [France](?help=france), [Portugal](?help=portugal), [Italy](?help=italy), [Spain](?help=spain), [the Netherlands](?help=netherlands), [Japan](?help=japan), [Australia](?help=australia), [Finland](?help=finland), [Ireland](?help=ireland), [Denmark](?help=denmark), [Norway](?help=norway), [South Korea](?help=south-korea), [India](?help=india), [China](?help=china), [Mexico](?help=mexico), [South Africa](?help=south-africa), [Brazil](?help=brazil), [Sweden](?help=sweden), [New Zealand](?help=new-zealand), [Iceland](?help=iceland), [Poland](?help=poland), [Czechia](?help=czechia), [Hungary](?help=hungary), [Romania](?help=romania), [the European Union](?help=european-union).

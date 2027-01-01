# Poland

Poland's chart is drawn only when it is asked for: while its box is ticked, or when the command line names it, `--nations:pl` (or `pol`) alone or with others, as in `--nations:ca,us,pl`. Its amounts are in Polish złotys (zł), its rates in percent a year. Poland is in the European Union but not in the euro area: it has kept the złoty, and its central bank, Narodowy Bank Polski, sets its own rates. This page says what the chart holds for Poland; the page of each curve, linked below, gives its sources in full.

## Whose figures these are

- **The overnight rate from 2005-01-24, POLONIA, is from Narodowy Bank Polski (nbp.pl)**, [its workbook](https://static.nbp.pl/dane/polonia/Stawka_POLONIA.xlsx). Its [terms](https://static.nbp.pl/dokumenty/regulaminy/regulamin_nbppl_en.pdf) let its figures be used if nbp.pl is named, with the day they were obtained and what was changed. Those quoted in this help were obtained on 2026-12-27 and run to 2026-12-18. One thing is changed: the workbook gives fractions of one, the program percent. The message log names the bank when a chart draws from it, with the last day of its figures ("data updated as at 2026-12-18"), and a data file or a picture saved from the chart does too. A figure the program works out from them is the program's, not the bank's.
- **The rest** are Eurostat's, the European Central Bank's (ECB), the Bank for International Settlements' (BIS), the International Monetary Fund's (IMF) and, on FRED, the OECD's; each curve's page says whose.

**No chart asks Narodowy Bank Polski for anything.** A job run once a day asks for its workbook and keeps a copy, and the charts are drawn from that copy. The one that comes with the program is brought up to date from GitHub as a chart is drawn.

## The złoty of 1995

Poland took four zeros off the złoty on 1995-01-01 ([the bank's page, in Polish](https://nbp.pl/pytania-i-odpowiedzi/)). Every amount and every exchange rate is in today's złotys at every date, as each source gives it, so nothing is converted: GDP was zł 0.25 billion in 1980, and a U.S. dollar cost 0.0004 złoty in 1957.

## ⚠ The inflation of 1990

Consumer prices rose by 1,200% in the year to March 1990, and by over 100% a year to January 1991. A chart with inflation that begins before then has a yield axis reaching 1,200%, on which every other line lies flat. A Max on the left keeps the peak off the chart: `--pl:max:40`.

## What the chart draws

At the start it draws the 10-year bond yield, the policy rate, the mortgage rate fixed for over 1 to 5 years and inflation on the left, each with its latest value at its end; GDP, debt and interest on the right axis, the overnight rate, the other mortgage rate, the price index or the population when they are ticked.

- [TTM nominal GDP](?help=gdp), from the end of 1995 the sum of four quarters of gross domestic product at current prices, not seasonally adjusted, Eurostat's: zł 4,091 billion in the year to 2026-Q3. Before it, from 1980, the IMF's figure for each year.
- [Aggregate public debt](?help=debt), from the end of 1995: general government consolidated gross debt, the ECB's year ends, then Eurostat's quarters from 2000-Q1: zł 2,598 billion in 2026-Q2, 64 % of GDP. At market value too, the BIS's, from 1998-Q4, when ticked under Aggregate debts.
- [TTM interest outlays](?help=interest), from 1995: general government's, Eurostat's: zł 104.1 billion in the year to 2026-Q2, 2.6 % of GDP.
- [Debt and interest by level](?help=levels): central or local government instead of the total, the debt by the quarter from 2000, the interest by the year from 1995. Poland has no state level.
- [Balance of payments](?help=payments), from 2004: Eurostat's, not seasonally adjusted: the current account's credits and debits, or exports and imports of goods and services. The four-quarter sums begin at the end of 2004.
- [Listed companies' value](?help=listed-companies), from 1998: the OECD's financial balance sheets: the listed shares of the companies resident in Poland, by the quarter from 2003-12, by the year before it.
- [Bond yields](?help=yields): 10 years, a monthly average, from 2001-01: 6.18% in 2026-11.
- [Yields less the inflation target](?help=yields): t10, from 2004-01, when the target of 2.5% began: 3.68% in 2026-11.
- [Yields less later inflation](?help=yields): i10, measured in full to the yield of 2016-11, in part from then on.
- [Policy rate](?help=policy-rates), from 1993-01-16: the bank's Lombard rate, and from 1998-02-26 its reference rate: 3.75% since 2026-03-05. The overnight rate is a box beside it: by the month from 1995-01, and POLONIA by the day from 2005-01-24.
- [Mortgage rates](?help=mortgages), monthly: the ECB's rates on new loans in złotys to households in Poland for house purchase: the one fixed for over 1 to 5 years, ticked at the start, from 2021-05, 6.13% in 2026-10; and the variable rate, from 2005-01, 5.74%.
- [Inflation](?help=inflation), from 1990-01: the 12-month rise of consumer prices, Eurostat's harmonised index from 1996 and the national index before it, scaled to it: 3.7% in 2026-11.
- [Per capita](?help=per-capita): divided by the population the Population box draws, so from 1995.
- [Inflation adjusted](?help=constant-prices): at the consumer prices of one month, by the same index, from 1989-01.
- [Price index (CPI)](?help=price-index): the harmonised index from 1996-01, 2025 = 100, and before it, from 1989-01, the national index, scaled to it; unadjusted; no seasonally adjusted index is offered.
- [Population](?help=population): Eurostat's quarterly figures from 1995: 37.18 million in 2026-Q3. Its density is on [the Compare tab](?help=compare).
- [Share prices](?help=share-prices), from 1991-05: the nation's index, by the month, from the OECD.
- [Latest values](?help=latest-values): no quotes during the day for Poland; its yield is monthly, so the line ends at the last month published.

## What this chart leaves out

- **Daily yields.** The bond exchange's daily fixing may be passed on only under a licence ([its policy](https://www.bondspot.pl/pub/Polityka_dan_rynk_tekst_jedn_wer._ang.pdf)), and no other official daily source was found.
- **Yields of other terms, and yield spreads.** Eurostat has the 10-year alone.
- **A 3-month yield.** Eurostat's 3-month rate is of loans between banks, not of the state's bills.
- **Mortgage rates fixed for over 5 years.** The ECB has no figure for them in most months since 2016.

## Its own controls

Under Poland's chart in the window, and under "Poland only" on the page, are the controls that set its chart alone: its yields, the policy rates and mortgage terms it draws, its debt at face value or market value or both under Aggregate debts, its levels of government, and the [limits of its axes](?help=limits): Min and Max on the left, Top and Bottom on the right, in zł unless another currency is named by its code (USD600b). On the command line each is written after Poland's prefix, `--pl:`, as in `--pl:max:8`; `pol` names it in `--nations` and `--base` alone, since `--pol` begins `--policy`.

## The other nations

[Canada](?help=canada), [the United States](?help=united-states), [the United Kingdom](?help=united-kingdom), [Germany](?help=germany), [France](?help=france), [Portugal](?help=portugal), [Italy](?help=italy), [Spain](?help=spain), [the Netherlands](?help=netherlands), [Japan](?help=japan), [Australia](?help=australia), [Finland](?help=finland), [Ireland](?help=ireland), [Denmark](?help=denmark), [Norway](?help=norway), [South Korea](?help=south-korea), [India](?help=india), [China](?help=china), [Mexico](?help=mexico), [South Africa](?help=south-africa), [Brazil](?help=brazil), [Switzerland](?help=switzerland), [Sweden](?help=sweden), [New Zealand](?help=new-zealand), [Iceland](?help=iceland), [Czechia](?help=czechia), [Hungary](?help=hungary), [Romania](?help=romania), [the European Union](?help=european-union).

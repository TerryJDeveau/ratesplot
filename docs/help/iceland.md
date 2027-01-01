# Iceland

Iceland's chart is drawn only when it is asked for: while its box is ticked, or when the command line names it, `--nations:is` (or `isl`) alone or with others, as in `--nations:ca,us,is`. Its amounts are in Icelandic krónur (IKr), its rates in percent a year. This page says what the chart holds for Iceland; the page of each curve, linked below, gives its sources in full.

## ⚠ Its 10-year yield is a real one

The one long yield of Iceland's that a program may read is that of bonds whose payments rise with consumer prices, so it is what the bonds pay above inflation: 2.89% in 2026-10, beside a policy rate of 8% and inflation of 5.8% in 2026-11. The chart draws it as what it is, "10-Year Real Yield" (r10), and has no 10-year yield of the ordinary kind. FRED lists the same figures, to 2022-08, as "10-Year: Main", without saying that they are index-linked.

So it isn't to be set beside other nations' 10-year yields, and [the Compare tab](?help=compare) leaves Iceland off their chart, with a note. Real 10-year beside real 10-year, `--compare:r10`, compares it with the United States, the United Kingdom, Germany, Mexico and Brazil.

The Central Bank of Iceland works out ordinary 3-, 5- and 10-year yields, but its site asks programs not to read the pages that hold them, so it isn't asked.

## Whose figures these are

- **The debt from 1998 is worked out from Statistics Iceland's figures**: the debt securities and the loans of its tables of [the government's financial assets and liabilities](https://px.hagstofa.is/pxen/pxweb/en/Efnahagur/Efnahagur__fjaropinber/), added up. They are published under the [Creative Commons Attribution 4.0 licence](https://creativecommons.org/licenses/by/4.0/) ([its terms](https://statice.is/publications/open-data-access)). The sum is the program's, not Statistics Iceland's. The message log names Statistics Iceland when a chart draws from it, and a data file or a picture saved from the chart does too.
- **The rest** are Eurostat's, the International Monetary Fund's (IMF), the Bank for International Settlements' (BIS) and, on FRED, the OECD's and the World Bank's.

**No chart asks Statistics Iceland for anything.** Its tables change once a year, and it turns away requests that follow one another closely. So a job run once a day asks for them and keeps a copy, and the charts are drawn from that copy. The one that comes with the program is brought up to date from GitHub as a chart is drawn.

## The debt's step in 1999

⚠ General government's debt goes from IKr265 billion at the end of 1998 to IKr498 billion a year later, and its interest from 24 to 50. That is a change in what is counted, not a borrowing: the state's Housing Financing Fund, which began on 1999-01-01, counts as government from then on. The figures are drawn as published.

## What the chart draws

At the start it draws the index-linked 10-year yield, the policy rate and inflation on the left, each with its latest value at its end; GDP, debt and interest on the right axis, the 5-year yield, the price index or the population when they are ticked.

- [TTM nominal GDP](?help=gdp), from the end of 1995 the sum of four quarters of gross domestic product at current prices, not seasonally adjusted, Eurostat's: IKr5,195 billion in the year to 2026-Q3. Before it, from 1980, the IMF's figure for each year.
- [Aggregate public debt](?help=debt), from 1982: general government's, at each year's end, there being no quarters of it: IKr2,801 billion at the end of 2025, 56 % of GDP; 137 % at its highest, at the end of 2011.
- [TTM interest outlays](?help=interest), from 1998: general government's, Eurostat's: IKr232 billion in the year to 2026-Q2, 4.5 % of GDP.
- [Debt and interest by level](?help=levels), from 1998: central or local government instead of the total.
- [Balance of payments](?help=payments), from the end of 1995: Eurostat's, by quarter, not seasonally adjusted: the current account's credits and debits, or exports and imports of goods and services.
- [Listed companies' value](?help=listed-companies): none; no source that a program may read publishes it.
- [Bond yields](?help=yields), by the month: r10, the index-linked 10-year, from 1992-01; and 5 years, from 1993-11 to 2022-08, when its source stopped.
- [Yields less the inflation target](?help=yields): t5, from 2001-03-27 to 2022-08.
- [Policy rate](?help=policy-rates), daily from 1998-03-02: 8% since 2026-08-19. The overnight rate between banks is a box beside it, by the month from 1998-06.
- [Inflation](?help=inflation), from 1940-01: the 12-month rise of consumer prices: 5.8% in 2026-11, and 102.2% at its highest, in 1983-08.
- [Per capita](?help=per-capita): divided by the population the Population box draws.
- [Inflation adjusted](?help=constant-prices): at the consumer prices of one month, by the same index.
- [Price index (CPI)](?help=price-index): consumer prices, all items, monthly from 1939-01, 2010 = 100; unadjusted; no seasonally adjusted index is offered.
- [Population](?help=population): the World Bank's midyear estimates on FRED, yearly from 1960: 391,900 in 2025. Its density is on [the Compare tab](?help=compare).
- [Share prices](?help=share-prices), from 1993-01: the nation's index, by the month, from the OECD.
- [Latest values](?help=latest-values): no quotes during the day for Iceland; its yields are monthly, so each line ends at the last month published.

## What this chart leaves out

- **Ordinary yields after 2022-08, and any of 10 years.** They are the Central Bank's (above).
- **A 3-month yield.** The IMF's series of that name is, from 2010, the rate between banks, not the Treasury's.
- **A yield spread.** Its two terms are an ordinary yield and a real one.
- **A mortgage rate.** The IMF has a "lending rate" for Iceland, the banks' average on all their loans, which isn't one ([Mortgage rates](?help=mortgages)).

## Its own controls

Under Iceland's chart in the window, and under "Iceland only" on the page, are the controls that set its chart alone: its yields, the policy or overnight rate, its levels of government, and the [limits of its axes](?help=limits): Min and Max on the left, Top and Bottom on the right, in IKr unless another currency is named by its code (USD20b). On the command line each is written after Iceland's prefix, `--is:` or `--isl:`, as in `--is:max:12`.

## The other nations

[Canada](?help=canada), [the United States](?help=united-states), [the United Kingdom](?help=united-kingdom), [Germany](?help=germany), [France](?help=france), [Portugal](?help=portugal), [Italy](?help=italy), [Spain](?help=spain), [the Netherlands](?help=netherlands), [Japan](?help=japan), [Australia](?help=australia), [Finland](?help=finland), [Ireland](?help=ireland), [Denmark](?help=denmark), [Norway](?help=norway), [South Korea](?help=south-korea), [India](?help=india), [China](?help=china), [Mexico](?help=mexico), [South Africa](?help=south-africa), [Brazil](?help=brazil), [Switzerland](?help=switzerland), [Sweden](?help=sweden), [New Zealand](?help=new-zealand), [Poland](?help=poland), [Czechia](?help=czechia), [Hungary](?help=hungary), [Romania](?help=romania), [the European Union](?help=european-union).

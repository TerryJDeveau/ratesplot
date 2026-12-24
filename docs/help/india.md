# India

India's chart is drawn only when it is asked for: while its box is ticked, or when the command line names it, `--nations:in` (or `ind`) alone or with others, as in `--nations:ca,us,in`. Its amounts are in rupees (₹), its rates in percent a year; the program counts in thousands, millions, billions and trillions, not in lakhs and crores (₹1 trillion is 1 lakh crore). India's government keeps its accounts by a fiscal year from April to March, so figures given once a year stand at 31 March. This page says what the chart holds for India; the page of each curve, linked below, gives its sources in full.

## What it doesn't draw yet

Four things are published by the Reserve Bank of India, on its own site, which the program doesn't ask: what India's governments pay in interest, their debt by level (the Centre's and the states'), the overnight call rate and the rate on housing loans. So India's chart has no interest, no levels, no overnight rate and no mortgage rate, and says so in the message log when one is asked for.

## An inflation target since 2016

India's government sets the Reserve Bank's inflation target for five years at a time: 4% a year in the consumer price index, within a band of 2 to 6%, from 2016-08-05 ([the Bank's annual report](https://www.rbi.org.in/Scripts/AnnualReportPublications.aspx?Id=1176)), again from 2021-04-01 ([its account of the renewal](https://www.rbi.org.in/Scripts/PublicationsView.aspx?id=23171)) and from 2026-04-01 to 2031-03-31 ([the Bulletin](https://www.rbi.org.in/Scripts/BS_ViewBulletin.aspx?Id=24174)). So t10, the 10-year less that target, is offered from 2016-08-05, and the years to come of i10 are taken at 4%. The agreement of 2015 that came before it, below 6% by January 2016 and then 4%, is not drawn.

## What the chart draws

At the start it draws the 10-year bond yield, the policy rate and inflation on the left, each with its latest value at its end; GDP and debt on the right axis, the price index or the population when they are ticked.

- [TTM nominal GDP](?help=gdp), from 1997: the sum of four quarters of gross domestic product at current prices. From 2005 the IMF's figures on FRED ([NGDPNSAXDCINQ](https://fred.stlouisfed.org/series/NGDPNSAXDCINQ)), not seasonally adjusted, on the base year 2022-23: ₹363.6 trillion in the year to 2026-Q3. Before it the OECD's, on FRED ([INDGDPNQDSMEI](https://fred.stlouisfed.org/series/INDGDPNQDSMEI)), seasonally adjusted, on the base year 2011-12, which counts 3.9 % more: divided by 1.0391, its ratio to the newer figures over every fiscal year from 2004-05 to 2019-20. So percentages of GDP before 2022 come out up to 3.9 % of themselves above those published at the time.
- [Aggregate public debt](?help=debt), from 1981: the liabilities of the central and state governments together, less what they owe each other, **at face value**, the BIS's figures as FRED carries them ([QINGANXDCA](https://fred.stlouisfed.org/series/QINGANXDCA)): ₹295.5 trillion in 2026-Q2, 84 % of GDP. It is measured once a year, at 31 March; the quarters between lie on a straight line, and those after the last 31 March are an estimate.
- [Balance of payments](?help=payments), from 1975: the IMF's balance of payments, by quarter, not seasonally adjusted, in U.S. dollars, each quarter turned into rupees at its average exchange rate: the current account's credits (goods and services, primary and secondary income received) and debits, or exports and imports of goods and services. The four-quarter sums begin at the end of 1975.
- [Bond yields](?help=yields), from 2005-01: the 10-year alone, a monthly average drawn across its month: the OECD's long-term interest rate on FRED ([INDIRLTLT01STM](https://fred.stlouisfed.org/series/INDIRLTLT01STM)) from 2011-12, and before it the IMF's rate of a government bond ([INTGSBINM193N](https://fred.stlouisfed.org/series/INTGSBINM193N)). No other terms, and so no yield spreads; t10 and i10 are offered.
- [Policy rates](?help=policy-rates): the Reserve Bank's Bank Rate from 1946, then its repo rate from 2001-04-03, daily, as the Bank for International Settlements joins them. ⚠ India's days reach the BIS weeks late: the line stops at the last of them, and a change since then isn't drawn. No overnight market rate, so the market box says "(none)".
- [Inflation](?help=inflation), from 1958-01: the 12-month rise of India's consumer price index, all items, as the IMF publishes it.
- [TTM interest outlays](?help=interest), [levels of government](?help=levels), [mortgage rates](?help=mortgages): none (above).
- [Per capita](?help=per-capita): divided by the population the Population box draws.
- [Inflation adjusted](?help=constant-prices): at the consumer prices of one month, by the same index, from 1957-01.
- [Price index (CPI)](?help=price-index): the IMF's consumer price index for India, all items, 2024 = 100, monthly from 1957-01; unadjusted; no seasonally adjusted index is offered.
- [Population](?help=population): the World Bank's midyear estimates on FRED ([POPTOTINA647NWDB](https://fred.stlouisfed.org/series/POPTOTINA647NWDB)), yearly from 1960, each year's drawn at its middle: 1,463.9 million in 2025. Its density, on [the Compare tab](?help=compare), is about 4 % low: the area it is divided by takes in land India claims and doesn't administer.
- [Latest values](?help=latest-values): no quotes during the day for India; its yield is a monthly average, so the line ends at the last month published.

## Its own controls

Under India's chart in the window, and under "India only" on the page, are the controls that set its chart alone: the policy rates it draws, its yields less target and less later inflation, and the [limits of its axes](?help=limits): Min and Max on the left, Top and Bottom on the right, in ₹ unless another currency is named by its code (USD5t). On the command line each is written after India's prefix, `--ind:`, as in `--ind:max:10`; `in` names it in `--nations` alone, since `--in:` would be `--interest`.

## The other nations

[Canada](?help=canada), [the United States](?help=united-states), [the United Kingdom](?help=united-kingdom), [Germany](?help=germany), [France](?help=france), [Portugal](?help=portugal), [Italy](?help=italy), [Spain](?help=spain), [the Netherlands](?help=netherlands), [Japan](?help=japan), [Australia](?help=australia), [Finland](?help=finland), [Ireland](?help=ireland), [Denmark](?help=denmark), [Norway](?help=norway), [South Korea](?help=south-korea).

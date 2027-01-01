# China

China's chart is drawn only when it is asked for: while its box is ticked, or when the command line names it, `--nations:cn` (or `chn`) alone or with others, as in `--nations:ca,us,cn`. Its amounts are in yuan, written CN¥ so that they aren't taken for yen, its rates in percent a year; the program counts in thousands, millions, billions and trillions, not in wan and yi (CN¥1 trillion is 10,000 yi). This page says what the chart holds for China; the page of each curve, linked below, gives its sources in full.

## Whose figures these are

Much of the chart is as China's Ministry of Finance (中华人民共和国财政部) publishes it, and is named here as its source: the bond yields, from [its Government Bond Yield Curve](http://zwgls.mof.gov.cn/zt/gzsylqs/), which China's central securities depository works out for it from quotes, deals and issue prices; the debt of local governments, from [its monthly releases](https://zwgls.mof.gov.cn/tjsj/); and the interest on local governments' special debt, from the yearly notes with its final accounts. The debt of central government is the World Bank's, from its [Quarterly Public Sector Debt](https://www.worldbank.org/en/programs/debt-statistics/qpsd) database, under [its licence](https://www.worldbank.org/ext/en/legal/terms-conditions/datasets) (CC BY 4.0). The newest years' interest is from the China Statistical Yearbook of the National Bureau of Statistics (<https://www.stats.gov.cn/sj/ndsj/>). A data file exported from the chart names them too.

⚠ No chart asks the ministry or the World Bank for anything: the program's daily job reads what is new, and a chart reads what the job last wrote. A day's yields are published at about 17:30 in Beijing and are in the chart from the next morning (UTC), so a chart ends one to three days short of today, longer in a holiday.

## What this chart leaves out

- **The People's Bank of China's own policy rate.** Its site doesn't let programs in, so the chart draws the rate banks lend at instead, under that name ([Policy rates](?help=policy-rates)), and the comparison of policy rates leaves China off.
- **An inflation target.** The government names a figure for the year's rise in prices each spring (2% for 2025 and 2026, by press reports), but the People's Bank has no target of its own like the other central banks', so no yield less an inflation target is drawn, and a yield less later inflation is drawn only for the terms that are over.
- **An overnight rate, mortgage rates and inflation-linked bonds**: none is on a source a program may read.
- **The debt of the companies local governments borrow through** ("financing vehicles"), in the official debt. The IMF's estimate of the debt, a box beside it, takes in part of it.

## What the chart draws

At the start it draws the 10-year bond yield, the lending rate and inflation on the left, each with its latest value at its end; GDP, debt and interest on the right axis, other yields, yield spreads, the price index or the population when they are ticked.

- [TTM nominal GDP](?help=gdp), from the end of 1992: the sum of four quarters of gross domestic product at current prices, not seasonally adjusted, the IMF's ([CHN.B1GQ.V.NSA.XDC.Q](https://api.imf.org/external/sdmx/2.1/data/IMF.STA,QNEA/CHN.B1GQ.V.NSA.XDC.Q)): CN¥145.9 trillion in the year to 2026-Q3.
- [Aggregate public debt](?help=debt), two to choose from. **Official**, ticked at the start, from the end of 2016: what the central government and the local governments owe by law, CN¥102.7 trillion in 2026-Q2, 71 % of GDP. **IMF estimate**, from the end of 1995: the IMF staff's, which takes in part of the financing vehicles' debt, CN¥146.3 trillion in 2026-Q2, 102 % of GDP.
- [TTM interest outlays](?help=interest), from the end of 2018: what the central and local governments pay, each year's sum at its last day: CN¥2.32 trillion in 2025, 1.7 % of GDP. From 2005 to 2018 the interest their general budgets pay, a dotted curve of its own.
- [Debt and interest by level](?help=levels): central or local government instead of the total, the central debt from the end of 2009, the local from the end of 2016.
- [Balance of payments](?help=payments), from 2005: the IMF's, by quarter, not seasonally adjusted, in U.S. dollars, each quarter turned into yuan at its average exchange rate: the current account's credits (goods and services, primary and secondary income received) and debits, or exports and imports of goods and services. The four-quarter sums begin at the end of 2005.
- [Listed companies' value](?help=listed-companies), from 2003: the World Bank's, by the year: the companies on China's own exchanges, turned into yuan at the year's last rate.
- [Bond yields](?help=yields), every working day from 2006-03-01: 3 and 6 months, 1, 2, 3, 5, 7, 10 and 30 years. 1.54% at 10 years on 2026-12-24.
- [Lending rate](?help=policy-rates), from 1996: the rate on banks' one-year loans, the central bank's benchmark to 2019-08-19 and the loan prime rate since, daily, as the Bank for International Settlements publishes them. 3% since 2025-05-20.
- [Inflation](?help=inflation), from 1987-01: the 12-month rise of China's consumer price index, as the IMF publishes it, one wrong month mended.
- [Per capita](?help=per-capita): divided by the population the Population box draws.
- [Inflation adjusted](?help=constant-prices): at the consumer prices of one month, by the same index, from 1986-01.
- [Price index (CPI)](?help=price-index): the IMF's consumer price index for China, all items, 2010 = 100, monthly from 1986-01; unadjusted; no seasonally adjusted index is offered.
- [Population](?help=population): the World Bank's midyear estimates on FRED ([POPTOTCNA647NWDB](https://fred.stlouisfed.org/series/POPTOTCNA647NWDB)), yearly from 1960, each year's drawn at its middle: 1,406.6 million in 2025. Its density is on [the Compare tab](?help=compare).
- [Share prices](?help=share-prices), from 1999-01: the nation's index, by the month, from the OECD.
- [Latest values](?help=latest-values): no quotes during the day for China; its yields end at the last day the program holds.

## Its own controls

Under China's chart in the window, and under "China only" on the page, are the controls that set its chart alone: the yields and spreads it draws, its lending rate, its official debt or the IMF's estimate or both under Aggregate debts, its levels of government, and the [limits of its axes](?help=limits): Min and Max on the left, Top and Bottom on the right, in CN¥ unless another currency is named by its code (USD20t). On the command line each is written after China's prefix, `--cn:`, as in `--cn:max:6`.

## The other nations

[Canada](?help=canada), [the United States](?help=united-states), [the United Kingdom](?help=united-kingdom), [Germany](?help=germany), [France](?help=france), [Portugal](?help=portugal), [Italy](?help=italy), [Spain](?help=spain), [the Netherlands](?help=netherlands), [Japan](?help=japan), [Australia](?help=australia), [Finland](?help=finland), [Ireland](?help=ireland), [Denmark](?help=denmark), [Norway](?help=norway), [South Korea](?help=south-korea), [India](?help=india), [Mexico](?help=mexico), [South Africa](?help=south-africa), [Brazil](?help=brazil), [Switzerland](?help=switzerland), [Sweden](?help=sweden), [New Zealand](?help=new-zealand), [Iceland](?help=iceland), [Poland](?help=poland), [Czechia](?help=czechia), [Hungary](?help=hungary), [Romania](?help=romania), [the European Union](?help=european-union).

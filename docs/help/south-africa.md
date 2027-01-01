# South Africa

South Africa's chart is drawn only when it is asked for: while its box is ticked, or when the command line names it, `--nations:za` (or `zaf`) alone or with others, as in `--nations:ca,us,za`. Its amounts are in rand, written R, its rates in percent a year. This page says what the chart holds for South Africa; the page of each curve, linked below, gives its sources in full.

## The debt drawn is the national government's

⚠ The figures the Bank for International Settlements, FRED and the International Monetary Fund publish as South Africa's "general government" debt are the national government's alone. At 2026-03-31 they came to 1.005 times the National Treasury's own gross loan debt; what the municipalities owe isn't in them. So the chart names the curve "South African National Government Debt", and the comparison names it "South Africa (national)".

General government's, the World Bank's, is a box beside it, unticked: "South African General Government Debt (every liability)". It takes in the provinces, the municipalities, the public entities and the social security funds, and it counts more than bonds and loans: unpaid bills, pension and insurance schemes and special drawing rights are 14 % of it. Beside another nation's debt the national government's is the nearer measure of what was borrowed. [Aggregate public debt](?help=debt) says more.

Provinces and municipalities hold hardly any debt of their own, 1.1 % of the national debt together in 2025, so South Africa's chart has no levels of government to choose.

## GDP was revised in October 2026

Statistics South Africa published a new GDP on 2026-10-29, about 5 % larger, back to 1993. The chart draws the new one, so its shares of GDP are smaller than those printed before that day: the debt is 74.6 % of GDP in 2026-Q2, where the BIS, with the older GDP, printed 78.3.

## Whose figures these are

The national government's interest from 2024-07 is from the National Treasury, Republic of South Africa: the "Debt-service costs" of its monthly statement of the National Revenue Fund ([its archive](https://archive.treasury.gov.za/comm_media/press/monthly/2610/04-08/Hardcoded%20April%202026%20to%20August.xlsx)). Its [terms](https://www.treasury.gov.za/SitePages/Footer/Copyright.aspx) allow its material to be copied for non-commercial use with the Treasury named, so the message log names it with its last month, and a data file exported from the chart does too. The program asks the Treasury for nothing: the months are kept with it, and a later statement's are added by hand.

General government's debt is the World Bank's, from its [Quarterly Public Sector Debt](https://www.worldbank.org/en/programs/debt-statistics/qpsd) database, under [its licence](https://www.worldbank.org/ext/en/legal/terms-conditions/datasets) (CC BY 4.0). The rest are the IMF's, the Bank for International Settlements' and, on FRED, the OECD's, the BIS's, the World Bank's and the Federal Reserve's; each curve's page says whose.

## What the chart draws

At the start it draws the 10-year bond yield, the repo rate, the prime lending rate and inflation on the left, each with its latest value at its end; GDP, debt and interest on the right axis, the 3-month yield, the yield spread, the price index or the population when they are ticked.

- [TTM nominal GDP](?help=gdp), from the end of 1993 the sum of four quarters of gross domestic product at current prices, not seasonally adjusted, the IMF's ([ZAF.B1GQ.V.NSA.XDC.Q](https://api.imf.org/external/sdmx/2.1/data/IMF.STA,QNEA/ZAF.B1GQ.V.NSA.XDC.Q)): R8.41 trillion in the year to 2026-Q3. Before it, from the end of 1960, the OECD's on FRED ([ZAFGDPNQDSMEI](https://fred.stlouisfed.org/series/ZAFGDPNQDSMEI)), seasonally adjusted, which a sum of four quarters hardly shows, and brought to the newer figures' level by the ratio of the two over 1993, 1.0085. That stretch is worked out by the program, not published so.
- [Aggregate public debt](?help=debt), two to choose from. **National government**, ticked at the start, from the end of 1946: R6.21 trillion in 2026-Q2, 74.6 % of GDP. **General government**, from 2016-Q1: R6.92 trillion in 2026-Q1, 84.3 % of GDP.
- [TTM interest outlays](?help=interest), from March 1973: what the national government pays, by fiscal year to March, and from 2005-03 twelve months' sums at each month's end: R418.7 billion in the year to 2026-08, 5.0 % of GDP. The IMF's figures to 2024-06, the National Treasury's after.
- [Balance of payments](?help=payments), from the end of 1960: the IMF's, by quarter, not seasonally adjusted, in U.S. dollars, each quarter turned into rand at its average exchange rate: the current account's credits (goods and services, primary and secondary income received) and debits, or exports and imports of goods and services.
- [Listed companies' value](?help=listed-companies), from 1981: the World Bank's, by the year: the companies on South Africa's own exchanges, turned into rand at the year's last rate.
- [Bond yields](?help=yields), by the month, from 1957-01: 10 years, bonds of 10 years and over, the OECD's on FRED: 8.76% in 2026-11; and 3 months, the 91-day Treasury bill, the IMF's: 7.10% in 2026-10. t10 and i10 are offered.
- [Yield spreads](?help=spreads): 10y–3m, the one pair its two terms make.
- [Policy rate](?help=policy-rates), from 1983-12-12: the Reserve Bank's Bank Rate, its repo rate set at auctions from 1998-03-09, and the repo rate it sets itself from 1999-11-25: 7.25% since 2026-09-25. The money market rate is a box beside it, by the month from 1976-04.
- [Prime lending rate](?help=mortgages), from 1957-01: by the month, and from 2001-09-05 by the day, worked out as the repo rate plus 3.50 points: 10.75%.
- [Inflation](?help=inflation), from 1923-01: the 12-month rise of consumer prices, 5.4% in 2026-11; 20.9% in 1986-01.
- [Per capita](?help=per-capita): divided by the population the Population box draws.
- [Inflation adjusted](?help=constant-prices): at the consumer prices of one month, by the same index, from 1922-01.
- [Price index (CPI)](?help=price-index): consumer prices, all items, 2010 = 100, monthly from 1922-01; unadjusted; no seasonally adjusted index is offered.
- [Population](?help=population): the World Bank's midyear estimates on FRED ([POPTOTZAA647NWDB](https://fred.stlouisfed.org/series/POPTOTZAA647NWDB)), yearly from 1960, each year's drawn at its middle: 64.7 million in 2025. It has no step where four homelands left South Africa's own counts, from 1976 to 1981, nor where they came back in 1994, so it seems to count the whole territory throughout.
- [Share prices](?help=share-prices), from 1960-01: the nation's index, by the month, from the OECD.
- [Latest values](?help=latest-values): no quotes during the day for South Africa; its yields are monthly averages, so each line ends at the last month published.

## What this chart leaves out

- **A daily yield, and any bond term but the 10-year.** They are the South African Reserve Bank's and the stock exchange's, on sites a program may not read.
- **Real yields**: no source the program may ask has the yields of its inflation-linked bonds.
- **A mortgage rate.** Home loans are priced from the prime rate, which the chart draws and doesn't call a mortgage rate ([Mortgage rates](?help=mortgages)).

## Its own controls

Under South Africa's chart in the window, and under "South Africa only" on the page, are the controls that set its chart alone: its yields, its repo or money market rate, the prime rate's margin, the national government's debt or general government's or both under Aggregate debts, and the [limits of its axes](?help=limits): Min and Max on the left, Top and Bottom on the right, in R unless another currency is named by its code (USD300b). On the command line each is written after South Africa's prefix, `--za:` or `--zaf:`, as in `--za:max:16` or `--za:prime:-0.5`.

## The other nations

[Canada](?help=canada), [the United States](?help=united-states), [the United Kingdom](?help=united-kingdom), [Germany](?help=germany), [France](?help=france), [Portugal](?help=portugal), [Italy](?help=italy), [Spain](?help=spain), [the Netherlands](?help=netherlands), [Japan](?help=japan), [Australia](?help=australia), [Finland](?help=finland), [Ireland](?help=ireland), [Denmark](?help=denmark), [Norway](?help=norway), [South Korea](?help=south-korea), [India](?help=india), [China](?help=china), [Mexico](?help=mexico), [Brazil](?help=brazil), [Switzerland](?help=switzerland), [Sweden](?help=sweden), [New Zealand](?help=new-zealand), [Iceland](?help=iceland), [Poland](?help=poland), [Czechia](?help=czechia), [Hungary](?help=hungary), [Romania](?help=romania), [the European Union](?help=european-union).

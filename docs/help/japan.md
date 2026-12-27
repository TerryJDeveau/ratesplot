# Japan

Japan's chart is drawn only when it is asked for: while its box is ticked, or when the command line names it, `--nations:jp` (or `jpn`) alone or with others, as in `--nations:ca,us,jp`. Its amounts are in yen (¥), its rates in percent a year. This page says what the chart holds for Japan; the page of each curve, linked below, gives its sources in full.

## What the chart draws

At the start it draws the 10-year bond yield, the policy rate and inflation on the left, each with its latest value at its end; GDP and debt on the right axis, other yields, yield spreads, the price index or the population when they are ticked. No interest is drawn: Japan publishes no quarterly figures of it.

- [TTM nominal GDP](?help=gdp), from 1994-Q4: the mean of four quarters' annual rates of the Cabinet Office's nominal GDP, seasonally adjusted, as FRED carries it ([JPNNGDP](https://fred.stlouisfed.org/series/JPNNGDP), from 1994-Q1; equal to the Cabinet Office's own table in all 131 quarters to 2026-Q3).
- [Aggregate public debt](?help=debt), from 1980: general government's loans and debt securities at face value, the BIS's figures at each quarter's end from 1997-Q4, as FRED carries them ([QJPGANXDCA](https://fred.stlouisfed.org/series/QJPGANXDCA)), and before them the Bank of Japan's at the end of each fiscal year (March) from 1980, brought to their level. In 2026-Q2 they were ¥1,300.8 trillion, 192 % of GDP. With Market value ticked under Aggregate debts, the loans and debt securities in the Bank of Japan's flow of funds, the bonds at market prices: ¥1,273.8 trillion in 2026-Q2.
- [TTM interest outlays](?help=interest): not drawn. Japan's interest paid is published yearly, by fiscal year, in the Cabinet Office's national accounts; there are no quarterly figures (the IMF's quarterly government finance statistics hold none for Japan).
- [Balance of payments](?help=payments), from 1996-01: the Bank of Japan's balance of payments (the IMF's sixth manual), monthly, not seasonally adjusted: the current account's credits (goods exports, services, primary and secondary income received) and debits, or exports and imports of goods and services; the twelve-month sums begin in 1996-12. Credits less debits equal the Bank's current account balance in every month.
- [Debt and interest by level](?help=levels): the debt of central or local government instead of the total, from the Bank of Japan's flow of funds, so at market value, each March from 1980 to 1997, then each quarter's end. Japan has no state level; its social security funds are no level of the chart. In 2026-Q2 central government owed ¥1,113.9 trillion and local governments ¥156.8 trillion; with the social security funds' ¥3.1 trillion they add up to the total at market value exactly. No interest by level.
- [Bond yields](?help=yields): the Ministry of Finance's yields of Japanese government bonds at constant maturities, daily: the 1-, 2-, 3-, 5- and 7-year from 1974-09-24, the 10-year from 1986-07-05, the 20-year from 1986-12-01 and the 30-year from 1999-09-02. Its 15-, 25- and 40-year terms are not drawn: the program has no such term. No real yields.
- [Policy rates](?help=policy-rates): the Bank of Japan's uncollateralized overnight call rate, its operating target most years since 1995 and since 2024: daily from 1998-01-05, its monthly averages from 1985-07 before, and the collateralized call rate's monthly averages from 1960-01 before that. The Bank publishes no series of its target itself. The call rate is also Japan's overnight market rate, so "market" alone draws the same rate, and with "target" ticked it is drawn once.
- [Inflation](?help=inflation), from 1956-01: the 12-month rise of Japan's consumer price index, all items, as the IMF publishes it. The consumption tax's rise of 2014-04 shows as a step a year long.
- [Mortgage rates](?help=mortgages): none for Japan. Its source, the Japan Housing Finance Agency, is not a host the program asks.
- [Per capita](?help=per-capita): divided by the population the Population box draws.
- [Inflation adjusted](?help=constant-prices): at the consumer prices of one month, by the same index, from 1955-01.
- [Price index (CPI)](?help=price-index): the IMF's consumer price index for Japan, all items, 2020 = 100, monthly from 1955-01; unadjusted; no seasonally adjusted index is offered.
- [Population](?help=population): the World Bank's midyear estimates on FRED ([POPTOTJPA647NWDB](https://fred.stlouisfed.org/series/POPTOTJPA647NWDB)), yearly from 1960, each year's drawn at its middle.
- [Latest values](?help=latest-values): no quotes during the day for Japan; its yields end at the Ministry's last day, the day before.

## Its own controls

Under Japan's chart in the window, and under "Japan only" on the page, are the controls that set its chart alone: the yield terms, spreads and policy rates it draws, its debt at face value or market value or both under Aggregate debts, its levels of government, and the [limits of its axes](?help=limits): Min and Max on the left, Top and Bottom on the right, in ¥ unless another currency is named by its code (USD20t). On the command line each is written after Japan's prefix, `--jp:` or `--jpn:`, as in `--jp:max:8` or `--jp:aggregate:gross,market` (`gross` its debt at face value, `market` at market value).

## The other nations

[Canada](?help=canada), [the United States](?help=united-states), [the United Kingdom](?help=united-kingdom), [Germany](?help=germany), [France](?help=france), [Portugal](?help=portugal), [Italy](?help=italy), [Spain](?help=spain), [the Netherlands](?help=netherlands), [Australia](?help=australia), [Finland](?help=finland), [Ireland](?help=ireland), [Denmark](?help=denmark), [Norway](?help=norway), [South Korea](?help=south-korea), [India](?help=india), [China](?help=china), [Mexico](?help=mexico), [South Africa](?help=south-africa), [Brazil](?help=brazil), [Switzerland](?help=switzerland), [Sweden](?help=sweden), [New Zealand](?help=new-zealand).

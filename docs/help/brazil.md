# Brazil

Brazil's chart is drawn only when it is asked for: while its box is ticked, or when the command line names it, `--nations:br` (or `bra`) alone or with others, as in `--nations:ca,us,br`. Its amounts are in reais, written R$, its rates in percent a year. This page says what the chart holds for Brazil; the page of each curve, linked below, gives its sources in full.

## Drawn from 1995

1995 is the first whole year of the real, which began on 1994-07-01. Before it prices rose by up to 82 % in a month (1990-03) and the overnight rate reached 790,799% a year (1990-02-19), so those years can't be read on either axis, and an amount in reais of one quarter would add up money of very different worth. The rates, GDP and the balance of payments are therefore drawn from 1995 and the price index from 1994-12, though some of their sources go further back. The population alone is drawn from 1960.

## Whose figures these are

- **The bond yields are from Brazil's National Treasury**: Tesouro Nacional (Tesouro Transparente), [Taxas dos Títulos Ofertados pelo Tesouro Direto](https://www.tesourotransparente.gov.br/ckan/dataset/taxas-dos-titulos-ofertados-pelo-tesouro-direto), under the [Open Database License](https://opendatacommons.org/licenses/odbl/1-0/) (ODbL). ⚠ No chart asks the Treasury for them: it takes from under a second to half a minute to answer, so the program's daily job reads what is new and a chart reads what the job last wrote. The last day drawn is usually one to three days before today, longer in a holiday.
- **The policy, overnight and home loan rates are from the Central Bank of Brazil**: Banco Central do Brasil (<https://www.bcb.gov.br>), its time series service, under the same licence.
- **The debt by the central bank's measure and GDP to 1996-11** are the bank's too, by [its leave](https://www.bcb.gov.br/acessoinformacao/politicaprivacidade) to reproduce what its site holds, unaltered and the source named.
- **The rest** are the IMF's and, on FRED, the Bank for International Settlements', the World Bank's and the Federal Reserve's; each curve's page says whose.

The licence lets anyone use, copy and publish the figures with the source and the licence named, and asks that a table made from them and published stay under it. So the program's own tables of them are under it, the message log names the source and the licence when a chart draws from it, and a data file or a picture saved from the chart does too.

## The two debts

The debt ticked at the start is general government's as the BIS and the IMF give it: R$12.63 trillion in 2026-Q2, 95.1 % of GDP. The one Brazil itself quotes is its central bank's measure, a box beside it, unticked: R$10.81 trillion at the same date, 81.4 %.

⚠ The whole of the difference, R$1.82 trillion then and R$1.63 trillion at the end of 2026-10, is Treasury bonds the central bank holds and hasn't lent out. The first debt counts every Treasury bond, whoever holds it, as other nations' figures do, so it is the one to set beside theirs. [Aggregate public debt](?help=debt) says more.

## Interest, gross

⚠ The interest drawn isn't the headline figure in Brazil. It is gross, what the federal government, the states and the municipalities owe in interest as it accrues, the IMF's: R$1.40 trillion in the year to 2026-Q2, 10.5 % of GDP. The headline is the central bank's, net of the interest the public sector is owed and with the bank's own result in it, the gains and losses of its currency swaps among them: R$1.16 trillion over the same twelve months. ⚠ The IMF's figures change what they count at 2020: [TTM interest outlays](?help=interest) says how.

## GDP is to be rebased

Brazil's statistics office (IBGE) has announced national accounts with 2021 as their reference year, in the place of 2010. They weren't out on 2026-12-25. When they come, GDP changes, and every percentage of GDP on this chart with it.

## What the chart draws

At the start it draws the 10-year bond yield, the target for the Selic rate, the rate on new home loans and inflation on the left, each with its latest value at its end; GDP, debt and interest on the right axis, other yields, yield spreads, the price index or the population when they are ticked.

- [TTM nominal GDP](?help=gdp), from the end of 1996 the sum of four quarters of gross domestic product at current prices, not seasonally adjusted, the IMF's ([BRA.B1GQ.V.NSA.XDC.Q](https://api.imf.org/external/sdmx/2.1/data/IMF.STA,QNEA/BRA.B1GQ.V.NSA.XDC.Q)): R$13.48 trillion in the year to 2026-Q3. Before it, from the end of 1995, twelve months of the central bank's figures, which add up to the IMF's quarters.
- [Aggregate public debt](?help=debt), two to choose from. **The BIS's measure**, ticked at the start, at each quarter's end from 1998-Q1. **The central bank's measure**, at each month's end from 2006-12: R$11.27 trillion at the end of 2026-10.
- [TTM interest outlays](?help=interest), from the end of 2010: general government's, gross, four quarters' sums.
- [Debt and interest by level](?help=levels): the federal government, or the states and municipalities together, instead of the total. ⚠ The second leaves out what they owe the federal government and pay it.
- [Balance of payments](?help=payments), from 1995: the IMF's, by quarter, not seasonally adjusted, in U.S. dollars, each quarter turned into reais at its average exchange rate: the current account's credits (goods and services, primary and secondary income received) and debits, or exports and imports of goods and services. The four-quarter sums begin at the end of 1995. ⚠ Primary income counts the profits kept in companies from 2010 only.
- [Listed companies' value](?help=listed-companies), from 2000: the World Bank's, by the year: the companies on Brazil's own exchanges, turned into reais at the year's last rate.
- [Bond yields](?help=yields), every business day from 2004-12-31: 1, 2 and 5 years, 10 years from 2007-01-17, and the real yields of 5, 10, 20 and 30. Each is the middle of the two rates, buying and selling, the Treasury sets each morning for the bonds it offers small investors: 13.97% at 10 years on 2026-12-23, 7.37% above inflation. The 10-year's jump from 12.96 to 15.48% on 2026-10-26 was the market's.
- [Yield spreads](?help=spreads): 10y–2y, 5y–2y and 10y–5y.
- [Policy rate](?help=policy-rates), from 1999-03-05: the central bank's target for the Selic rate, 13.75% since 2026-09-17. The Selic itself, the overnight rate, is a box beside it, from 1995-01-02.
- [Mortgage rates](?help=mortgages), from 2011-03: the mean rate of every new home loan, by month: 10.69% in 2026-10. ⚠ Most are lent at regulated rates, so it is below the policy rate while that is high.
- [Inflation](?help=inflation), from 1995-12: the 12-month rise of Brazil's consumer price index, the IPCA, 4.8% in 2026-11; 17.2% in 2003-05, the highest since 2000.
- [Per capita](?help=per-capita): divided by the population the Population box draws.
- [Inflation adjusted](?help=constant-prices): at the consumer prices of one month, by the same index, from 1994-12.
- [Price index (CPI)](?help=price-index): the IPCA, all items, December 1993 = 100, monthly from 1994-12; unadjusted; no seasonally adjusted index is offered.
- [Population](?help=population): the World Bank's midyear estimates on FRED ([POPTOTBRA647NWDB](https://fred.stlouisfed.org/series/POPTOTBRA647NWDB)), yearly from 1960, each year's drawn at its middle: 212.8 million in 2025. Its density is on [the Compare tab](?help=compare).
- [Share prices](?help=share-prices), from 1993-01: the nation's index, by the month, from the OECD.
- [Latest values](?help=latest-values): no quotes during the day for Brazil; its yields end at the last business day the program's daily job has read.

## What this chart leaves out

- **A 3-month yield.** Brazil has no regular bill of 3 months. What FRED and the IMF call its Treasury bill rate is one auction a month, of a bill of 3 months at one time and 21 at another ([Bond yields](?help=yields)). The shortest yield is the 1-year.
- **A 10-year yield before 2007.** The longest bond at a fixed rate had 3 years left at the end of 2004.
- **A yield less the inflation target**: its 5- and 10-year have real yields of the same term. The target, 3% since 2024, is described under [Bond yields](?help=yields).
- **What the states and municipalities owe the federal government**, some R$1 trillion at the end of 2025.

## Its own controls

Under Brazil's chart in the window, and under "Brazil only" on the page, are the controls that set its chart alone: the yields and spreads it draws, the Selic's target or the Selic, the BIS's measure of the debt or the central bank's or both under Aggregate debts, its levels of government, and the [limits of its axes](?help=limits): Min and Max on the left, Top and Bottom on the right, in R$ unless another currency is named by its code (USD3t). On the command line each is written after Brazil's prefix, `--br:` or `--bra:`, as in `--br:max:16`.

⚠ An amount with R$ needs single quotes on a command line, `'--br:top:R$120t'`, or the code in its place, `--br:top:BRL120t`. Without the quotes Bash takes `$1` for a variable and hands the program `R20t`, twenty trillion rand, with no warning; PowerShell hands it `R` alone.

## The other nations

[Canada](?help=canada), [the United States](?help=united-states), [the United Kingdom](?help=united-kingdom), [Germany](?help=germany), [France](?help=france), [Portugal](?help=portugal), [Italy](?help=italy), [Spain](?help=spain), [the Netherlands](?help=netherlands), [Japan](?help=japan), [Australia](?help=australia), [Finland](?help=finland), [Ireland](?help=ireland), [Denmark](?help=denmark), [Norway](?help=norway), [South Korea](?help=south-korea), [India](?help=india), [China](?help=china), [Mexico](?help=mexico), [South Africa](?help=south-africa), [Switzerland](?help=switzerland), [Sweden](?help=sweden), [New Zealand](?help=new-zealand), [Iceland](?help=iceland), [Poland](?help=poland), [Czechia](?help=czechia), [Hungary](?help=hungary), [Romania](?help=romania), [the European Union](?help=european-union).

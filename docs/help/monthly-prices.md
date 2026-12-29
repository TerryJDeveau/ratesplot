# Copper, grains, soybeans, and gas in Europe and Japan

The price of seven commodities more, by the month: copper, wheat, rice, soybeans and maize (corn) by the tonne (1,000 kilograms), and natural gas in Europe and liquefied natural gas (LNG) in Japan by the million British thermal units (MMBtu). Their boxes are in the block Commodities, copper after the [four metals](?help=gold-and-silver), the two gases after the [energy prices](?help=energy-prices), the rest last, and work as theirs do: each ticked gives a tab and a chart of its own, with or without a nation ticked, whether or not [Exchange rates](?help=exchange-rates) is ticked under Curve selection.

## The chart

One line for each currency of the nations ticked, "CAD per tonne Copper"; with none, the price in U.S. dollars. With Also treat as currency ticked (it is unticked at first), one line more for each other commodity ticked, "bbl Brent per tonne Copper": how many barrels of oil a tonne of copper buys. The master currency, the axis limits, the Compare tab and Inflation adjusted act on these charts as on gold's and silver's: [Gold and silver](?help=gold-and-silver).

Each price is the average of a month, dated by the month's first day and drawn as a step to the next. In another currency, or in another commodity, it is set against the average of that one over the same month: 5,058 dollars a tonne of copper in 2020-04, at that month's average of 1.4048 Canadian dollars to the U.S. dollar, is 7,105 Canadian dollars. A line ends at the last month published, which comes out early in the month after it.

## Where the prices come from

The [World Bank's commodity prices](https://www.worldbank.org/en/research/commodity-markets) (the Pink Sheet, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)), in U.S. dollars, each from 1960 but Japan's LNG, from 1977:

- **Copper:** grade A, the settlement price of the London Metal Exchange.
- **Wheat:** U.S. hard red winter wheat, the price for export at the Gulf of Mexico: No. 1 to 2020-06, No. 2 since.
- **Rice:** Thai white rice, 5 % broken, for export at Bangkok.
- **Soybeans:** U.S. soybeans, as delivered at Rotterdam to 2024, and for export at the Gulf from 2025-01.
- **Maize:** U.S. No. 2 yellow, for export at the Gulf.
- **Europe NG:** from 2015-04 the price at the Dutch hub TTF; before that the average price at Europe's borders, partly spot prices from 2010-04.
- **Japan LNG:** the average price of what Japan imports, as landed. The last two months are the World Bank's estimates.

⚠ **Prices that hardly move.** For some years in the 1960s and early 1970s several of these stand still for months on end: posted, contract or supported prices, not those of an open market.

The program keeps a copy of each series, renewed by a daily job, and reads that copy alone.

## On the command line

`--nations:ca,us --commodities:copper,wheat,rice,soybeans,maize,europegas,japanlng` (at least `--comm`), or by their codes, `cpr`, `wht`, `ric`, `soy`, `maz` (or `corn`), `eug` and `lng`; `--commodities:wheat` alone draws wheat's chart alone. `--wht:top:500` and `--wht:bottom:100` set its price axis. `--master:WHT` draws every amount in tonnes of wheat while wheat is among the commodities named, and `--compare:fx --base:copper` compares the currencies against a tonne of copper.

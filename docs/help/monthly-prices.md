# Commodities by the month: metals, iron ore, coal, gas and food

The price of nineteen commodities more, by the month: copper, aluminium, nickel, zinc, lead, tin, iron ore, coal, wheat, rice, soybeans and maize (corn) by the tonne (1,000 kilograms); coffee, cocoa, sugar, cotton and beef by the kilogram (kg); and natural gas in Europe and liquefied natural gas (LNG) in Japan by the million British thermal units (MMBtu). Their boxes are in the block Commodities, copper and the other metals after the [four priced by the ounce](?help=gold-and-silver), the two gases and coal after the [energy prices](?help=energy-prices), the rest last, and work as theirs do: each ticked gives a tab and a chart of its own, with or without a nation ticked, whether or not [Exchange rates](?help=exchange-rates) is ticked under Curve selection.

## The chart

One line for each currency of the nations ticked, "CAD per tonne Copper"; with none, the price in U.S. dollars. With Also treat as currency ticked (it is unticked at first), one line more for each other commodity ticked, "bbl Brent per tonne Copper": how many barrels of oil a tonne of copper buys. The master currency, the axis limits, the Compare tab and Inflation adjusted act on these charts as on gold's and silver's: [Gold and silver](?help=gold-and-silver).

Each price is the average of a month, dated by the month's first day and drawn as a step to the next. In another currency, or in another commodity, it is set against the average of that one over the same month: 5,058 dollars a tonne of copper in 2020-04, at that month's average of 1.4048 Canadian dollars to the U.S. dollar, is 7,105 Canadian dollars. Where the End date falls within a month, that month's average is still the whole month's. A line ends at the last month published, which comes out early in the month after it.

## Where the prices come from

The [World Bank's commodity prices](https://www.worldbank.org/en/research/commodity-markets) (the Pink Sheet, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)), in U.S. dollars, each from 1960 but coal, from 1970, and Japan's LNG, from 1977:

- **Copper:** grade A, the settlement price of the London Metal Exchange.
- **Aluminium, nickel, zinc, lead and tin:** the settlement prices of the London Metal Exchange, before 2005 its cash prices for aluminium and nickel, and before 1990-04 for zinc. Aluminium's stands still for up to 42 months in the 1960s, when its producers set it.
- **Iron ore:** from 2006 the spot price, by the month, landed in China, for a dry tonne of ore (63.5 % iron to 2008-11, 62 % since). Before 2006 it is another price, and the chart says so, "Brazilian Contract Price before 2006": what was agreed for each year for Brazilian ore sold to Europe, as shipped from Brazil. The source gives that one in U.S. cents for each 1 % of iron in a tonne; the program draws it for a tonne of ore with 63.5 % iron, as the spot price after it is, so 65 cents in 2005 are 41.28 dollars. Part of the step into 2006 is the freight to China and the change from a contract to a market. ⚠ A misprint left out: for 1965-05 the source gives 15.3 cents, between months of 10.2 in a year of one price. The month before holds across it, and a chart whose dates reach it says so in the message log.
- **Wheat:** U.S. hard red winter wheat, the price for export at the Gulf of Mexico: No. 1 to 2020-06, No. 2 since.
- **Rice:** Thai white rice, 5 % broken, for export at Bangkok.
- **Soybeans:** U.S. soybeans, as delivered at Rotterdam to 2024, and for export at the Gulf from 2025-01.
- **Maize:** U.S. No. 2 yellow, for export at the Gulf.
- **Europe NG:** from 2015-04 the price at the Dutch hub TTF; before that the average price at Europe's borders, partly spot prices from 2010-04.
- **Japan LNG:** the average price of what Japan imports, as landed. The last two months are the World Bank's estimates.
- **Coal:** Australian, for power stations, for export at Newcastle. Its grade changed in 2002 and 2015, and from 2022-02 it is the price of a future; no step shows at any of them.
- **Coffee:** arabica. **Cocoa:** the bean. **Sugar:** raw, the world price, which is not the price inside the United States or the European Union. **Cotton:** the A index, of the kinds most traded.
- **Beef:** as the United States imports it. The cut priced changed in 1995, 2021-09 and 2024-01, by -4, +3 and +4 %.

⚠ **Prices given to the cent.** The five by the kilogram are given to a cent: sugar at 3 to 8 cents from 1965 to 1969 moves by an eighth to a third at each cent, and a comparison that begins at 3 cents can stand a sixth too high or too low throughout.

⚠ **Prices that hardly move.** For some years in the 1960s and early 1970s several of these stand still for months on end: posted, contract or supported prices, not those of an open market.

The program keeps a copy of each series, renewed by a daily job, and reads that copy alone.

## On the command line

`--nations:ca,us --commodities:copper,aluminium,nickel,zinc,lead,tin,ironore,europegas,japanlng,coal,wheat,rice,soybeans,maize,coffee,cocoa,sugar,cotton,beef` (at least `--comm`), or by their codes, `cpr`, `alu`, `nkl`, `znc`, `led`, `tin`, `iro`, `eug`, `lng`, `coa`, `wht`, `ric`, `soy`, `maz` (or `corn`), `cof`, `coc`, `sug`, `ctn` and `bee`; `--commodities:wheat` alone draws wheat's chart alone. `--wht:top:500` and `--wht:bottom:100` set its price axis. `--master:WHT` draws every amount in tonnes of wheat while wheat is among the commodities named, `--compare:fx --base:copper` compares the currencies against a tonne of copper, and `--compare:commodities` the prices of the commodities named, each at 100 on the first date they all have.

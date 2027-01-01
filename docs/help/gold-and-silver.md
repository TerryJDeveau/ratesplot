# Gold, silver, platinum and palladium

The price of a troy ounce of gold, silver, platinum or palladium in each currency of the nations ticked. Their four boxes are in a block of their own, Commodities, after the nations', shown once its Select button is pressed, and work as a nation's does: each ticked gives the metal a tab and a chart of its own, with or without a nation ticked. A metal has no yields, no debt and no prices of its own, so its chart holds its price alone, whatever the others draw and whether or not [Exchange rates](?help=exchange-rates) is ticked under Curve selection.

## Also treat as currency

The last box of the block, unticked at first (ticked in versions 11.0 to 11.2). Ticked, a commodity ticked, one of the four metals, of the [energy prices](?help=energy-prices) or of the [monthly prices](?help=monthly-prices), also counts among the currencies ticked, which is seen in four places: on each other commodity's chart, as a line "oz Silver per oz Gold", on a [share-price index's](?help=share-prices) chart, as a line "Canadian shares in oz Gold", on a [company's](?help=companies), as a line "Nvidia market value in oz Gold", and among the exchange rates of the [Compare tab](?help=compare), as a line "oz Gold per USD". Unticked, none of these is drawn. Nothing else hangs on it: a metal's own chart, a metal as the base of the Compare tab's exchange rates and a metal as the [master currency](?help=master-currency) are the same either way. It is greyed while no such line could be drawn.

## The chart

One line for each currency of the nations ticked (the euro once), "CAD per oz Gold", and one for each other commodity ticked too (while Also treat as currency is), "oz Silver per oz Gold": how many ounces of silver an ounce of gold buys. With neither, the price is in U.S. dollars. With another nation's [master currency](?help=master-currency) in effect it is in that currency alone. A chart with one line draws it in the metal's own colour, gold, silver, a steel blue for platinum or a dark grey for palladium; with several, each line keeps its currency's colour, as on every other chart. The axis is a log one: a rise of 10 % has the same height at $35 as at $3,500. [TTM % change](?help=general-options), the [regression segments](?help=regression) and the [line labels](?help=end-labels) act on it as on any exchange rate.

With Exchange rates and Inflation adjusted under it both ticked, each price is adjusted for the consumer prices of the currency it is in, "CAD per oz Gold at 2026-11 prices", so the chart shows what an ounce would have cost in today's money: the $35 an ounce of 1950 was about $500 at the prices of September 2026. A metal has no consumer prices of its own, so silver per ounce of gold stays as quoted, and its name in the legend says no month. [Exchange rates](?help=exchange-rates) gives the working.

A nation's own chart leaves the metals out of its exchange rates: an ounce a dollar buys is a very small number (about 0.0003), which would flatten every other rate on its axis.

Under its tab are "Use Gold as the master currency" and the [axis limits](?help=limits). Top and Bottom are the price axis's own numbers, `5000` or `5k`, in no one currency, since the chart holds several; Max and Min are greyed, there being no yield axis. A box dragged on the chart moves its dates alone.

## As the master currency

With one of the metals as the master, every nation's debt, GDP, interest and balance of payments is drawn in troy ounces of it, "10.7B oz", at the metal's price on the End date, or at each date's with [Use End date exchange rates](?help=general-options) unticked. It stays the master while its box is ticked, whether or not the exchange rates are drawn, until another master is chosen or Reset is pressed.

## On the Compare tab

After the Base nation block, a second Commodities block, with a Select button of its own, holds "Gold (troy oz)", "Silver (troy oz)", "Platinum (troy oz)", "Palladium (troy oz)", "Copper (tonne)" and the other metals, the energy prices, "WTI crude oil (barrel)" and the others, and the grains and the rest of the food. The two blocks are one choice: a tick in one takes the tick off in the other, and both wait on the Base nation box. The metals are bases of the Exchange rates measure alone, and greyed for any other: each currency's price of an ounce, set to 100 on its first date in the chart, so the chart shows which currencies have lost most against the metal.

A metal ticked in the block after Country selection is compared as a currency is, while Also treat as currency is ticked, whether or not Exchange rates is ticked under Curve selection: "oz Gold per USD", the ounces a dollar buys, set to 100 on its first date in the chart. It reads as every other line there does: a falling line is gold gaining value against the dollar, as a falling "CAD per USD" is the Canadian dollar gaining. For the metal's price itself, rising as gold gains, make it the base, or open its own tab. Under Exchange rates, Inflation adjusted compares the same rates adjusted for the currencies' consumer prices.

## Where the prices come from

In U.S. dollars per troy ounce, and into other currencies at the [exchange rates](?help=exchange-rates) of the same day.

- **Now:** the price of the moment from CNBC, a few minutes old, on a chart that ends today with [Intraday quotes](?help=latest-values) on; if CNBC does not answer, [gold-api.com](https://gold-api.com)'s.
- **Each day:** [Frankfurter](https://frankfurter.dev), which blends the prices central banks publish, gold from 2017-05-29, silver from 2005, and platinum and palladium from 2008-07-01. The banks publish a day late, so each price is moved to the business day before; its monthly averages are then within 0.05 % (gold), 0.2 % (silver) and 0.15 % (platinum) of the World Bank's, and 0.16 % (palladium) of the IMF's, on a typical month. If it does not answer, gold's last weeks come from [Poland's central bank](https://api.nbp.pl/en.html) and the other three's from [Russia's](https://www.cbr.ru/eng/hd_base/metall/metall_base_new/), each at the bank's own dollar rate; if that doesn't answer either, the line ends at the program's own copy, a few days old, with the price of the moment after it.
- **Gold from 1979 to 2017-05-26:** the London afternoon price, from the [Bank of England's database](https://www.bankofengland.co.uk/boeapps/database/).
- **Each month's average:** the [World Bank's commodity prices](https://www.worldbank.org/en/research/commodity-markets) (the Pink Sheet), gold from 1960 to 1978, silver from 1960 to 2004 and platinum from 1960 to 2008-06. The World Bank gives no price of palladium: its months, from 1992 to 2008-06, are the [International Monetary Fund's](https://data.imf.org/en/datasets/IMF.RES:PCPS), whose platinum is the World Bank's to 0.03 %. A data file or a saved picture that holds these months names the one or the other, as they ask. In another currency than the U.S. dollar each of these months is one point, its average price at that month's average exchange rate (to version 14.11, at each day's rate).
- **Gold before 1960:** its legal price in the United States: $19.39 from 1792, $20.69 from 1834-07-31, $20.67 from 1837-01-18 and $35 from 1934-01-31. In 1933 the market's price rose above the legal one before the law did. From 1862 to 1878, when paper dollars were not exchanged for gold, the price is the pound's fixed gold price at the dollars a pound cost (the Bank of England's monthly rate): $51.85 in July 1864.
- **Silver before 1960:** each year's average from the [U.S. Geological Survey](https://www.usgs.gov/centers/national-minerals-information-center/historical-statistics-mineral-and-material-commodities), 1900 to 1959, and from the [National Bureau of Economic Research](https://fred.stlouisfed.org/series/A04018GB00LONA286NNBR), 1833 to 1899, the London price; before 1833 the legal $1.2929.

⚠ **Platinum and palladium before July 2008.** Daily prices exist, but those from 1999 to June 2008 are 2 to 10 % low (one of the three central banks behind them quoted a price at which it would buy, well under the market's), so the months' averages are drawn, and the line steps from month to month until then.

⚠ **A misprint left out.** For 2009-04-09 the source gives platinum at 36.16 dollars, between 1,153 and 1,202, and palladium at 318.45, between 225 and 234. A day more than a quarter above, or below, both the day before and the day after is left out of the line, and the message log says so. No price of gold or silver is.

The program keeps a copy of every one of these, renewed each day, so a source that is down costs a chart its last few days at most.

## On the command line

`--nations:ca,us --commodities:gold,silver,platinum,palladium` (at least `--comm`); `--commodities:gold` alone draws gold's chart alone. `--nations:ca,us,xau,xag`, by the metals' codes (platinum's `xpt`, palladium's `xpd`) or names, names them as well, as before 11.0. Neither needs `--fx`; `--fx:real` draws their prices adjusted for inflation. `--treat-as-currency` (at least `--tre`) ticks Also treat as currency: each is then a line on the other's chart and, with `--compare:fx` or `--compare:rfx`, on the comparison chart, `--fx` or not. `--xau:top:5000` and `--xau:bottom:500` set gold's price axis. `--master:XAU` (or `gold`) draws the amounts in ounces while gold is among the nations named, and `--compare:fx --base:gold` compares the currencies against it.

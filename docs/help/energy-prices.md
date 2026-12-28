# Oil, gasoline, diesel and natural gas

The daily price of five sources of energy, each in the unit it is quoted in: WTI and Brent crude oil by the barrel (bbl, 42 U.S. gallons), gasoline and diesel at New York Harbor by the U.S. gallon (gal, 3.785 litres), and natural gas at the Henry Hub by the million British thermal units (MMBtu). Their boxes are in the block Commodities, after the [four metals'](?help=gold-and-silver), and work as theirs do: each ticked gives a tab and a chart of its own, with or without a nation ticked, whether or not [Exchange rates](?help=exchange-rates) is ticked under Curve selection. Seven more, by the month alone, natural gas in Europe and Japan among them: [Copper, grains, soybeans, and gas in Europe and Japan](?help=monthly-prices).

## The chart

One line for each currency of the nations ticked, "CAD per bbl WTI"; with none, the price in U.S. dollars. With Also treat as currency ticked (it is unticked at first), one line more for each other commodity ticked, "gal NYH Gasoline per bbl WTI": how many gallons of gasoline a barrel of oil buys. The master currency, the axis limits, the Compare tab and Inflation adjusted act on these charts as on gold's and silver's: [Gold and silver](?help=gold-and-silver).

A line ends at the last day published, a few days before today. No price of the moment is added, unlike the metals': the quotes to be had are of futures, contracts to deliver next month, which on 2026-12-24 stood from 7 % under to 27 % over the last spot price.

## Where the prices come from

The spot prices of the [U.S. Energy Information Administration](https://www.eia.gov/dnav/pet/pet_pri_spt_s1_d.htm) (EIA), as FRED carries them, in U.S. dollars, and into other currencies at the [exchange rates](?help=exchange-rates) of the same day.

- **WTI:** West Texas Intermediate crude oil at Cushing, Oklahoma, from 1986-01-02 ([DCOILWTICO](https://fred.stlouisfed.org/series/DCOILWTICO)).
- **Brent:** the North Sea's crude oil, from 1987-05-20 ([DCOILBRENTEU](https://fred.stlouisfed.org/series/DCOILBRENTEU)).
- **NYH Gasoline:** conventional regular gasoline at New York Harbor, wholesale and before taxes, from 1986-06-02 ([DGASNYH](https://fred.stlouisfed.org/series/DGASNYH)).
- **NYH Diesel:** ultra-low-sulphur No. 2 diesel at New York Harbor, the same way, from 2006-06-14 ([DDFUELNYH](https://fred.stlouisfed.org/series/DDFUELNYH)).
- **Henry Hub Gas:** natural gas at the Henry Hub in Louisiana, from 1997-01-07 ([DHHNGSP](https://fred.stlouisfed.org/series/DHHNGSP)).

⚠ **WTI below zero.** On 2020-04-20 WTI's price was -36.98 dollars: with storage full, holders of oil due the next day paid to be rid of it. A log axis shows nothing at or below zero, so that day is left out of the line, and the message log says so.

⚠ **Days without a price.** The EIA's early years have gaps. The Henry Hub has 58 to 99 prices a year from 1998 to 2006, and once none for 41 days (to 2004-04-06); the oils and gasoline have some weeks without one up to 2006. A line stays at the last price until the next.

The program keeps a copy of each series, renewed each day, so a source that is down costs a chart its last few days at most.

## On the command line

`--nations:ca,us --commodities:wti,brent,gasoline,diesel,henryhub` (at least `--comm`), or by their codes, `wti`, `brt`, `gsl`, `dsl` and `hhg`; `--commodities:wti` alone draws WTI's chart alone. `--wti:top:150` and `--wti:bottom:20` set its price axis. `--master:WTI` draws every amount in barrels while WTI is among the commodities named, and `--compare:fx --base:brent` compares the currencies against a barrel of Brent.

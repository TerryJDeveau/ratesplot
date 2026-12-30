# Share prices of the nations

An index of the prices of the shares traded in each nation, by the month: the Organisation for Economic Co-operation and Development's (OECD), for each of the thirty nations here, the euro area's in the European Union's place. Their boxes are in a block of their own, Equities, after the Commodities, shown once its Select button is pressed, and work as a commodity's do: each ticked gives the index a tab and a chart of its own, "Canadian shares", with or without a nation ticked. The chart holds the index alone, whatever the nations' charts draw.

## The chart

An index has no unit, and its own base (2015 = 100) is only a convention. So each line is set to 100 on its first month in the window, and shows how the price of the shares has changed since. A line at 250 stands at two and a half times that month's price. Where the lines of a chart begin in different months, all are at 100 on the first month every one of them has, which the axis's label gives. The axis is a log one: a rise of 10 % has the same height wherever it is.

The first line is the index in its own currency, "Canadian shares in CAD". Each other currency of the nations ticked adds a line, "Canadian shares in USD": the same shares for someone who counts in U.S. dollars, whose gain or loss takes in the exchange rate's. With a commodity ticked and Also treat as currency ticked with it, there is a line in that too, "Canadian shares in oz Gold"; so there is in a [company](?help=companies) with its block's box. With a [master currency](?help=master-currency) in effect the index is drawn in that currency alone. A chart with one line draws it in its nation's colour; with several, each line has its currency's colour, as on the [exchange rates](?help=exchange-rates)' charts.

With Exchange rates and Inflation adjusted under it both ticked, each line is divided by consumer prices, "U.S. shares in USD, inf. adj.", and begins where those prices do: an index in its own currency by its own nation's, so that Italy's before 1999, quoted in lire, goes by Italy's prices; converted to another currency, by that currency's. Each month's index goes by the same month's prices. A line in a commodity stays as it is, since a commodity has no consumer prices.

[TTM % change](?help=general-options), the [regression segments](?help=regression) and the [line labels](?help=end-labels) act on it as on any exchange rate. Under its tab Top and Bottom are the axis's own numbers, `500` for five times the first month's price; Max and Min are greyed, there being no yield axis. The box for the master currency there names the currency the index is quoted in.

A single company is drawn by what the whole of it is worth, not by the price of a share: [The largest companies](?help=companies).

The best-known U.S. indexes, the S&P 500, the Dow and the Nasdaq's, may not be published, so they are not among these; the window has them as [Private data](?help=private-data).

An index itself is no currency: it is never the master, never a base on the Compare tab, and never among the exchange rates.

## What it does and doesn't say

- **Each month's figure is the average of its days**, dated by the month's first day, so a fall and a recovery within one month hardly show: in October 1987 the U.S. line falls by 12 %, where U.S. shares fell by about 20 % on the 19th alone.
- **Dividends are left out.** What an investor earned, dividends reinvested, was more, over decades much more.
- **What is in the index differs between nations**, and has changed over the years. It is the index each nation reports to the OECD.
- A line ends at the last month published, about the middle of the month after. No price of the moment is added.

## On the Compare tab

Under the heading Share prices, one measure at a time: **As published** and **Inflation adjusted**. Each draws the index of every nation ticked, and of every one ticked in the block Equities, all at 100 on the first month they all have, each in its nation's colour. With the European Union ticked, the euro area's index stands for it.

Each is in its own currency. With a [base nation](?help=compare) or a master currency they are all converted to that one's, which the title says ("in USD"), so they can be compared as one investor would have seen them: all in EUR, the euro nations' own indexes too are converted before 1999, from the franc, the lira and the others to the German mark, which stands for the euro then, and the euro area's begins in 1999; no line is taken as 0, as it is for the other measures. The base nation's own index is drawn if the nation or its index is ticked.

## Where the figures come from

[OECD Data Explorer](https://data-explorer.oecd.org/), the data set "Financial market", the measure "Share prices", monthly, not seasonally adjusted. The program reads them once a day, on GitHub's machine, and keeps a copy; drawing a chart asks the OECD nothing.

The first month of each: Sweden 1950-01; France, Ireland and Switzerland 1955-01; Canada 1956-01; the United States, Italy, the Netherlands and Finland 1957-01; the United Kingdom 1957-12; Australia 1958-01; Japan 1959-01; Germany and South Africa 1960-01; New Zealand 1967-01; Mexico 1970-01; India 1973-04; South Korea 1981-01; Denmark 1983-01; Spain 1985-01; Norway 1986-01; the euro area 1986-12; Portugal 1988-01; Hungary 1991-01; Poland 1991-05; Brazil and Iceland 1993-01; Czechia 1994-01; Romania 1997-09; China 1999-01.

⚠ **Left out, with a note in the message log.** Three of the OECD's indexes hold months that can't be right:

- **Brazil's before 1993-01:** the index rises 65 times over in that one month, where another index of the same exchange, the International Monetary Fund's, rises by half.
- **India's before 1973-04:** it halves in that month, between months that move by 3 or 4 %, which looks like a change of base that was never joined.
- **South Africa's of 1965-09:** a fifth lower than the months on either side.

## In another currency

The index is a month's average, so it is multiplied by the average of that month's [exchange rates](?help=exchange-rates). It is drawn from the first month both are known.

A euro nation's shares were quoted in its own currency before 1999. So France's before then is converted at the franc's rate, Italy's at the lira's, and likewise the Netherlands', Spain's, Portugal's, Finland's and Ireland's, each at the fixed rate at which that currency became the euro: the Federal Reserve Board's monthly averages, on FRED ([the franc's](https://fred.stlouisfed.org/series/EXFRUS), for one), from 1971 (Spain's and Portugal's from 1973). Germany's goes by the mark, as everywhere in the program. The euro area's index in another currency begins in 1999.

## On the command line

`--equities:LIST`, at least `--eq`, names nations by their codes, as `--nations` does, and `ea` for the euro area: `--equities:ca,us,ea`. `--nations:ca,us --equities:ca` draws Canada's and the United States' charts and the Canadian index in both currencies; `--equities:ca` alone, the index alone. `--eqca:top:500` and `--eqca:bottom:50` set the Canadian index's axis, `--eqgb:` the United Kingdom's, and so on. `--fx:real` adjusts for inflation, `--master:USD` draws them in U.S. dollars. `--compare:shares` compares the indexes, `--compare:rshares` the same adjusted for inflation.

# Listed companies' value

What all of a nation's listed companies are worth on the stock market: every share at its price, added up at the end of each quarter or year. It is an amount in the nation's currency, a sky-blue line on the right axis, so it stands beside debt and [GDP](?help=gdp). [As % of GDP](?help=percent-of-gdp) divides it by the GDP of the twelve months to each date, which is how it is usually quoted (the U.S.' was 243 % in September 2026, Germany's 55 % in June); [Per capita](?help=per-capita), [Inflation adjusted](?help=constant-prices) and a [master currency](?help=master-currency) act on it as on the other amounts. It is no government's, so [As % of own revenue](?help=own-revenue) leaves it out. On the [Compare tab](?help=compare) it is a measure of its own.

## Whose companies

- **By residence**, for most nations: the companies whose legal home is the nation, wherever their shares are listed, as its national accounts count them. Canada, the U.S., the UK, Japan, Mexico, the euro nations, Denmark, Norway, Sweden, Poland, Czechia, Hungary and Romania, by the quarter; the European Union's 27 members together, by the year.
- **By place of listing**, for eight whose accounts don't give it: the domestic companies on the nation's own exchanges, by the year. Australia, South Korea, India, China, South Africa, Brazil, Switzerland and New Zealand. The legend says "(by place of listing)".
- **Iceland** has none: no source that a program may read publishes it.

The two ways agree within 5 % for ten of the sixteen nations that have both; Canada's is 8 % smaller by residence, Spain's a fifth, Mexico's two fifths larger. For Ireland they are far apart: 167 % of GDP by residence in 2018, 28 % by listing, since multinationals have their legal seat there and their shares in New York. Its legend says "(with multinationals seated there)".

The nation's [share-price index](?help=share-prices) goes by the rules of its exchange instead: its topic says, nation by nation, which foreign companies are in it.

## What it doesn't say

- **A company's value is that of its whole business**, wherever the business is. About a quarter of American corporations' profits came from abroad in 2026. Switzerland's and South Africa's companies are worth two to three times their nation's GDP, partly because so much of what they do is elsewhere.
- **The other way round**, a foreign company's plants in a nation, and every company not listed, are in no nation's figure here. No source splits the value by place, and nothing here corrects for it.

## Between the figures, and after the last

With [Daily values](?help=daily) the line runs straight from one figure to the next; without, each is held to the next, as debt is, but not across a year that has none (India's 2018, New Zealand's 2010 and 2011). Where nothing carries it on (an End before today, or [Projections](?help=projections) unticked) it ends at its last figure: a market value isn't held past it, as debt is.

On a chart that reaches today the line is carried on after its last figure to today by the nation's own [share-price index](?help=share-prices): the last figure times how far the index has moved since, to the index's last month, then level (the European Union's by the euro area's index). On the Compare tab, against a base nation or as shares of a total, every line is faint from the date the base's figure, or the earliest of those summed, is worked out. No source publishes it, so it is worked out by RatesPlot, and drawn faint, "≈" before its value, as every [projection](?help=projections) is. Tested at each figure since 2000, it met the next quarter's published figure within 3 to 6 % for eighteen of the twenty nations with quarters (root mean square; Ireland 8 %, Romania 10 %), where the last figure held level missed by 7 to 13 %. For the nations by the year, a year ahead, within 5 to 12 %, but China's 15 %: it comes out too low there by 9 % on average, since the index knows nothing of new listings.

## Sources, and what is left out

- **Eighteen nations**: the OECD's financial balance sheets, listed shares issued by all resident sectors, not consolidated: by the quarter, and before the quarters by the year. Ireland's quarters to 2012 are estimates that its own yearly figures don't bear out, so to then it is by the year. Romania's before 2007 and Poland's before 1998 are broken and are left out, and so is Czechia's first quarter, a copy of the figure before it.
- **The U.S.**: the Federal Reserve's publicly traded equity less the shares of exchange-traded and closed-end funds, which its total counts though they hold the same companies: 16.4 of 94.7 trillion dollars in September 2026. The subtraction is RatesPlot's. By the year from 1945, by the quarter from 1952.
- **Japan**: the Bank of Japan's flow of funds, each March from 1980, by the quarter from the end of 1997.
- **The European Union**: Eurostat, by the year from 2001.
- **The eight by place of listing**: the World Bank, from the World Federation of Exchanges, in U.S. dollars, turned back into the nation's currency by RatesPlot at the last rate of each year. India's 2018 and 2025 count companies on both its exchanges twice and are left out, so its last figure is 2024's. New Zealand's has no 2010 and 2011. Australia's before 1989 and South Africa's before 1981 jump as no share price does, and are left out.
- **Mexico's** national accounts give 1.3 to 1.45 times the value of the companies on its exchange, in every year since 2009. Part of the difference is listed trusts and holding companies; the rest is not explained. The line's moves are sound; its level is high.

## Command line

`--listed` draws it (at least `--lis`), `--no-listed` doesn't; `--listed -r` as % of GDP; `--compare:listed` compares it.

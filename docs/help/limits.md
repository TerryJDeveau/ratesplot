# Axis limits: Min, Max, Top and Bottom

Each chart has two vertical axes: on the left the yields, spreads and rates, in percent; on the right GDP, debt and interest, on a log scale. Min and Max set the bottom and top of the left axis, Bottom and Top those of the right. Left blank, each axis fits the curves drawn on it, and may go further out where the [legend](?help=layout) has no other place that covers no line; a blank box's grey value is the limit drawn.

## Min and Max: the left axis

In percent, as plain numbers: `--max:8`, `--min:-0.5`. A negative Min is allowed, since spreads go below zero when the yield curve inverts and some yields have. With one of the two set, the other end still fits the curves. The axis leaves a small margin beyond each end (1.5 % of its height below and 4 % above, at least 0.02 and 0.08 points), so a line at a limit isn't hidden by the frame. Both boxes are greyed while nothing is drawn on the left axis.

## Top and Bottom: the right axis

- **An amount** in the chart's own currency (C$ for Canada, $ for the U.S., £ for the UK, € for the euro nations and the European Union, ¥ for Japan, A$ for Australia, DKr for Denmark, NKr for Norway, ₩ for South Korea, ₹ for India, CN¥ for China, MX$ for Mexico, R for South Africa, R$ for Brazil, CHF for Switzerland, SKr for Sweden, NZ$ for New Zealand, IKr for Iceland, zł for Poland, Kč for Czechia, Ft for Hungary, lei for Romania), with k, m, b or t for thousands, millions, billions or trillions; a number alone is billions: `--top:20t`, `--bottom:500` (500 billion). Under [Per capita](?help=per-capita) the amounts are per person (`--top:100k`).
- **A percentage** under [As % of GDP](?help=percent-of-gdp) or [As % of own revenue](?help=own-revenue): `--top:150%`. An amount is refused there, a percentage elsewhere, and the boxes are cleared when the measure changes. The unit beside each box shows the currency, and is blank under % of GDP and % of own revenue.

With one of the two set, the other end is not fitted to the curves but set at a fixed default, so that this axis never mixes a limit chosen with one taken from the data: 10 billion or 100 trillion, 0.1 % or 1,000 % under % of GDP, 0.1 % or 10,000 % under % of own revenue, 1 or 1 million per person (in yen and won a hundred times these, in rupees, yuan and forints ten times). For a close view, set both. Both boxes are greyed while no curve is drawn on the right axis.

Under [TTM % change](?help=general-options) all four limits are greyed, their values kept: each axis fits the changes drawn on it.

On [a metal's](?help=gold-and-silver) chart Top and Bottom are the price axis's own numbers, `5000` or `5k`: a number alone is itself, not billions, and takes no currency. Max and Min are greyed there, and "All" passes the metals by. So it is on a [share-price index's](?help=share-prices) chart, whose axis begins at 100: `500` is five times the first month's price; and on a [company's](?help=companies), whose axis is in dollars: `5T` is five trillion of them, `5` is five.

## A limit in another currency

Top and Bottom can be given in another nation's currency by its code first: `USD20t`, `CAD5t`, `GBP2t`, `EUR3t`, `JPY400t`, `AUD3t`, `DKK3t`, `NOK3t`, `KRW3000t`, `INR400t`, `CNY150t`, `MXN50t`, `ZAR10t`, `BRL20t`, `CHF1t`, `SEK8t`, `NZD500b`, `ISK6t`, `PLN5t`, `CZK10t`, `HUF100t`, `RON3t`; `US$`, `C$`, `£`, `€`, `¥`, `A$`, `DKr`, `NKr`, `₩`, `₹`, `CN¥`, `MX$`, `R`, `R$`, `SKr`, `NZ$`, `IKr`, `zł`, `Kč`, `Ft` and `lei` are accepted too, and written back as the code (`¥` alone is yen, `R` alone rand). A `$` alone is refused, since it doesn't say whose dollars (and on a command line `$20t` is read as a variable; so is what follows the `$` of a mark that has one, unless the option stands in single quotes: `'--top:C$20t'`). The chart converts the amount at the exchange rate of its End date, the latest on or before it, and the log gives the rate: a chart with a fixed End draws the same each time, one ending today follows the rate. So it is too where the amounts are each converted at their own date's rate ([Use End date exchange rates](?help=general-options) unticked), a limit being one number.

Every rate goes through the U.S. dollar; [Exchange rates](?help=exchange-rates) draws them:

- **From 1971:** the Federal Reserve Board's daily rates (H.10), on FRED: [Canadian dollars](https://fred.stlouisfed.org/series/DEXCAUS) and [pounds](https://fred.stlouisfed.org/series/DEXUSUK) from 1971-01-04, [euros](https://fred.stlouisfed.org/series/DEXUSEU) from 1999-01-04, [yen](https://fred.stlouisfed.org/series/DEXJPUS) and [Australian dollars](https://fred.stlouisfed.org/series/DEXUSAL), [Danish kroner](https://fred.stlouisfed.org/series/DEXDNUS) and [Norwegian kroner](https://fred.stlouisfed.org/series/DEXNOUS) from 1971-01-04, [won](https://fred.stlouisfed.org/series/DEXKOUS) from 1981-04-13, [rupees](https://fred.stlouisfed.org/series/DEXINUS) from 1973-01-02, [yuan](https://fred.stlouisfed.org/series/DEXCHUS) from 1981-01-02, [pesos](https://fred.stlouisfed.org/series/DEXMXUS) from 1993-11-08, [rand](https://fred.stlouisfed.org/series/DEXSFUS) from 1980-01-02, [reais](https://fred.stlouisfed.org/series/DEXBZUS) from 1995-01-02, [Swiss francs](https://fred.stlouisfed.org/series/DEXSZUS), [Swedish kronor](https://fred.stlouisfed.org/series/DEXSDUS) and [New Zealand dollars](https://fred.stlouisfed.org/series/DEXUSNZ) from 1971-01-04; before the euro, the [Deutsche mark](https://fred.stlouisfed.org/series/EXGEUS) (monthly averages) at its fixed 1.95583 marks to the euro. Icelandic krónur are the OECD's [monthly averages](https://fred.stlouisfed.org/series/CCUSMA02ISM618N) from 1957-01, the last holding until the next is out. FRED adds the H.10 rates once a week, a week or two behind.
- **After FRED's last day:** the Bank of Canada's [daily exchange rates](https://www.bankofcanada.ca/rates/exchange/daily-exchange-rates/), through the Canadian dollar, published each business day about 16:30 ET, so a chart ending today is converted at the last business day's rate; the log names the source of each rate it gives. The Bank has no rate of the krone: those days are the euro's, at the krone's last price in euros ([Exchange rates](?help=exchange-rates)).
- **The pound before 1971:** U.S. dollars per pound, monthly from 1791, from the Bank of England's dataset "A millennium of macroeconomic data" ([research datasets](https://www.bankofengland.co.uk/statistics/research-datasets)).
- **The Canadian dollar before 1971:** from 1858 at the gold par of $4.86⅔ to the pound; 1913 to 1962 each year's average from Historical Statistics of Canada (table J562); 1963 to 1970 the millennium dataset's monthly rate against the pound.
- **The euro before 1971:** the mark's official parities with the U.S. dollar from 1948-06-21 (3⅓ marks to the dollar, then 4.20 from 1949-09-19 and 4.00 from 1961-03-06), and 1963 to 1970 the millennium dataset's rate against the pound, each at 1.95583 marks to the euro.
- **A euro nation's own amounts before 1999:** the rate of the currency it had then, at the units of it a euro was fixed at, not the mark's: the Federal Reserve Board's monthly averages (G.5), on FRED, of the [franc](https://fred.stlouisfed.org/series/EXFRUS), the [lira](https://fred.stlouisfed.org/series/EXITUS), the [guilder](https://fred.stlouisfed.org/series/EXNEUS), the [markka](https://fred.stlouisfed.org/series/EXFNUS) and the [Irish pound](https://fred.stlouisfed.org/series/EXUSIR) from 1971-01, and the [peseta](https://fred.stlouisfed.org/series/EXSPUS) and the [escudo](https://fred.stlouisfed.org/series/EXPOUS) from 1973-01; for the European Union the [ECU's](https://ec.europa.eu/eurostat/databrowser/view/ert_bil_eur_m/default/table?lang=en), Eurostat's.
- **The peso before 1993-11-08:** Banco de México's own daily rate (<https://www.banxico.org.mx>, series SF63528) from 1954-04-19, in today's pesos ([Exchange rates](?help=exchange-rates)).
- **The rand before 1980:** the OECD's monthly averages on FRED ([CCUSMA02ZAM618N](https://fred.stlouisfed.org/series/CCUSMA02ZAM618N)) from 1957-01, and from 1946-01 to 1956 worked out from the pound sterling's, two rand to the pound ([Exchange rates](?help=exchange-rates)).
- **The złoty, the koruna, the forint and the leu:** the ECB's daily reference rates of the euro in each, over its rate in U.S. dollars, from 1999-01-04; before it the IMF's monthly means, the złoty's and the leu's from 1957-01, the forint's from 1968-01, the koruna's from 1993-01, in today's money ([Exchange rates](?help=exchange-rates)). Neither FRED nor the Bank of Canada is asked for them.

Where there is no rate (the pound before 1791, the Canadian dollar before 1858, the euro before 1948-06-21, the peso before 1954-04-19, the rand before 1946, the real before 1995-01-02, the Swiss franc, the Swedish krona and the New Zealand dollar before 1971-01-04, the Icelandic króna, the złoty and the leu before 1957, the forint before 1968, the koruna before 1993), or Bottom is no longer below Top once converted, the log warns and the limit is left to the axis.

With a [master currency](?help=master-currency), a chart converted to it draws in the master's currency, and its Top and Bottom are converted to that one: a limit with no code is in the nation's own currency still, at the chart's rate. A box dragged over such a chart writes its limits with the master's code.

## “All”

Beside each limit, "All" copies its value into every other nation's box, so one limit is set for every chart, and the command line writes it once (`--max:8`). A value typed into any box while it is ticked goes into the others; a blank is never copied. An amount is copied with its currency (20t from the U.S. box as USD20t), so each chart converts it at its own End date; a percentage is copied as it is. "All" is greyed while its box is blank, while fewer than two nations are ticked, and while the box itself is greyed.

## Zooming

A box dragged over a chart sets that chart's limits from its height, and Start and End from its width; the other charts' limits are left as they are, unless the limit's "All" is ticked. On the comparison, and under TTM % change, it sets Start and End alone. Back undoes it.

## Each nation's own

The limits are each nation's own, under its chart in the window and in its section on the page ([Canada](?help=canada), [the United States](?help=united-states), [the United Kingdom](?help=united-kingdom), [Germany](?help=germany), [France](?help=france), [Portugal](?help=portugal), [Italy](?help=italy), [Spain](?help=spain), [the Netherlands](?help=netherlands), [Japan](?help=japan), [Australia](?help=australia), [Finland](?help=finland), [Ireland](?help=ireland), [Denmark](?help=denmark), [Norway](?help=norway), [South Korea](?help=south-korea), [India](?help=india), [China](?help=china), [Mexico](?help=mexico), [South Africa](?help=south-africa), [Brazil](?help=brazil), [Switzerland](?help=switzerland), [Sweden](?help=sweden), [New Zealand](?help=new-zealand), [Iceland](?help=iceland), [Poland](?help=poland), [Czechia](?help=czechia), [Hungary](?help=hungary), [Romania](?help=romania), [the European Union](?help=european-union)). On the command line a limit with no prefix is for every chart (`--max:8`); a nation's prefix sets its chart alone (`--us:max:8`, `--cdn:top:5t`). Each nation's Top and Bottom are in its own currency:

### Canada

Top and Bottom are in Canadian dollars, C$, with k, m, b or t for thousands to trillions; a number alone is billions: `--cdn:top:5t`. Another nation's currency is named by its code (USD5t) and converted at the chart's End date; a limit with no code stays in C$ under a master currency.

### The United States

Top and Bottom are in U.S. dollars, $, with k, m, b or t for thousands to trillions; a number alone is billions: `--us:top:20t`. Another nation's currency is named by its code (CAD20t) and converted at the chart's End date; a limit with no code stays in $ under a master currency.

### The United Kingdom

Top and Bottom are in pounds sterling, £, with k, m, b or t for thousands to trillions; a number alone is billions: `--uk:top:5t`. Another nation's currency is named by its code (USD5t) and converted at the chart's End date; a limit with no code stays in £ under a master currency.

### Germany

Top and Bottom are in euros, €, with k, m, b or t for thousands to trillions; a number alone is billions: `--ger:top:5t`. Amounts before 1999 are Deutsche Marks at 1.95583 to the euro, so a limit is in euros throughout. Another nation's currency is named by its code (USD5t), converted at the chart's End date.

### France

Top and Bottom are in euros, €, with k, m, b or t for thousands to trillions; a number alone is billions: `--fr:top:5t`. Amounts before 1999 are French francs at 6.55957 to the euro, so a limit is in euros throughout. Another nation's currency is named by its code (USD5t), converted at the chart's End date.

### Portugal

Top and Bottom are in euros, €, with k, m, b or t for thousands to trillions; a number alone is billions: `--pt:top:500`. Amounts before 1999 are Portuguese escudos at 200.482 to the euro, so a limit is in euros throughout. Another nation's currency is named by its code (USD500b), converted at the chart's End date.

### Italy

Top and Bottom are in euros, €, with k, m, b or t for thousands to trillions; a number alone is billions: `--it:top:5t`. Amounts before 1999 are Italian lire at 1,936.27 to the euro, so a limit is in euros throughout. Another nation's currency is named by its code (USD5t), converted at the chart's End date.

### Spain

Top and Bottom are in euros, €, with k, m, b or t for thousands to trillions; a number alone is billions: `--es:top:2t`. Amounts before 1999 are Spanish pesetas at 166.386 to the euro, so a limit is in euros throughout. Another nation's currency is named by its code (USD2t), converted at the chart's End date.

### The Netherlands

Top and Bottom are in euros, €, with k, m, b or t for thousands to trillions; a number alone is billions: `--nl:top:1t`. Amounts before 1999 are Dutch guilders at 2.20371 to the euro, so a limit is in euros throughout. Another nation's currency is named by its code (USD1t), converted at the chart's End date.

### Japan

Top and Bottom are in yen, ¥, with k, m, b or t for thousands to trillions; a number alone is billions: `--jp:top:2000t`. Japan's debt is over ¥1,000 trillion (¥1,300.8 trillion in 2026-Q2), so with one of the two set the other falls back to a hundred times the other currencies' figures: ¥1 trillion or ¥10,000 trillion, ¥100 or ¥100 million per person. Another nation's currency is named by its code (USD10t), converted at the chart's End date.

### Australia

Top and Bottom are in Australian dollars, A$, with k, m, b or t for thousands to trillions; a number alone is billions: `--aus:top:3t` (Australia's prefix is `--aus:`, since `--au` is Automatic refresh). Another nation's currency is named by its code (USD2t), converted at the chart's End date.

### Finland

Top and Bottom are in euros, €, with k, m, b or t for thousands to trillions; a number alone is billions: `--fi:top:400b`. Amounts before 1999 are Finnish markkas at 5.94573 to the euro, so a limit is in euros throughout. Another nation's currency is named by its code (USD400b), converted at the chart's End date.

### Ireland

Top and Bottom are in euros, €, with k, m, b or t for thousands to trillions; a number alone is billions: `--ie:top:800b`. Amounts before 1999 are Irish pounds at 0.787564 to the euro, so a limit is in euros throughout. Another nation's currency is named by its code (USD800b), converted at the chart's End date.

### Denmark

Top and Bottom are in Danish kroner, DKr, with k, m, b or t for thousands to trillions; a number alone is billions: `--dk:top:4t`. Another nation's currency is named by its code (EUR500b), converted at the chart's End date.

### Norway

Top and Bottom are in Norwegian kroner, NKr, with k, m, b or t for thousands to trillions; a number alone is billions: `--nor:top:8t` (`no` names Norway in `--nations` alone, since `--no:` would begin the options that start with `--no-`). Another nation's currency is named by its code (EUR500b), converted at the chart's End date.

### South Korea

Top and Bottom are in won, ₩, with k, m, b or t for thousands to trillions; a number alone is billions: `--kr:top:5000t`. South Korea's GDP is over ₩3,000 trillion (₩3,159 trillion in 2026-Q3), so with one of the two set the other falls back to a hundred times the other currencies' figures, as Japan's does: ₩1 trillion or ₩10,000 trillion, ₩100 or ₩100 million per person. Another nation's currency is named by its code (USD2t), converted at the chart's End date.

### India

Top and Bottom are in rupees, ₹, with k, m, b or t for thousands to trillions; a number alone is billions: `--ind:top:500t` (`in` names India in `--nations` alone, since `--in:` would be `--interest`). India's debt grew from ₹0.7 trillion in 1981 to ₹295.5 trillion in 2026-Q2, so with one of the two set the other falls back to ten times the other currencies' figures: ₹100 billion or ₹1,000 trillion, ₹10 or ₹10 million per person. Another nation's currency is named by its code (USD5t), converted at the chart's End date.

### China

Top and Bottom are in yuan, CN¥, with k, m, b or t for thousands to trillions; a number alone is billions: `--cn:top:200t`. China's GDP is about CN¥146 trillion (2026-Q3), so with one of the two set the other falls back to ten times the other currencies' figures: CN¥100 billion or CN¥1,000 trillion, CN¥10 or CN¥10 million per person. Another nation's currency is named by its code (USD20t), converted at the chart's End date; `¥` alone names Japan's yen.

### Mexico

Top and Bottom are in pesos, MX$, with k, m, b or t for thousands to trillions; a number alone is billions: `--mx:top:50t`. Mexico's GDP is about MX$38 trillion (2026-Q3); with one of the two set the other falls back to MX$10 billion or MX$100 trillion, so for a chart from before 1990 give both. Another nation's currency is named by its code (USD3t), converted at the chart's End date; a `$` alone is refused.

### South Africa

Top and Bottom are in rand, R, with k, m, b or t for thousands to trillions; a number alone is billions: `--za:top:10t` or `--za:top:R10t`. South Africa's GDP is about R8.4 trillion (2026-Q3); with one of the two set the other falls back to R10 billion or R100 trillion, so for a chart from before 1990, when its interest passed R10 billion, give both. Another nation's currency is named by its code (USD300b), converted at the chart's End date.

### Brazil

Top and Bottom are in reais, R$, with k, m, b or t for thousands to trillions; a number alone is billions: `--br:top:20t` or `--br:top:BRL20t`. Brazil's GDP is about R$13.5 trillion (2026-Q3); with one of the two set the other falls back to R$10 billion or R$100 trillion, so give both for a chart of its states' and municipalities' interest, which was under R$10 billion to 2015. Another nation's currency is named by its code (USD3t), converted at the chart's End date. On a command line an amount with R$ needs single quotes.

⚠ `'--br:top:R$120t'` is 120 trillion reais. Without the single quotes, or in double ones, Bash takes `$1` for a variable and hands the program `R20t`, twenty trillion rand, which it accepts and converts; PowerShell hands it `R` alone. `BRL120t`, or `120t` with no mark, needs no quotes. In the window and on the page R$ is typed as it is.

### Switzerland

Top and Bottom are in Swiss francs, CHF, with k, m, b or t for thousands to trillions; a number alone is billions: `--ch:top:1t` or `--ch:top:CHF1t`. Switzerland's GDP is about CHF890 billion (2026-Q3); with one of the two set the other falls back to CHF10 billion or CHF100 trillion, and its interest has been under CHF10 billion throughout, so give both for a chart with it. Another nation's currency is named by its code (USD1t), converted at the chart's End date.

⚠ Min may have to be below zero: Switzerland's yields and policy rate were from 2015 to 2022, so `--ch:min:0` hides them there.

### Sweden

Top and Bottom are in Swedish kronor, SKr, with k, m, b or t for thousands to trillions; a number alone is billions: `--swe:top:8t` (`se` names Sweden in `--nations` alone, since `--se` begins `--settings`). Another nation's currency is named by its code (EUR500b), converted at the chart's End date.

⚠ Max keeps the 500% of September 1992 off a chart that reaches back to it: `--swe:max:16`. Min may have to be below zero: Sweden's yields and policy rate were at times from 2014 to 2022.

### New Zealand

Top and Bottom are in New Zealand dollars, NZ$, with k, m, b or t for thousands to trillions; a number alone is billions: `--nz:top:500` or `'--nz:top:NZ$500b'`, in single quotes, or a shell takes the `$5` for a variable. Another nation's currency is named by its code (USD300b), converted at the chart's End date.

⚠ Max keeps the 265% of March 1985 off a chart that reaches back to it: `--nz:max:30`.

### Iceland

Top and Bottom are in krónur, IKr, with k, m, b or t for thousands to trillions; a number alone is billions: `--is:top:6000` or `--is:top:IKr6t`. Another nation's currency is named by its code (USD40b), converted at the chart's End date.

⚠ Max keeps the 38% of February 2001 off a chart with the overnight rate: `--is:max:20`.

### Poland

Top and Bottom are in złotys, zł, with k, m, b or t for thousands to trillions; a number alone is billions: `--pl:top:5000` or `--pl:top:zł5t` (`pol` names Poland in `--nations` and `--base` alone, since `--pol` begins `--policy`). Another nation's currency is named by its code (EUR1t), converted at the chart's End date.

⚠ Max keeps the 1,200% of 1990's inflation off a chart that reaches back to it: `--pl:max:40`.

### Czechia

Top and Bottom are in koruny, Kč, with k, m, b or t for thousands to trillions; a number alone is billions: `--cz:top:10000` or `--cz:top:Kč10t`. Another nation's currency is named by its code (EUR400b), converted at the chart's End date.

⚠ Max keeps the overnight rate's 71.5% and the policy rate's 39% of 1997 off a chart that reaches back to them: `--cz:max:20`.

### Hungary

Top and Bottom are in forints, Ft, with k, m, b or t for thousands to trillions; a number alone is billions: `--hu:top:100t` or `--hu:top:Ft100t`. Hungary's GDP is Ft 90 trillion (2026-Q3), so with one of the two set the other falls back to ten times the other currencies' figures: Ft100 billion or Ft1,000 trillion, Ft10 or Ft10 million per person. Another nation's currency is named by its code (EUR250b), converted at the chart's End date.

⚠ Min may have to be below zero: Hungary's bills and its overnight rate were at times from 2016 to 2020, so `--hu:min:0` hides them there.

### Romania

Top and Bottom are in lei, with k, m, b or t for thousands to trillions; a number alone is billions: `--ro:top:3000` or `--ro:top:lei3t`. ⚠ With one of the two set the other falls back to lei10 billion or lei100 trillion, and Romania's debt was under lei10 billion until 1999 and its interest until the end of 2009, so give both for a chart with them. Another nation's currency is named by its code (EUR500b), converted at the chart's End date.

⚠ Max keeps the inflation and the overnight rate of the 1990s, over 100%, off a chart that reaches back to them: `--ro:max:25`.

### The European Union

Top and Bottom are in euros, €, with k, m, b or t for thousands to trillions; a number alone is billions: `--eu:top:20000` or `--eu:top:€20t`. Another nation's currency is named by its code (USD20t), converted at the chart's End date.

### Gold

Top and Bottom are the numbers of its price's axis, each currency's price of a troy ounce, as `5000` or `5k`: `--xau:top:5000` (or `--gold:top:5000`). They take no currency, and "All" passes them by. Max and Min are greyed: the chart has no yields.

### Silver

Top and Bottom are the numbers of its price's axis, each currency's price of a troy ounce, as `50`: `--xag:top:50` (or `--silver:top:50`). They take no currency, and "All" passes them by. Max and Min are greyed: the chart has no yields.

### Platinum

Top and Bottom are the numbers of its price's axis, each currency's price of a troy ounce, as `2000` or `2k`: `--xpt:top:2000` (or `--platinum:top:2000`). They take no currency, and "All" passes them by. Max and Min are greyed: the chart has no yields.

### Palladium

Top and Bottom are the numbers of its price's axis, each currency's price of a troy ounce, as `2000` or `2k`: `--xpd:top:2000` (or `--palladium:top:2000`). They take no currency, and "All" passes them by. Max and Min are greyed: the chart has no yields.

### Copper

Top and Bottom are the numbers of its price's axis, each currency's price of a tonne, as `15000`: `--cpr:top:15000` (or `--copper:top:15000`). They take no currency, and "All" passes them by. Max and Min are greyed: the chart has no yields.

### Aluminium

Top and Bottom are the numbers of its price's axis, each currency's price of a tonne, as `5000`: `--alu:top:5000` (or `--aluminium:top:5000`). They take no currency, and "All" passes them by. Max and Min are greyed: the chart has no yields.

### Nickel

Top and Bottom are the numbers of its price's axis, each currency's price of a tonne, as `50000`: `--nkl:top:50000` (or `--nickel:top:50000`). They take no currency, and "All" passes them by. Max and Min are greyed: the chart has no yields.

### Zinc

Top and Bottom are the numbers of its price's axis, each currency's price of a tonne, as `5000`: `--znc:top:5000` (or `--zinc:top:5000`). They take no currency, and "All" passes them by. Max and Min are greyed: the chart has no yields.

### Lead

Top and Bottom are the numbers of its price's axis, each currency's price of a tonne, as `4000`: `--led:top:4000` (or `--lead:top:4000`). They take no currency, and "All" passes them by. Max and Min are greyed: the chart has no yields.

### Tin

Top and Bottom are the numbers of its price's axis, each currency's price of a tonne, as `60000`: `--tin:top:60000`. They take no currency, and "All" passes them by. Max and Min are greyed: the chart has no yields.

### Iron ore

Top and Bottom are the numbers of its price's axis, each currency's price of a tonne, as `300`: `--iro:top:300` (or `--ironore:top:300`). They take no currency, and "All" passes them by. Max and Min are greyed: the chart has no yields.

### WTI crude oil

Top and Bottom are the numbers of its price's axis, each currency's price of a barrel, as `150`: `--wti:top:150`. They take no currency, and "All" passes them by. Max and Min are greyed: the chart has no yields.

### Brent crude oil

Top and Bottom are the numbers of its price's axis, each currency's price of a barrel, as `150`: `--brt:top:150` (or `--brent:top:150`). They take no currency, and "All" passes them by. Max and Min are greyed: the chart has no yields.

### WCS crude oil

Top and Bottom are the numbers of its price's axis, each currency's price of a barrel, as `120`: `--wcs:top:120`. They take no currency, and "All" passes them by. Max and Min are greyed: the chart has no yields.

### NYH gasoline

Top and Bottom are the numbers of its price's axis, each currency's price of a U.S. gallon, as `5`: `--gsl:top:5` (or `--gasoline:top:5`). They take no currency, and "All" passes them by. Max and Min are greyed: the chart has no yields.

### NYH diesel

Top and Bottom are the numbers of its price's axis, each currency's price of a U.S. gallon, as `6`: `--dsl:top:6` (or `--diesel:top:6`). They take no currency, and "All" passes them by. Max and Min are greyed: the chart has no yields.

### Henry Hub NG

Top and Bottom are the numbers of its price's axis, each currency's price of a million Btu, as `15`: `--hhg:top:15` (or `--henryhub:top:15`). They take no currency, and "All" passes them by. Max and Min are greyed: the chart has no yields.

### AECO NG

Top and Bottom are the numbers of its price's axis, each currency's price of a million Btu, as `15`: `--aec:top:15` (or `--aeco:top:15`). They take no currency, and "All" passes them by. Max and Min are greyed: the chart has no yields.

### Europe NG

Top and Bottom are the numbers of its price's axis, each currency's price of a million Btu, as `50`: `--eug:top:50` (or `--europegas:top:50`). They take no currency, and "All" passes them by. Max and Min are greyed: the chart has no yields.

### Japan LNG

Top and Bottom are the numbers of its price's axis, each currency's price of a million Btu, as `25`: `--lng:top:25` (or `--japanlng:top:25`). They take no currency, and "All" passes them by. Max and Min are greyed: the chart has no yields.

### Coal

Top and Bottom are the numbers of its price's axis, each currency's price of a tonne, as `600`: `--coa:top:600` (or `--coal:top:600`). They take no currency, and "All" passes them by. Max and Min are greyed: the chart has no yields.

### Wheat

Top and Bottom are the numbers of its price's axis, each currency's price of a tonne, as `500`: `--wht:top:500` (or `--wheat:top:500`). They take no currency, and "All" passes them by. Max and Min are greyed: the chart has no yields.

### Rice

Top and Bottom are the numbers of its price's axis, each currency's price of a tonne, as `600`: `--ric:top:600` (or `--rice:top:600`). They take no currency, and "All" passes them by. Max and Min are greyed: the chart has no yields.

### Soybeans

Top and Bottom are the numbers of its price's axis, each currency's price of a tonne, as `700`: `--soy:top:700` (or `--soybeans:top:700`). They take no currency, and "All" passes them by. Max and Min are greyed: the chart has no yields.

### Maize

Top and Bottom are the numbers of its price's axis, each currency's price of a tonne, as `350`: `--maz:top:350` (or `--maize:top:350`). They take no currency, and "All" passes them by. Max and Min are greyed: the chart has no yields.

### Coffee

Top and Bottom are the numbers of its price's axis, each currency's price of a kilogram, as `15`: `--cof:top:15` (or `--coffee:top:15`). They take no currency, and "All" passes them by. Max and Min are greyed: the chart has no yields.

### Cocoa

Top and Bottom are the numbers of its price's axis, each currency's price of a kilogram, as `20`: `--coc:top:20` (or `--cocoa:top:20`). They take no currency, and "All" passes them by. Max and Min are greyed: the chart has no yields.

### Sugar

Top and Bottom are the numbers of its price's axis, each currency's price of a kilogram, as `2`: `--sug:top:2` (or `--sugar:top:2`). They take no currency, and "All" passes them by. Max and Min are greyed: the chart has no yields.

### Cotton

Top and Bottom are the numbers of its price's axis, each currency's price of a kilogram, as `5`: `--ctn:top:5` (or `--cotton:top:5`). They take no currency, and "All" passes them by. Max and Min are greyed: the chart has no yields.

### Beef

Top and Bottom are the numbers of its price's axis, each currency's price of a kilogram, as `15`: `--bee:top:15` (or `--beef:top:15`). They take no currency, and "All" passes them by. Max and Min are greyed: the chart has no yields.

### Share-price indexes

Top and Bottom are the numbers of the chart's axis, on which the share prices are 100 on their first date, as `500` for five times as much: `--eqca:top:500` for Canadian shares, `--eqgb:top:500` for UK shares, "eq" before the nation's code. They take no currency, and "All" passes them by. Max and Min are greyed: the chart has no yields.

### Companies

Top and Bottom are the numbers of the chart's axis, the company's market value, as `10T` for ten trillion U.S. dollars, or of the currency the chart is drawn in: `--nvda:top:10t`, `--nvda:bottom:100b`, by its share's symbol or its name. A number alone is itself, not billions. They take no currency, and "All" passes them by. Max and Min are greyed: the chart has no yields.

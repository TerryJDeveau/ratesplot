# RatesPlot: Interest rates and related time series, by nation

Government bond yields against public debt, TTM GDP, and interest outlays, for Canada, the
United States and the United Kingdom, and when asked for Germany, France, Portugal, Italy, Spain, the Netherlands, Japan, Australia,
Finland, Ireland, Denmark, Norway, South Korea, India, China, Mexico, South Africa, Brazil, Switzerland, Sweden, New Zealand, Iceland, Poland, Czechia, Hungary and Romania, and of the European Union as one, on one two-axis chart per country. Opened with nothing chosen (the factory settings, since
version 9.50), it draws Canada's, the U.S.'s and the UK's charts from 2026-01-01 (from 2028 on, from 1 January of the year
before): each nation's 10-year yield, policy rate, inflation and one mortgage rate, each line's latest value at its end; debt,
GDP and interest, the other yields and mortgage rates and the other nations when they are chosen. The data come from their sources each time: Statistics Canada,
the Bank of Canada, FRED (read through its API, which needs a free key of your own, read from the environment variable
`FRED_API_KEY`: since December 2026 FRED's graph download refuses programs, so without a key FRED's series are drawn
from the history built into the program, with a warning; the web page asks FRED nothing and draws them from that
history, which a daily job brings up to date and the page reads from this repository on GitHub. This product uses the FRED® API but is not endorsed or certified by the
Federal Reserve Bank of St. Louis: [FRED® API Terms of Use](https://fred.stlouisfed.org/docs/api/terms_of_use.html)),
the U.S. Treasury and the U.S. Census Bureau; the Bank of England and the Office for National
Statistics for the UK; the Deutsche Bundesbank, the ECB and Eurostat for Germany; FRED (the OECD's
10-year yield and national price index), the ECB and Eurostat for France, Portugal, Italy, Spain, the Netherlands, Finland
(its 10-year Eurostat's), Ireland, Denmark (its 10-year Eurostat's, its policy rate Statistics Denmark's) and Norway (its policy rate the BIS's, its mortgage rates Statistics Norway's), the
Banco de Portugal's BPstat for Portugal's daily yields, the Banque de France's Webstat for France's (its API needs a free
key, read from the environment variable `WEBSTAT_API_KEY`; without one, France's yields are drawn from the history built into
the program, with a warning), and the Banco de España's statistics for Spain's; the Ministry of Finance, the Bank of Japan, the IMF and FRED for Japan; the Reserve Bank
of Australia, the Australian Bureau of Statistics (its data API and its spreadsheets) and FRED for Australia (both nations' debt at
face value is the Bank for International Settlements', as FRED carries it; so is the debt at market value of the UK, Switzerland, Sweden,
Poland, Czechia, Hungary and the nations of Europe named above, where the U.S. federal debt's is the Federal Reserve Bank of Dallas's, on FRED too, and Canada's
Statistics Canada's); FRED (the OECD's 10-year yield, the BIS's debt at market
value and the IMF's GDP), the IMF and the BIS (its policy rate) for South Korea, and the same three (the BIS's debt at face
value) for India, with the Reserve Bank of India's figures, which the daily job alone reads and no chart asks for (month-end yields,
the call rate, interest and debt by level, housing loans, the newest weeks of its repo rate); for China its Ministry of Finance (its
government bond yield curve, local governments' debt, the interest on their special debt) and the World Bank (central government's
debt, CC BY 4.0), which the daily job alone reads too, the IMF (GDP, the general budgets' interest, consumer prices, the balance of
payments), the BIS (two one-year lending rates; the central bank's own rate is on no source a program may read), FRED (the BIS's
debt, the IMF's estimate) and the National Bureau of Statistics' yearbook (the newest years' interest, typed in); for Mexico Banco
de México (<https://www.banxico.org.mx>: the bills' yields and the bonds' prices, from which the program works out their yields, the
target, overnight and mortgage rates, consumer prices, the federal government's interest, the peso before 1993-11; its service needs a
token of one's own, read from the environment variable `BOM_QUERY_TOKEN`; without one nothing is asked of it, and the chart
draws what the daily job last read), the World Bank (general government's, the public sector's and the states' debt), the IMF (GDP, the
balance of payments, the states' interest) and FRED (the BIS's debt of the federal government, the population); for South Africa
FRED (the OECD's 10-year yield and GDP before the end of 1993, the BIS's debt of the national government, the population), the IMF (the
91-day bill, the money market and prime lending rates, GDP, interest, the balance of payments), the BIS (the policy rate, consumer
prices), the World Bank (general government's debt, which the daily job alone reads) and the National Treasury, Republic of South
Africa (its interest from 2024-07, from its monthly statements, which nothing asks for: `tools/add_south_african_interest.py` adds a
later one's months); its prime lending rate is worked out by
the day from 2001-09-05, as the policy rate plus 3.50 points, which the IMF's month ends equal; for Brazil, drawn from 1995, the
first whole year of the real, its Treasury (Tesouro Nacional, Tesouro Transparente: the daily rates of the bonds it offers small
investors, nominal and real, which the daily job alone reads), its central bank (Banco Central do Brasil: the target for the Selic rate, the Selic, home loans, the
debt by its own measure, GDP to 1996-11), FRED (the BIS's debt of general government, the population) and the IMF (GDP, interest,
debt and interest by level, consumer prices, the balance of payments). The Treasury's figures and the central bank's rates are
published under the [Open Database License](https://opendatacommons.org/licenses/odbl/1-0/) (ODbL); for Switzerland, the
Swiss National Bank (the daily yields of the Confederation's bonds, its policy rate since 2019, the mortgage rates the banks publish,
the balance of payments: used for non-commercial purposes, the source named, as [its terms](https://data.snb.ch/en/disclaimer_copyright)
allow), the BIS (the policy rate before), FRED (the BIS's debt, the OECD's 10-year before 1988, the population), Eurostat (GDP, interest)
and the IMF (consumer prices, debt by level, GDP to 1994); for Sweden, Sveriges Riksbank (the daily yields of the state's bonds
and bills, its policy rate, SWESTR: free to use, [the Riksbank named as the source](https://www.riksbank.se/en-gb/statistics/interest-rates-and-exchange-rates/retrieving-interest-rates-and-exchange-rates-via-api/faq--the-api-for-interest-rates-and-exchange-rates/),
SWESTR under [its conditions](https://www.riksbank.se/en-gb/statistics/swestr/conditions-for-use-and-re-publishing/)), Eurostat, the ECB, FRED and the IMF (GDP to 1992); for New Zealand,
the IMF (consumer prices, GDP, the government's interest and debt by level, the Treasury bill, the balance of payments), the
BIS (its policy rate) and FRED (the 10-year yield, the BIS's debt of general government, the population); for Iceland,
Statistics Iceland (its government's debt securities and loans, which the program adds up:
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)), Eurostat (GDP, interest, the balance of payments), the BIS (the
policy rate, consumer prices), the IMF (the yield of its index-linked bonds, debt to 1997, GDP to 1994) and FRED (the 5-year
yield to 2022-08, the overnight rate, the króna, the population); for Poland, Czechia, Hungary and Romania, each one's own
offices, which the daily job alone reads and no chart asks for: Narodowy Bank Polski (nbp.pl: POLONIA, the overnight rate, from
2005-01-24, first obtained on 2026-12-27 and renewed by that job; the message log and a saved data file or picture give the day the
data are updated to; the bank gives fractions of one, the program percent: [its terms](https://static.nbp.pl/dokumenty/regulaminy/regulamin_nbppl_en.pdf)), the Czech National Bank (CZEONIA, the
overnight rate, from 2002-01-02: [its terms](https://www.cnb.cz/en/privacy-statement-and-disclaimer/disclaimer-copyright/)), Hungary's
Government Debt Management Agency (ÁKK: the daily yields of the state's bonds and bills from 2002-01-03:
[its terms, in Hungarian](https://www.akk.hu/hu/jogi-nyilatkozatok)), the Magyar Nemzeti Bank (HUFONIA, the overnight rate, from
2002-01-02, and the yields at month ends before 2002:
[its terms](https://www.mnb.hu/en/the-central-bank/practical-issues/disclaimer)), and the National Bank of Romania (the average rate
of each day's deals between banks from 2005-01-03: [its terms, in Romanian](https://www.bnr.ro/2281-termeni-si-conditii)); Romania's
daily yields, from 2011-01-10, are from the fixing of the National Bank of Romania and LSEG, each the midpoint that the program works out
from the day's bid and ask; for all four Eurostat (Poland's and Czechia's 10-year yield by the month, and Romania's before 2011,
GDP, debt, interest, the balance of payments, prices, the population, the overnight rate by the month before each one's days), the
ECB (mortgage rates, the debt to 1999, the exchange rates from 1999), the BIS (the policy rates, Czechia's and Romania's consumer
prices to 1995), the IMF (GDP to 1994, none for Czechia, the exchange rates before 1999) and FRED (Poland's and Hungary's consumer
prices to 1995, the BIS's debt of Hungary from 1969 to 1994); for the European Union, Eurostat (the members' average
10-year yield, their GDP, debt and interest added up, its payments with the world outside it, prices, the population) and the
ECB (the debt to 1999, and the euro area's policy and overnight rates). The history
before the sources' own series (back to 1867 for Canadian federal debt, to about 1700 for the UK's
national debt and GDP, to 1956 for Germany's 10-year yield) is built into the code. So is the
history of the series the program reads from the Bank of England's database, the Bank of
Canada's Valet, FRED, the ECB's Data Portal, Eurostat, the ONS, the Bundesbank and Statistics
Canada (`ratesplot/data/boe/`, `ratesplot/data/boc/`, `ratesplot/data/fred/`, `ratesplot/data/ecb/`,
`ratesplot/data/eurostat/`, `ratesplot/data/ons/`, `ratesplot/data/bbk/`, `ratesplot/data/statcan/`,
`ratesplot/data/statbank/` (Statistics Denmark),
`ratesplot/data/bis/` (the BIS), `ratesplot/data/ssb/` (Statistics Norway),
`ratesplot/data/rbi/` (the Reserve Bank of India, read by the daily job alone),
`ratesplot/data/mofcn/` (China's Ministry of Finance, the same), `ratesplot/data/qpsd/` (the World Bank's debt statistics, the same),
`ratesplot/data/banxico/` (Banco de México, <https://www.banxico.org.mx>),
`ratesplot/data/zatreasury/` (the National Treasury, Republic of South Africa, added by hand),
`ratesplot/data/tesouro/` (Tesouro Nacional (Tesouro Transparente), Open Database License, read by the daily job alone) and
`ratesplot/data/bcb/` (Banco Central do Brasil, Open Database License; its debt and GDP by the bank's leave, the source named),
whose tables stay under the ODbL whatever the program's own licence (the `LICENCE.txt` in each says so),
`ratesplot/data/snb/` (Swiss National Bank, for non-commercial purposes, as its `LICENCE.txt` says, read by the daily job alone),
`ratesplot/data/riksbank/` (Sveriges Riksbank, the source named, as its `LICENCE.txt` says, read by the daily job alone),
`ratesplot/data/statice/` (worked out from Statistics Iceland's figures, CC BY 4.0, as its `LICENCE.txt` says, read by the daily job alone),
`ratesplot/data/nbp/` (Narodowy Bank Polski, nbp.pl), `ratesplot/data/cnb/` (the Czech National Bank), `ratesplot/data/akk/` (Hungary's
Government Debt Management Agency, ÁKK), `ratesplot/data/mnb/` (the Magyar Nemzeti Bank) and `ratesplot/data/bnr/` (the National Bank of
Romania; its yields the midpoints, worked out by the program, of the bid and the ask of its and LSEG's fixing), each source named, as the
`LICENCE.txt` in each says, and read by the daily job alone,
`ratesplot/data/frankfurter/` (Frankfurter, gold, silver, platinum and palladium), `ratesplot/data/worldbank/` (the World Bank's
commodity prices, CC BY 4.0: theirs, and the monthly ones of the other commodities, which no drawing asks for),
`ratesplot/data/alberta/` (the Government of Alberta's prices of Western Canadian Select and of natural gas; contains information licensed under the Open Government Licence - Alberta,
and, for non-commercial use, figures of its Economic Dashboard, as its `LICENCE.txt` says; read by the daily job alone), `ratesplot/data/usgs/` (the U.S. Geological Survey, old silver; no longer changes), `ratesplot/data/oil/` (WTI and U.S. gas before their daily prices, from FRED and the U.S. Energy Information Administration; no longer changes),
`ratesplot/data/revenue/` (each government's revenue over twelve months, by nation and level, worked out by the program from the
figures of the U.S. Bureau of Economic Analysis, Statistics Canada, the ONS, Eurostat, the OECD and the IMF, for `--own-revenue`; which no drawing asks for),
`ratesplot/data/listed/` (the value of each nation's listed companies, for `--listed`: OECD (2026), Financial balance sheets, non-consolidated,
OECD Data Explorer, <https://data-explorer.oecd.org/>; the Board of Governors of the Federal Reserve System, its funds' shares taken out by the program; the
Bank of Japan; Eurostat; and the World Bank, CC BY 4.0, turned from U.S. dollars by the program; which no drawing asks for),
`ratesplot/data/oecd/` (the share-price indexes of thirty nations, for `--equities`: OECD (2026), Financial market, Share prices,
OECD Data Explorer, <https://data-explorer.oecd.org/>; which no drawing asks for), `ratesplot/data/companies/` (the market values of the
largest companies by the quarter from the end of 1993, for `--companies`, worked out by the program from filings with the U.S. Securities and Exchange
Commission, <https://www.sec.gov/edgar/search/>: a share's price from money managers' reports times the shares outstanding; and what eight
were worth before their listing, estimated, the filing behind each named in `before_listing.csv`; for four listed elsewhere, the price from
index funds' reports there and the shares and results from the companies' own reports, each named in `counts.csv` and `results.csv`; and a share's price, earnings and revenue,
the last two over twelve months and from the companies' own reports there; which no drawing asks for), `ratesplot/data/g5/` (the euro nations' own currencies before 1999, the Federal Reserve Board's monthly averages, from FRED, and Eurostat's of the ECU; no longer changes),
one file per series): of each, a drawing asks the source only for the last
two months (the current month of the Bank of England's yield curves), or the last 24 for a series that may be revised (the Bank of England's quoted mortgage
rates, the Bank of Canada's brokers' variable rate, FRED's GDP, debt, interest, population and
mortgage rates, the ECB's mortgage rates, and every Eurostat, ONS and Statistics
Canada series: Germany's, the UK's and Canada's debt, interest, GDP and population). Of two sources that the
daily job alone asks, it asks little: of the Brazilian Treasury's file, 14.8 MB and newest day first, the first 64 KB, some
fifteen days; of the Swiss National Bank's tables, which edition of each is out, and a table's figures only where that is a
new one. The ECB is slow
to answer on some days (in December 2026, up to a minute a request, or not at all), so it is asked
as little as may be: all its nations' mortgage rates in one request, and only once a month newer
than those built in can be out (it publishes a month's about five weeks after the month ends); its
yearly debt, drawn only before 2000, not at all; and a drawing waits 30 seconds for it at most. The ONS cannot
be asked for part of a series, so it is asked for the whole, as before, and only its last 24 months
are taken. The Bundesbank's download is whole too, so the last two months of its yields are asked
of its web service, which can be asked from a date; so are Statistics Canada's tables, whose last
24 months are asked of its Web Data Service, one request per table. The CMHC mortgage rate, drawn
only before Canada's posted 5-year rate begins in 1975, is not asked for at all. Nor is a series
whose last two (or 24) months begin more than a year after the chart ends: every value such a
chart draws is built in (a chart may draw a figure dated up to one of its periods after its end,
such as a month's average mortgage rate dated by the month's last day).
What the job has baked since of China's and Brazil's yields and of India's repo rate and housing loans, whose sources no chart asks, and,
without a token, of Mexico's series, a chart
reads from this repository on GitHub, wherever it is drawn.
A job on GitHub (`.github/workflows/rebake.yml`, run each day at 06:37 UTC) bakes that history
again: a series whose only change is new values is committed straight to `main`; one whose
history changed (a value revised, a date added within it, dates the source no longer gives) goes
to a pull request from the branch `rebake-review`, and merging it accepts the change. Statistics
Canada's tables are baked from their ZIP files; a table whose ZIP meets the site's bot check (as
every ZIP did on 2026-11-18, while the Web Data Service answered) is read whole from the Web Data
Service instead, which gives the same values. The ECB's series are asked for in six requests, one
for each of its data sets, each made again if it is not answered, and once more after every other
source; what the ECB still does not give is taken from copies of its data, new values only: the
mortgage rates and the yearly debt from [DBnomics](https://db.nomics.world), the euro short-term
rate and the main refinancing rate from FRED (`ratesplot/ecb_stand_ins.py`). No copy of its exchange rates is known, so those wait for the next day.

## Three ways to run it

- **The web page** (`ratesplot/web.py`): open <https://ratesplot.streamlit.app> and choose
  the charts in the panel on the left. Drag a box on a chart to zoom to it, or turn the mouse
  wheel over it with Ctrl held to zoom the dates about the pointer, or drag with the right or middle button to
  move it. Off a chart's axes Ctrl and the wheel are the browser's own zoom, the chart growing with the rest, and on
  Windows a right drag opens the chart in a window of its own and moves it. Buttons move the dates and undo a zoom; each date has a calendar; the size keeps its shape when you change one side. Unzoom goes
  back to the charts before the first zoom or move since the last Reset. The page's
  address holds the chart's settings, so a chart can be bookmarked or
  sent; under the command line its link is in a box with a copy button (the default charts' link
  ends `?chart=`). The page remembers your last chart for your next visit, in a cookie in your
  browser, by the two boxes under Settings, "Remember my: settings, other choices" (see the window
  below), with the panel's width once you drag it and which of the blocks with a Select button are open;
  a link with a chart in it opens on that chart, those blocks closed. Settings remembered before version 9.50 (the page's
  cookie, the window's file) go on drawing what they drew; a link follows the factory settings.
  On a narrow screen (under 700 px, a phone) the page draws the chart 800 x 800 px with larger
  text, unless another size is given; its link and command line still draw the full-size chart.
  To run it on your own machine: `streamlit run streamlit_app.py`.
- **The desktop window** (`ratesplot/gui.py`): `python ratesplot.py`. It has the page's ways of
  moving the dates, and remembers your last settings: each command window
  its own, so several windows can be open at once. While the monitors are those it was saved with,
  it comes back as you left it, across several if it was stretched so; when they have changed, one
  that no longer fits is moved to the corner that suits and shrunk, keeping its shape, only if it
  cannot fit there at all, and one whose monitor has gone goes to the nearest. Two boxes, on the page too, say
  what is kept as you leave: "Remember my: settings" what is changed inside Settings, "other choices"
  everything chosen outside it, and which of the blocks with a Select button are open. Beside each such button, once it says
  Close, Clear all unticks the whole block; where nothing is left ticked, the charts stay as they are
  until the first new tick. Untick one of the two boxes to draw other charts without replacing its part of what
  was kept before. Both are ticked at first, and then start as you left them, unless the command line names a series or says `--no-rem`: both
  then start unticked, for that window alone. How the first is left is one of the other choices; that "other choices" is unticked is kept by itself. Under its command line
  is the same chart's address on the web page, each with its own Copy, and Go opens it in the
  browser. As it opens, the window gives the keyboard back to the window it was started from; a
  click or a turn of the wheel over it takes it (Ctrl+S, with or without Shift or Caps Lock, and F5
  then work). Anywhere but over a chart's axes, Ctrl and the wheel make everything in the window
  larger or smaller, its frame with it, as a browser's zoom does (Ctrl and 0: the usual size), and
  a right or middle drag moves the window; the size is remembered. More's windows open over the window, on its monitor. The handle between the controls and the charts sets the controls'
  width, remembered with the settings, and each row of controls takes as many as fit it. "Save log file" saves the
  message log as text (on the page, beside the log, the file named in UTC and marked Z). Its dialog and Export chart's open in
  the folder last saved to, remembered with the settings, and the first time in Documents; never in
  the program's own folder, so nothing saved lands among the repository's files.
  While a chart is drawn, the page (above the charts) and the window (beside the build line) say
  how much longer it should take, from what the drawings before it took, and how long it has taken so far.
- **The command line**: `python ratesplot.py --no-gui [options]`, or any options with the
  window. `python ratesplot.py --help` lists them all; the web page shows the same list. A plain
  window at the default size too large for its monitor is moved to the corner that suits, and its
  chart drawn at the size that fits; a size given with `--dim` is kept.

**Settings**, a button under Refresh, lists the program's own rules: in the window in a window of their own, on the
page in place of the charts until "Back to the charts". Forty-seven can be changed, each with a default and bounds: the
size and the start a chart has when none is given, how the regression segments are fitted, when changes are drawn as
multiples, how long a figure is carried on to today, the sizes of the type, how pale the pale parts are, and what a saved
file is: a PNG's compression, a JPG's quality, more dots, a PDF's page, a transparent ground, a watermark, seen or hidden,
and what the file says about itself. Some two hundred and forty
more are shown in grey, with their values and why they are fixed. A change is written into the command line and the
address (`--settings:segment-months=120`), so a link draws the same chart; `ratesplot/settings.py` holds the list.

**Private data**, a group in the window's Settings, opens four U.S. share-price indexes behind a password of your own: the
S&P 500, the Dow, the Nasdaq Composite and the Nasdaq-100, by the day. Their owners don't allow them to be published, so
they are in no file of this repository, no re-bake, no command line or address, and not on the web page; the window reads
them from FRED with your own key (`FRED_API_KEY`) and keeps nothing of them on the disk (`ratesplot/private_data.py`).

All three draw the same charts from the same code (`plotting.build_figure`).

The version is shown small at the top left of the window's controls and of the page's sidebar,
with the commit the program was started from (`v6.5, build: 8c3e41b`); `-v` or `--version` prints it, and a
`--save` run, which shows no window, prints it as its first line. The data saved end their subtitle
with it, unless `--no-ver` is given. It is
major.minor: the major goes up when a batch of the plan adds a new type of series, the minor at
each push of a build (`ratesplot.__version__`).

Each chart can be kept as a picture or as the data it shows: in the window "Export chart…"
(Ctrl+S), the type chosen in its dialog; on the page a menu of types beside "Export chart" under
each chart; on the command line `--save:FILE`. PNG is the chart as drawn, dot for dot; JPG, PDF and SVG the same
chart in those formats (PDF and SVG stay sharp at any size); Settings can change each of them. A picture and a workbook
say what they are in their properties (XMP and the older fields): the title, the program and its version, the sources
that ask to be named, and the command line and the web page's link that draw the chart again, never a folder or a name you haven't typed;
`--about-file:FILE` reads them. XLSX, CSV and TSV hold the data: the
title, the dates and the version that wrote them (`--no-ver` leaves the version out), then a column
for each curve as its legend names it, with its unit, and a row
for each date in the window on which any curve has a point, holding the value each line shows on
that date (a rate in force, or the straight line between two points, as drawn; blank where the
chart has no line, and on the days a line crosses from a source more than ten days late to the quote of the moment). The regression segments are fits, not data, and are not written. "XLSX-global"
is one workbook with a sheet for each chart. `--save:rates.png` writes a file for each chart,
named with its country's code (`rates_ca.png`, `rates_us.png`), and opens no window;
`--save:rates.xlsx` writes one workbook, a sheet for each chart.

Resting the pointer on a line for half a second shows, beside it, the line's name and its value
and date, as its end label would write them: in the window, on the page and in the plain
matplotlib windows (`--no-gui`). The pointer is caught within 3 pixels of a line in any direction,
and every line that near is read in the one box, the nearest first: each line's name in its own
colour with its value and date under it, a ring on each line's point, the box bordered in the
nearest line's colour. The read-out follows the pointer along the lines, and goes 2 seconds after
it has left them. A line's value is that of its last observation on or before the day under the
pointer, never one between two or from a later day; a curve drawn as steps (a quarterly figure, a
rate held until changed) gives the value in force on the date under the pointer and the date it was
observed ("$26.5T  2020-05-15 (observed 2020-03-31)"); a line filled in between its figures (Daily
values) or a projection to today, its value on that day, a projection marked "≈" and "(projected)";
an intraday quote, its time.

Under the value, each line gives its change: a plain subtraction in its own unit, and where that
unit isn't percent the percentage change of the same pair. A line filled in or projected gives its
change from the day before and that change's rate over a year ("+$4.97B, +1.4 bp a day (≈ +5.11%/yr)");
a policy or prime rate its last change and that change's date ("−25 bp on 2025-10-29"); any other
line its change from the observation before, with that one's date ("−3.0 bp from 2026-08-28"). A
change in a rate is in bp below 1 point and in pp from 1; a percentage change in bp below 1 % and
in % from 1; pp and % to three places (two where the third is 0), bp to a tenth below 10 and whole
from 10. Every figure in the read-out is rounded on its decimal digits, half away from zero.
"Hover read-out" turns it off, as `--no-hover` does; it changes no chart.
In the window it also hides the tips that pop up over the controls with an ⓘ beside them, whose
text a click on the ⓘ shows; the buttons keep theirs.

In the window and on the page the chart of the tab in front is drawn first and shown as soon as it
is ready, and the others after it, in the tabs' order; a tab brought to the front meanwhile is
drawn next. "Please wait" counts to the chart in front; after it, a grey line says the other tabs
are being drawn, and everything on the chart in front works meanwhile. A chart nothing of whose own
has changed is kept as it stands: the measure compared, its base and its own units draw the Compare
tab alone, a choice of one nation's own that nation's chart alone. A chart over an hour old is drawn
again with any change; Refresh and the automatic refresh draw every chart again.

"Automatic refresh" (`--auto-refresh`, at least `--au`; off by default) does what Refresh does every
5 minutes, or every so many minutes as given (`--au:10`; never fewer than 5): the intraday quotes
of the moment, and anything downloaded over an hour ago fetched again (over six hours ago, from a
source that publishes monthly or less often). Outside market hours
(8:00 to 17:00 on weekdays, in each chart's own market's time) it asks for the quotes first and
draws again only when one has changed. It is greyed, its tick kept, where nothing new can come: the
intraday quotes off, an End before today, or no chart showing a yield (or a spread) that the quotes
carry on. In the window and on the page its box and minutes sit with the quotes' box, and the page
says under the charts how often it refreshes. On the command line it draws the plain windows again
while they are open, or with `--save` writes the files again until Ctrl-C. Every file `--save`
writes goes first to a temporary file beside it, swapped in once closed, so a viewer never reads a
half-written file and none is held open between refreshes.

Every way of saving follows one rule: `--save` (refreshed or not), the window's Export chart and
its Save log file. A file the same run or window wrote before is replaced without a word. A file
already there that it did not write, or one another program holds (a workbook open in Excel), is
left as it is, and the new one written under the next free name, an underscore and a number:
`rates.xlsx` gives `rates_1.xlsx`, and a name already ending in an underscore and a number counts
on from it (`rates_3.xlsx` gives `rates_4.xlsx`, `rates_007.xlsx` `rates_008.xlsx`), except a number
of four, six or eight digits, which may be a year, a time or a date (`rates_2026.xlsx` gives
`rates_2026_1.xlsx`, `rates_20261028.xlsx` `rates_20261028_1.xlsx`); a count that would reach one
of those lengths gets a leading zero (`rates_999.xlsx` gives `rates_01000.xlsx`). The program says
which name it wrote, and a refreshed `--save` keeps that name from then on. The window's save dialogs offer a name no
file has; a file picked there, which Windows asks before replacing, is replaced. The page's Export
chart is the browser's download, which names the file itself.

When a source does not answer (it is down, or sends a web page such as its maintenance notice
in place of its data), the chart is drawn from the last good copy of that download, which is
kept on disk each time the download succeeds (`%LOCALAPPDATA%\ratesplot\last_good` on Windows,
`~/.cache/ratesplot/last_good` elsewhere); the web page says so above the charts, and the window
in its status line. Each copy replaces the one before, and any of the same request asked from an
earlier date (where a request starts moves on as the history built in grows); none is removed for
its age, since a source may be down for weeks. A Bank of England, Bank of Canada, FRED, ECB, Eurostat, ONS, Bundesbank or
Statistics Canada series with no copy kept is drawn from its history built into the code, to its
last date. A source that does not answer (it times out, refuses the connection, or sends an outage
page or a bot check, as the Bundesbank may behind a VPN) is asked nothing more in that drawing:
each of its series is drawn from its copy or its history built in, and the next drawing asks it
again. The message log gives one warning for each source that failed, with the cause once, the
copies drawn and their dates, and the series drawn from their history built in, grouped by how far
it reaches. A chart that cannot be drawn is left out and named in one line beginning "NOT DRAWN"
(in the window in red and bold, with the status line in red), and the other charts are drawn.
The web page's server keeps its copies only until it restarts. A
curve on the right axis whose source has stopped (or is left with only its baked history) ends a
year after its last figure instead of running on flat to the end of the chart.

A copy also stands in for its download while it is young: younger than an hour, or six hours for
a source asked only for monthly, quarterly or yearly figures (Eurostat, the ONS, Statistics
Canada, the ABS, Statistics Norway, the Bank of Japan's statistics, the IMF), for the ECB's and the
Bundesbank's series of those frequencies (the euro area's mortgage rates among them) and for the
page's daily copy of FRED's series, read from GitHub, it is used
without asking again, in the window, on the page and on the command line alike, so a chart drawn
again soon after a restart asks its sources nothing new. The policy rates and the central banks'
announcements are always asked, so a rate decision shows as soon as it is published; Refresh and
the automatic refresh ask again whatever was kept before them, but the monthly and slower figures,
which they leave for their six hours. The message log names the copies
used again, with the time the oldest was downloaded.

The nations' sources are fetched side by side, but each source's server gets one request at
a time from the program, and a request that fails is not made again in the same drawing. A
failed request is asked once more, 2 seconds later, only when its connection drops part way or
the server reports an error of its own. One the server still answers with an error of its own is
then left alone for ten minutes, and so is every request to a server that does not answer at all:
the drawings meanwhile use the last good copy or the history built in, with the usual warning, and
the message log says until when. The Refresh button asks at once; the automatic refresh does not.
A series whose source has stopped (the fed funds target
before its range, the ECB's minimum bid rate, EONIA) is drawn from its history built in, without
asking. The daily job asks its sources by the same rules. FRED, which took some 9 seconds for any
request in December 2026, is asked for the recent figures of up to 12 series at once, as its site
allows: the U.S. chart's series come in one request where they took a dozen (the daily job, which
reads each series whole, still asks them one at a time).

In the window and on the page a blank field shows in grey the value it stands for (the
automatic start, today's end, each chart's axis limits as drawn); a value typed in is black,
and a number typed without the 0 before its point (`.3`) gets it (`0.3`). A country ticked
becomes the current tab once its chart is drawn; Reset leaves the country boxes as they are.
The tabs take as many rows as their names need, in the window and on the page (on a phone's narrow
screen the page keeps them on one row, which scrolls). With a commodity ticked, its tab goes on the
last row of the nations' while that row, all the commodities' tabs and Compare on it, is at most
half full; else the commodities' tabs begin a row of their own.

A control that would change nothing is greyed, its tick or text kept for when it applies again:
% of GDP, % of own revenue, Per capita, the levels and the regression segments with no right-axis curve; Max and Min
with nothing on the yield axis, and the yield terms with Bond yields off; the intraday quotes when
the End is more than four days before today and no U.S. chart is shown (the U.S. chart takes the
Treasury's daily yields and debt at any End), and the projections to today when the End is more
than four days back; Blank in a calendar whose field is blank; an "All" box beside a value its box
refuses; and Reset when everything is at its defaults. On the page a country's own section shows
only while its box is ticked, as the window shows a tab only for a ticked country, and keeps its
values for when it is ticked again.

Beside each control is an ⓘ, never greyed. In the window a click on it opens a small panel: what
the control does, its command-line spelling, why it is greyed if it is ("Greyed because “Bond
yields” is unticked."), and, where there is more to say, More, which opens a window of its own
with the whole of it. On the page the ⓘ is Streamlit's tip, which says the same and ends with a
More link that opens the longer text alone in a new tab (`?help=percent-of-gdp`). The longer texts
are in `docs/help/`, one file per topic: % of GDP, and the sources' pages for debt, GDP, interest,
the levels of government, per capita, bond yields, policy rates, mortgage rates, yield spreads and
the latest values, which say where each nation's figures come from, how they are joined and how
soon they are published, with a link to each source; a page for each nation, opened from its
tick box, which says what its chart holds and links to those pages; and a page for each of the
other controls: Start and End, the axis limits (with the exchange rates a limit in another
currency is converted at), the master currency, regression segments, the projections to today, automatic refresh, the
hover read-out, the latest value at each line's end, and the chart's size and layout (the title,
the axes, the legend). A topic's link to another opens that topic: in the window in its own
window, on the page in a new tab.

Right of each country's axis limit is its unit (% for Max and Min, the country's currency for Top
and Bottom, none for a percentage of GDP) and an "All" box. Ticked, the limit goes into every
country's box, and a value typed into any of them goes into the others; the command line writes it
once, for every chart (`--max:8`). Unticked, each box keeps its value. A box emptied unticks its
"All" once Enter is pressed or the box is left. "All" needs two countries ticked and a value the
box takes. Top and Bottom go to the other countries with their currency: 20t in the U.S. box becomes
`USD20t` in the others.

Top and Bottom may be given in any of the nations' currencies, its code first: `--top:USD20t`,
`--bottom:EUR50b` (`CAD`, `USD`, `GBP`, `EUR`, `JPY`, `AUD`, `DKK`, `NOK`, `KRW`, `INR`, `CNY`, `MXN`, `ZAR`, `BRL`, `CHF`, `SEK`, `NZD`, `ISK`, `PLN`, `CZK`, `HUF`, `RON`; `C$`, `US$`, `£`, `€`, `¥`, `A$`, `DKr`, `NKr`, `₩`, `₹`, `CN¥`,
`MX$`, `R`, `R$`, `SKr`, `NZ$`, `IKr`, `zł`, `Kč`, `Ft` and `lei` are accepted too, but a `$` on a PowerShell or bash command line needs single quotes,
`'--br:top:R$120t'`: without them bash hands the program `R20t`, twenty trillion rand). Each chart converts such a limit into its
own currency at the exchange rate of its end date, the latest on or before it, and the message
log says which rate it used: a chart with a fixed end draws the same every time, one ending today
follows the rate. The rates are FRED's from 1971: the Canadian dollar and the pound daily, the
euro from 1999, and before it the Deutsche mark at its fixed 1.95583 per euro; but another euro nation's
own amounts before 1999 go by the currency it had then, and the European Union's by the ECU. Before 1971 they
are older rates built into the program: the pound against the U.S. dollar monthly from 1791 (the
Bank of England's millennium dataset); the Canadian dollar from 1858, at its gold par with the
pound to 1912, then each year's average to 1962 (*Historical Statistics of Canada*), then monthly
through the pound; the mark from June 1948, at its official parities to 1962, then monthly
through the pound. The złoty, the koruna, the forint and the leu are the ECB's daily rates from 1999, each over its rate in U.S. dollars,
and before them the IMF's monthly means. A limit whose currency has no rate yet at its chart's end date is left to the
axis, with a warning.

A master currency (`--master:USD`, at least `--mas`; in the window and on the page "Use USD as the
master currency" in each country's panel, one ticked at most) draws every chart's amounts in that
currency while a chart in it is drawn with another: each other chart converts its debt, GDP and
interest at the same rates, one rate for the whole chart, that of its end date, so its curves keep
their shape and place and only the axis, its label (which gives the rate), the end labels, the
hover read-out and Export chart's data change. A chart in U.S. dollars that are not its own writes
them US$. Top and Bottom keep the currency they are set in and are converted for drawing; a zoom on
a converted chart writes its limits with the master's code. The box is greyed with one country
ticked, under % of GDP and with no amount drawn; a chart before its currency's first rate against
the master stays in its own, with a warning.

## Setting up

Python 3.12 or later, then:

```
python -m pip install -r requirements.txt
```

## A few options

| | |
|---|---|
| `-c`, `-u`, `--nations:gb,de,fr,pt,it,es,nl,jp,au,fi,ie,dk,no,kr,in,cn,mx,za,br,ch,se,nz,is,pl,cz,hu,ro,eu` | Canada or the United States only (Canada, the U.S. and the UK by default); the United Kingdom, Germany, France, Portugal, Italy, Spain, the Netherlands, Japan, Australia, Finland, Ireland, Denmark, Norway, South Korea, India, China, Mexico, South Africa, Brazil, Switzerland, Sweden, New Zealand, Iceland, Poland, Czechia, Hungary, Romania and the European Union are named only by their codes, `--nations:gb`, `--nations:de`, `--nations:fr`, `--nations:pt`, `--nations:it`, `--nations:es`, `--nations:nl`, `--nations:jp`, `--nations:au`, `--nations:fi`, `--nations:ie`, `--nations:dk`, `--nations:no`, `--nations:kr`, `--nations:in`, `--nations:cn`, `--nations:mx`, `--nations:za`, `--nations:br`, `--nations:ch`, `--nations:se`, `--nations:nz`, `--nations:is`, `--nations:pl`, `--nations:cz`, `--nations:hu`, `--nations:ro`, `--nations:eu` or with others `--nations:ca,us,gb,de,fr,pt,it,es,nl,jp,au,fi,ie,dk,no,kr,in,cn,mx,za,br,ch,se,nz,is,pl,cz,hu,ro,eu` (`-c` and `-u` may join them) |
| `--compare`, `--compare:debt` | a chart of its own after the nations', under the tab Compare: one measure, a curve for each nation ticked in its own colour (at least `--com`; a prototype). The measure, one at a time: a yield term (`10y`, the default; `2y`, `r10` …), `policy`, `inflation`, `debt`, `market` (the debt at market value), `gap` (its market value over its face value, in %), `gdp`, `interest`, `listed` (the listed companies' value), `population`, `density` (persons per km² of land) or `fx`, among others; each nation's curve as its own chart draws it, a nation without the term left off with a note. The amounts are the aggregate (general government) figures, as % of GDP under `--compare-r` (or `-r`, while the nations' charts draw an amount), else in the master currency or the U.S. dollar, converted at the End's rate (at each date's under `--no-end-rates`); `--compare-p` and `--compare-c` (or `-p` and `--constant`, likewise) measure them. A nation's own choices (its panel, its limits) do not reach this chart, and a zoom on it moves the dates alone |
| `--base`, `--base:gb` | the comparison drawn against one nation (at least `--bas`; the U.S. by default, else by its code as `--nations` takes it), flat at 0 whether ticked or not, each other nation's curve its difference from it: in percentage points for a measure in percent (a yield, the policy rate, inflation, a share of GDP under `-r`), else the percentage above or below it; `--no-base` draws the comparison without one |
| `-r`, `-p` | debt and interest as % of GDP, or GDP, debt and interest per person, once they are drawn (`-r --debt --interest`): the factory settings draw none of them, so alone `-r` and `-p` change nothing |
| `--listed` | the market value of each nation's listed companies, beside its debt and GDP (at least `--lis`): those resident in it, by its national accounts, by the quarter (the European Union's by the year); for Australia, South Korea, India, China, South Africa, Brazil, Switzerland and New Zealand those on its exchanges, by the year; none for Iceland; the U.S.' from 1945, without the shares of funds; carried on to today by the nation's share prices; with `-r` as % of GDP; `--compare:listed` compares it |
| `--own-revenue` | debt and interest as % of the revenue, over the same twelve months, of the government that owes them (at least `--own`): each level ticked by its own government's, the total by all levels' together; GDP and the balance of payments are not drawn; not with `-r`, `-p` or `--constant`; `--compare-o` for the comparison alone. An example: `--nations:ca,us --own --debt:fpmn` |
| `--constant:own` | the United States' debt and interest at the prices of what each level of government buys, in place of consumer prices (turns `--constant` on): federal, state and local, and all government's for the totals, the Bureau of Economic Analysis' indexes, by the quarter from 1947 and by the year from 1929; GDP, the other nations and the comparison stay at consumer prices. An example: `--nations:us --debt:fn --constant:own` |
| `--constant` | GDP, debt and interest at constant prices (at least `--con`): each amount divided by its nation's consumer price index on its date, at the index of the last month on or before the End (Statistics Canada's from 1914, FRED's CPIAUCNS from 1913, the Bank of England's spliced index then the ONS's D7BT from 1988 for the UK, West Germany's indexes from 1948 then the Bundesbank's from 1991, the OECD's copies of France's, Portugal's, Italy's, Finland's and Ireland's national indexes from 1955, Spain's from 1954-03, the Netherlands' from 1960-04, Denmark's from 1967, Norway's and Sweden's from 1955, then Eurostat's harmonised indexes from 1996, Norway's from 2000, the IMF's for South Korea from 1951-08, for India from 1957-01 and for China from 1986-01, Mexico's from 1957-01, Banco de México's copy of its national index, South Africa's from 1922-01, the BIS's, Brazil's from 1994-12, the IMF's copy of the IPCA, Switzerland's from 1955-01, the IMF's copy of its national index, New Zealand's from 1925-Q3 by the quarter, the same, Iceland's from 1939-01, the BIS's copy, Poland's from 1989-01 and Hungary's from 1980-01, the OECD's copies, Czechia's from 1990-01 and Romania's from 1990-10, the BIS's, each then Eurostat's harmonised index from 1996, the European Union's from 1999-12, Eurostat's); with `-p`, real amounts per person; not with `-r` |
| `--debt:fnpm`, `--cdn:debt:fp` | debt and interest by level of government, for every chart or for one country's (`f` federal, `p` provincial or state, `m` municipal or local, `n` all but federal; the UK's `f` central, `m` local); in the window and on the page each country's levels are in its own panel, named for its governments |
| `--aggregate:gross,net`, `--aggregate:gross,market`, `--cn:aggregate:gross,imf`, `--mx:aggregate:gross,public`, `--za:aggregate:gross,general`, `--br:aggregate:gross,bcb` | the aggregate debt drawn: `gross`, general government gross debt (the default, which every country has; South Africa's is the national government's, Brazil's the BIS's, with every bond its central bank holds), `net`, the UK's public sector net debt excluding the public sector banks, `market`, the gross debt with its bonds at market prices, where it is published: Canada's, the U.S.' (its federal part alone), the UK's, Germany's, France's, Portugal's, Italy's, Spain's, the Netherlands', Japan's, Australia's, Finland's, Ireland's, Denmark's, Norway's, Switzerland's, Sweden's, Poland's, Czechia's and Hungary's (South Korea's only debt is at market value), `imf`, China's by the IMF's estimate, which takes in part of what local governments' financing vehicles owe (its `gross` is the official debt, from the end of 2016), `public`, Mexico's whole public sector's, Pemex, the electricity company and the development banks in it, `general`, South Africa's general government's, of every kind of liability, from 2016, `bcb`, Brazil's by its central bank's measure, the one Brazil quotes, from 2006-12, or several; a country without the one named draws its gross debt |
| `--gdp`, `--policy`, and any option naming a series | only the series named are drawn (`--gdp --policy`, the two; the factory settings with debt added, `--debt --yield --policy --inflation --mortgages`), a list or the levels naming theirs (`--yields:2,10`, `--mo:5`, `--debt:fp`); with none named, those drawn by default (the 10-year yield, the policy rate, inflation and the mortgage rates), less any switched off: the `--no-` forms name nothing (`--no-inflation`, `--no-label`) and leave the rest as they are. A line naming a series starts the window from Reset's values, not its remembered settings, and with both "Remember my" boxes unticked; an address on the page unticks them too. A line naming none starts it from the settings remembered, with the options it gives, a `--no-` form among them, laid over them |
| `--settings:NAME=VALUE,...` | the program's own rules changed (at least `--set`), as `--settings:size=1600x1200,segment-months=120`; a text with a comma written `watermark=Draft%2C%20not%20final`; every other stays at its default, and `--settings:none` puts them all there over those remembered. The names, defaults and bounds are on the Settings help page; one out of bounds is refused |
| `--rem`, `--no-rem` | both "Remember my" boxes (settings, other choices) ticked or unticked at the start of the window or a visit, whatever they were left as, in no line or link written (at least `--rem`; `--re` is `-r`); with `--save` or `--no-gui`, `--rem` writes the run's choices to the settings the window remembers |
| `--yields:2,10`, `--no-yields:10` | the yield terms drawn (the 10-year alone by default, which every nation has but Iceland, whose real 10-year stands in for it; Canada also 1m, 6m, 1, 3 and 7 years, from 2001; the U.S. also 1m, 6m, 1, 7 and 20 years; the UK every one but 6m: 1 to 30 years worked out from the Bank of England's curve, daily from 1979 (the 20-year from 1992-02, the 30-year from 2016), the 10-year from 1935 and the 20-year from 1963 monthly before them, 3m Treasury bills' from 1975 and overnight index swaps' from 2009, 1m the swaps'; Germany 1, 2, 5, 7, 10, 20 and 30; France 1, 2, 3, 5, 7, 10, 20 and 30, the Banque de France's daily yields from 2004 (the 30-year from 2006), the 10-year the OECD's monthly average from 1960 before them; Portugal 2, 3, 5, 7 and 10, the Banco de Portugal's daily yields from 1993, Spain 3, 5 and 10, the Banco de España's daily yields from 1987 (the 5-year from 1988, the 10-year from 1991-11), the 10-year the OECD's monthly average from 1980 before them; Italy the OECD's monthly average from 1980, Eurostat's convergence-criterion yield before 1991-03, the Netherlands the OECD's from 1959; Japan 1, 2, 3, 5, 7, 10, 20 and 30, the Ministry of Finance's daily yields, from 1974, the 10-year from 1986, the 30-year from 1999; Australia 2, 3, 5 and 10, the Reserve Bank's daily yields from 1995, each month's last business day before, the 10-year from 1969; Finland Eurostat's convergence-criterion yield, a monthly average from 1987-11; Ireland the OECD's from 1970-12; Denmark Eurostat's from 1983-06; Norway the OECD's from 1985-01; South Korea the OECD's from 2000-10; India 1, 2, 3, 5, 7, 10, 20 and 30, the Reserve Bank of India's month-end yields from 1996 with gaps, its 10-year from 2005 a monthly average, the IMF's and from 2011-12 the OECD's; China 3m, 6m, 1, 2, 3, 5, 7, 10 and 30, its Ministry of Finance's daily yields from 2006-03; Mexico 1m, 3m, 6m, 1, 2, 3, 5, 10, 20 and 30, daily from 2003-05 (the 2-year from 2022-10), from 3 years on worked out from the prices Banco de México publishes, and before them the auctions' monthly means, the 3-month from 1978; South Africa 3m, the IMF's 91-day bill, and 10, the OECD's rate on bonds of 10 years and over, both by the month from 1957; Brazil 1, 2, 5 and 10, its Treasury's daily rates for small investors, from 2004-12-31, the 10-year from 2007-01-17; Switzerland 1, 2, 3, 5, 7, 10, 20 and 30, the Swiss National Bank's daily yields from 1988, published a month at a time but for the 10-year, the OECD's by the month from 1955 before them; Sweden 1m, 3m, 6m, 2, 5, 7 and 10, the Riksbank's daily yields, the bills from 1983, the bonds from 1985 (5 years) and 1987; New Zealand 3m, the IMF's Treasury bill, from 1978, and 10, the OECD's, from 1970, both by the month; Iceland 5, the OECD's "2 to 9-Year" by the month from 1993-11 to 2022-08, when it stopped; Poland and Czechia 10 alone, Eurostat's convergence-criterion yield by the month, from 2001-01 and 2000-04; Hungary 3m, 6m, 1, 3, 5, 10 and 20, its debt management agency's daily yields from 2002-01-03, the 20-year from 2020-05-20, and before 2002 those at each month's end, from 1997-02, the 10-year from 1999-01; Romania 6m, 1, 3, 5 and 10, daily from 2011-01-10, each the midpoint the program works out from the bid and the ask of the fixing of the National Bank of Romania and LSEG, the 10-year Eurostat's by the month from 2005-04 before it); the market's real yields `r5` to `r30` where they trade (the U.S. and the UK all five, Germany r5, r7 and r10, Canada r30, Mexico r10, r20 and r30, Brazil r5, r10, r20 and r30, Iceland r10, the IMF's by the month from 1992), and where none trades the nominal yield less the central bank's inflation target, `t5` to `t30` (Canada t5, t7 and t10, Germany t20 and t30, France, Japan and India all five, Portugal t5, t7 and t10, Spain and Australia t5 and t10, Italy, the Netherlands, Finland, Ireland and South Africa t10, Mexico t5, Sweden t5, t7 and t10, New Zealand t10, Iceland t5, Poland and Czechia t10, Hungary t5, t10 and t20, Romania t5 and t10, the European Union t10, less the ECB's target for the euro area), from each bank's first target (Denmark, China and Switzerland none, their central banks setting no target; Brazil none, its 5- and 10-year having real yields; Norway t10 from 2001-03-29, South Korea t10 from its yield's first month, India's from 2016-08-05); and each nominal yield of 5 to 30 years less the inflation of the years that followed it, `i5` to `i30`, every nation's, the years still to come taken at the target, Hungary's from 2028 at the 2.5 % its central bank has set for then (China, with none, ends with the last term that is over, and has no `i30`), from the start of its price index; or those dropped; a chart that has none of the terms named draws no yield, with a warning (`-c --yields:20`) |
| `--fx`, `--fx:real` | the exchange rates of the other nations named against each chart's currency, each as quoted, on a log axis of their own; `--fx:real` each adjusted for the consumer prices of both its currencies, worked out by the program to end at the rate quoted (the euro's prices Eurostat's index of the euro area, Germany's before 1999); `--compare:fx` and `--compare:rfx` compare them, each at 100 on its first date |
| `--nations:ca,us --commodities:gold,silver` | gold and silver (or `--nations:ca,us,xau,xag`): a chart each of its price per troy ounce in each currency of the nations named, from 1792; `--treat-as-currency` puts each on the other's chart too and, with `--compare:fx`, among the exchange rates compared; `--xau:top:5000` its own axis, `--master:XAU` every amount in ounces of it, `--compare:fx --base:gold` the currencies compared against it. Prices: CNBC (the moment), Frankfurter and the Bank of England (daily), the World Bank (monthly), the legal price and the U.S. Geological Survey before |
| `--commodities:platinum,palladium` | the same for two metals more (`xpt`, `xpd`): by the day from 2008-07 (Frankfurter), by the month before it, platinum from 1960 (the World Bank) and palladium from 1992 (the IMF); `--xpt:top:2000`, `--master:XPT`, `--compare:fx --base:palladium` as for gold |
| `--commodities:wti,brent,gasoline,diesel,henryhub` | the same for energy, each in the unit it is quoted in: WTI (from 1946, by the month to 1983-03) and Brent (1987) crude oil per barrel, New York Harbor gasoline (1986) and diesel (2006) per U.S. gallon, Henry Hub natural gas (1989, by the month to 1996, and the U.S. wellhead price before it from 1922, by the year to 1959, over 1.03) per MMBtu; the U.S. Energy Information Administration's daily spot prices, from FRED, and older ones from FRED, the EIA and the World Bank, WTI's one price below zero (2020-04-20) left out; `--wti:top:150`, `--master:WTI`, `--compare:fx --base:brent` as for gold |
| `--commodities:copper,aluminium,nickel,zinc,lead,tin,ironore,coal,wheat,rice,soybeans,maize,coffee,cocoa,sugar,cotton,beef,europegas,japanlng` | the same by the month, the World Bank's averages from 1960 (coal's from 1970, Japan's gas from 1977; CC BY 4.0): copper, aluminium, nickel, zinc, lead, tin, iron ore, Australian coal, U.S. hard red winter wheat, Thai rice, U.S. soybeans and maize (or `corn`) per tonne, arabica coffee, cocoa, sugar, cotton and beef per kilogram, natural gas in Europe and Japan's liquefied natural gas per MMBtu, each in another currency at the month's average exchange rate; `--wht:top:500`, `--master:WHT`, `--compare:fx --base:copper` as for gold |
| `--commodities:wcs,aeco` | the same by the month, the Government of Alberta's figures: Western Canadian Select, heavy crude oil, per barrel from 2005, and natural gas at AECO (AB-NIT) per MMBtu from 2011, the average price of all Alberta's gas before it from 1994 (23 months worked out from the province's reference price) and its average market price from 1988; `--wcs:top:120`, `--master:WCS`, `--compare:fx --base:aeco` as for gold |
| `--commodities:gold,copper,wti --compare:commodities` | the prices of the commodities named on one chart (at least `--com:comm`), each at 100 on the first date in the window they all have, in the base nation's currency, else the master's, else U.S. dollars, or in a commodity (`--base:gold`); `--compare:rcommodities` each over the currency's consumer prices |
| `--nations:ca,us --equities:ca,us,ea` | the share prices of these nations by the month (at least `--eq`; codes as `--nations` takes them, `ea` the euro area's): a chart each of the OECD's index, in its own currency and in each other currency of the nations named, every line at 100 on the first month in the window they all have; most from the 1950s and 1960s, no dividends in them; Brazil's before 1993, India's before 1973-04 and one month of South Africa's left out, being wrong at the source; `--eqca:top:500` its own axis, `--fx:real` adjusted for inflation, `--master:USD` in that currency alone; `--compare:shares` and `--compare:rshares` compare them |
| `--nations:ca,us --companies:nvda,apple` | the market values of these companies by the quarter (at least `--compan`; by their shares' symbols or names: the sixteen largest whose figures are filed in the U.S., SpaceX, Anthropic, Saudi Aramco from 2019, Samsung from 1997, SK hynix and Tencent from 2004): a chart each in U.S. dollars and in each other currency of the nations named, from the end of 1993 or the listing; worked out by the program, a share's price at the quarter's end times all the shares; before a listing an estimate, dashed; `--nvda:top:10t` its own axis, `--treat-companies` puts each on the other's chart too, `--master:NVDA` every amount in Nvidias; `--compare:companies` and `--compare:rcompanies` compare them |
| `--companies:nvda --share-price --earnings --revenue` | on each company's chart also the price of one share at each quarter's end, and what it earned (diluted) and took in over the twelve months to the end of each of the company's quarters, in the shares of today and in U.S. dollars or the master's currency (at least `--shar`, `--earn`, `--reve`); `--no-market-value` (at least `--no-mark`) leaves the market value out |
| `--policy`, `--mortgages`, `--spreads` | policy rates and mortgage rates, drawn by default, and yield spreads, when named; the mortgage rates (`--mo:30,15`; one band for each nation by default, the one most taken: Canada's 5-year, the U.S. 30-year, the UK's `2f`, Germany's and the Netherlands' `5-10`, France's, Italy's and Denmark's `over10`, Ireland's, Poland's, Czechia's, Hungary's and Romania's `1-5`, Portugal's, Spain's, Finland's, Norway's and Sweden's `var`, India's `new`, the banks' new housing loans from 2020-04, Brazil's `new`, every new housing loan from 2011-03, Switzerland's `10f`, the mean of the rates its banks publish, from 2007-12, Mexico's `15`, the mean of the rates offered on 15-year loans, from 2004-12, South Africa's `prime`, its banks' prime lending rate, which is no mortgage rate, from 1957, none for Japan, Australia, South Korea, China, New Zealand, Iceland and the European Union; `prime`, each country's banks' prime rate, Canada's, the U.S.' and South Africa's; Switzerland's `2f`, `3f`, `5f`, `10f` and, from 1980, `var`; the UK's `2f`, `3f`, `5f`, `svr`, the standard variable rate, quoted from 1995 and before that the Bank of England's millennium dataset from 1939, and `tracker`; Germany's, France's, Portugal's, Italy's, Spain's, the Netherlands', Finland's, Ireland's and Denmark's fixation bands `1-5`, `5-10`, `over10`, France's from 2000, Portugal's from 2003, Italy's from 2003 (over 10 years from 2000), Spain's and the Netherlands' from 2000 (over 10 years from 2003), Finland's from 2000 (over 5 years from 2003), Ireland's `1-5` from 2000 to 2002 and from 2017-07, `5-10` from 2017-07, none over 10, Denmark's all from 2003, and their variable rate `var` from 2000, Denmark's from 2003; Czechia's four from 2006 and Hungary's from 2010, Poland's `var` from 2005 and `1-5` from 2021-05, Romania's two from 2007; Norway's own, Statistics Norway's from 2013-12: `1-3`, `3-5`, `over5` and its floating rate `var`), the yield spreads `--sp:10-2`; all on the yield axis |
| `--policy:target,market` | the policy rate: `target`, each central bank's official rate (the default: the fed funds target, its range from 2008 drawn as a band, in the legend too, the monthly average before September 1982; Canada's Bank Rate, then its overnight target from 1996; the UK's Bank Rate; Germany's: the Bundesbank's discount rate from 1948, on the days it changed, then the ECB's main refinancing rate from 1999; France's and the other euro nations': the ECB's from 1999 alone; Denmark's: its central bank's discount rate from 1987, then its rate on certificates of deposit from 1992-04; Norway's: Norges Bank's credit facility rate from 1986, then its sight deposit rate from 1993-06, the BIS's; South Korea's: the Bank of Korea's base rate from 1999-05, the BIS's; India's: the Reserve Bank's Bank Rate from 1946, then its repo rate from 2001-04, the BIS's and then the Bank's own by the week, drawn to the last week published; China's box is "lending rate": the rate on banks' one-year loans from 1996, the BIS's, not its central bank's own, which no program may read; Mexico's: Banco de México's target from 2008-01; South Africa's: its Reserve Bank's Bank Rate from 1983-12, then its repo rate from 1998-03, set at auctions to 1999-11, the BIS's; Brazil's: its central bank's target for the Selic rate from 1999-03; Switzerland's: the Swiss National Bank's discount rate from 1946, the middle of its target range from 2000, the BIS's, then its policy rate from 2019-06; Sweden's: the Riksbank's discount rate from 1907, its marginal rate from 1987, 500 % for four days of 1992, and its policy rate from 1994-06; New Zealand's: the overnight cash rate, a market's, from 1985, 265 % at its highest, then the Official Cash Rate from 1999-03, the BIS's; Iceland's: its Central Bank's from 1998-03, four instruments in turn, the BIS's; Poland's: its central bank's Lombard rate from 1993-01, then its reference rate from 1998-02; Czechia's from 1995-12, 39 % at its highest in 1997; Hungary's from 1987; Romania's from 2003-01, the BIS's all four; the European Union's: the ECB's from 1999, named as the euro area's, 21 of its 27 members'), and `market`, the overnight market's rate around it (the effective fed funds rate, CORRA, SONIA, EONIA then €STR, Denmark's DESTR, South Korea's and India's call rates by the month, Mexico's TIIE, the rate between banks from 1998-11 before it, South Africa's money market rate by the month from 1976-04, the IMF's, Brazil's Selic from 1995, Sweden's SWESTR from 2021-09, New Zealand's money market rate by the month from 1999-03, the IMF's, Iceland's overnight rate between banks by the month from 1998-06, the OECD's, Poland's POLONIA from 2005-01, Czechia's CZEONIA and Hungary's HUFONIA from 2002-01, and Romania's rate of deals between banks from 2005-01, by the day, each with Eurostat's months before it, from 1995, 1993, 1993 and 1999-02; none for Norway, China and Switzerland), named "Overnight Rate (CORRA)" and the like in the legend and "market (CORRA)" on its box; the legend names the parts of a joined line that the chart shows |
| `--cpi[:sa]` | each nation's consumer price index on a log axis of its own, in index points (at least `--cp`; `--cpi:sa` the index seasonally adjusted, where published): outside the right axis when debt, GDP or interest is drawn, the same under `-r`, `-p` and `--constant`; fitted by `--reg`; FRED's CPIAUCNS from 1913 (CPIAUCSL from 1947), Statistics Canada's index from 1914 (18-10-0006 from 1992), the Bank of England's spliced index then the ONS's D7BT from 1988 for the UK (no adjusted index), West Germany's indexes from 1948 then the Bundesbank's from 1991 (adjusted from 1991), the OECD's copies of France's, Portugal's, Italy's, Finland's and Ireland's national indexes from 1955, Spain's from 1954-03, the Netherlands' from 1960-04, Denmark's from 1967, Norway's and Sweden's from 1955, then Eurostat's harmonised indexes from 1996, Norway's from 2000, and the IMF's for South Korea from 1951-08, for India from 1957-01 and for China from 1986-01, Mexico's national index from 1957-01, Banco de México's copy, South Africa's from 1922-01, the BIS's, Brazil's from 1994-12, Switzerland's from 1955-01 and New Zealand's from 1925-Q3, by the quarter, the IMF's, Iceland's from 1939-01, the BIS's, Poland's from 1989-01 and Hungary's from 1980-01, the OECD's copies, and Czechia's from 1990-01 and Romania's from 1990-10, the BIS's, then Eurostat's harmonised indexes from 1996, and the European Union's from 1999-12, Eurostat's (no adjusted index) |
| `--population` | each nation's population in persons on the same log axis as the price index, one of the two at a time (at least `--pop`; `--po` is the policy rate): outside the right axis when debt, GDP or interest is drawn, the same under `-r`, `-p` and `--constant`, fitted by `--reg`; the UK from 1707, Canada from 1867, the U.S. from 1947, Germany from 1950, France from 1980, Finland from 1990, Sweden from 1993, Portugal, Italy, Spain, the Netherlands, Ireland, Denmark, Norway, Poland, Czechia, Hungary and Romania from 1995, South Korea, India, China, Mexico, South Africa, Brazil, Switzerland, New Zealand and Iceland from 1960, the European Union by the quarter from 1995, the figures `-p` divides by, but for West Germany's GDP before 1960 and in 1990 and 1991, where the two cover different territories |
| `--stocks` | each nation's share-price index on its own chart (at least `--sto`; the line `--equities` draws on a chart of its own: the OECD's, by the month, at 100 on its first month in the window), on a log axis of its own, outside the right axis when debt, GDP, interest, `--listed` or `--payments` is drawn; the euro area's on the European Union's chart; in the master's currency with `--master`, over consumer prices with `--constant`, the same under `-r` and `-p`; fitted by `--reg` |
| `--inflation` | each nation's 12-month rise in consumer prices on the yield axis, dotted, drawn by default (at least `--inf`): the U.S. from 1914 (FRED's CPIAUCNS), Canada from 1915 (Statistics Canada's index), the UK from 1915 (the Bank of England's spliced index, the ONS's own rate from 1989), Germany from 1949 (the Federal Statistical Office's West German indexes, then the Bundesbank's copy of its index for all of Germany), France, Portugal, Italy, Finland and Ireland from 1956, Spain from 1955-03, the Netherlands from 1961-04, Denmark from 1968, Norway and Sweden from 1956 (the OECD's copy of each one's national index, then Eurostat's harmonised index from 1997), Japan from 1956-01, South Korea from 1952-08, India from 1958 and China from 1987 (the IMF's index), Mexico from 1958 (its national index), South Africa from 1923 (its headline index, the BIS's), Brazil from 1995-12 (the IPCA, the IMF's copy), Switzerland from 1956-01 and New Zealand from 1926-Q3, by the quarter (their national indexes, the IMF's copies), Iceland from 1940-01 (its national index, the BIS's copy), Poland from 1990-01 and Hungary from 1981-01 (their national indexes, the OECD's copies), Czechia from 1991-01 and Romania from 1991-10 (the BIS's), all four Eurostat's harmonised index from 1997, the European Union from 2000-12 (the harmonised index), Australia from 1949-07 (the ABS's quarterly index, its monthly index from 2024-04); its end label to one decimal |
| `--prime:0.5`, `--cdn:prime:-0.25` | the prime rate drawn plus a margin in points (negative allowed), as a variable mortgage priced from it; shown in the legend ("Prime Rate + 0.50") |
| `--tracker:2`, `--uk:tracker:1.25` | the UK's tracker mortgage (the UK's mortgage term `tracker`, which this turns on): Bank Rate plus a margin in points, 1.75 unless given, from 1997, when the Bank of England first quoted a tracker rate; shown in the legend ("Tracker Mortgage (Bank Rate + 1.75)") |
| `--top:20t`, `--bottom:USD500b` | the right axis's limits (k, m, b, t; billions unsuffixed), in each chart's own currency or in the one named, converted at the rate of the chart's end date; with `-r` a percentage of GDP (`--top:150%`), with `--own-revenue` one of revenue (`--top:500%`) |
| `--master:USD` | every chart's amounts in that currency (`CAD`, `USD`, `GBP`, `EUR`, `JPY`, `AUD`, `DKK`, `NOK`, `KRW`, `INR`, `CNY`, `MXN`, `ZAR`, `BRL`, `CHF`, `SEK`, `NZD`, `ISK`, `PLN`, `CZK`, `HUF`, `RON`, or `C$`, `US$`, `£`, `€`, `¥`, `A$`, `DKr`, `NKr`, `₩`, `₹`, `CN¥`, `MX$`, `R`, `R$`, `SKr`, `NZ$`, `IKr`, `zł`, `Kč`, `Ft`, `lei`), converted at the rate of each chart's end date, while a chart in it is drawn with another; not under `-r` (at least `--mas`, since `--ma` is shared with `--max`) |
| `--no-end-rates` | each amount in another currency (`--master`, the comparison's) converted at its own date's exchange rate, not all of them at the end date's (at least `--no-end-r`); at constant prices, at its month's average |
| `--ttm` | every curve drawn as its change over the twelve months to each date, on every chart: in percentage points for a rate or a share of GDP, in the currency for the balance of payments, in per cent for the rest; the axis limits and `--reg` are set aside |
| `--us:max:8`, `--cdn:yields:2,10` | a value for one country's chart only (its code in front: `ca`, `cdn` or `can`, `us` or `usa`, `gb`, `uk` or `gbr`, `ger` or `deu`, `fr` or `fra`; Germany's `de` names it only in `--nations`, since `--de` is `--debt`); a country's own list may be `none` (`--cdn:yields:none`); in the window and on the page each country's terms, levels of government and axis limits (and the UK's aggregate debts) have their own panel, as many to a row as fit |
| `-l`, `--no-label` | each line's last value at its end, on by default (to three decimals where the third is not 0, as quotes and gilt yields are; a spread to a tenth of a point) |
| `--reg`, `--reg:1` | each right-axis curve fitted by straight pieces, labelled with its growth in %/yr (a piece of a month or less with its own rise in %); each piece within 0.3 % of the axis height of the curve, or more on a curve that swings, as an exchange rate does (or the percentage given, for every curve), loosened where monthly figures would otherwise cut a curve into pieces of a few months (the message log says where) |
| `-s:1990`, `-e:2020`, `--start:auto` | the date window: without `-s` it starts on 2026-01-01 (`FACTORY_START` in `ratesplot/config.py`) while that is no more than 24 months back, then on 1 January of last year, and moves back with an End given alone; `--start:auto` (Start written `auto` in the window and on the page) starts it in 2000, or where the chosen curves all have data if later (the year is `DEFAULT_START_FLOOR`), as a blank Start did before version 9.50; no date before 1600-01-01, the earliest a chart shows |
| `--no-cur` | without the latest daily and intraday values |
| `--no-projections` | without the projection of each right-axis curve to today; it has its own switch (`--pro`), and `--no-cur` leaves it on |
| `--save:rates.png` | the charts written to files and no window opened, the format by the extension: `.png`, `.jpg`, `.pdf` or `.svg`, or the data as `.csv` or `.tsv`, a file for each chart (`rates_ca.png` …); `.xlsx`, one workbook with a sheet for each chart (at least `--sa`, since `--s:` is the start) |
| `--no-hover` | without the read-out by the pointer resting on a line (at least `--no-ho`, since `--h` is `--help`) |
| `--about-file:rates_us.png` | what a saved picture, PDF or workbook says about itself, printed, and whether a watermark is hidden in it; faint words in its pixels are shown in a picture written beside it, `rates_us_mark.png`; nothing drawn (at least `--ab`) |
| `-v`, `--version` | the version and the commit, printed; nothing drawn, unless `--save` is given too, which saves as ever |
| `--no-ver` | the data saved (`--save`, Export chart) without the version at the end of their subtitle; no control for it: a window or a page started with it keeps it until it closes, in the command line and the address it writes, and it is not remembered |
| `--au`, `--au:10` | the charts drawn again every 5 minutes (or 10, at least 5) as Refresh draws them, outside market hours only when a quote has changed; with `--save`, the files written again until Ctrl-C |

Each rate on the yield axis is drawn across what it applies to: a central bank's rate or a prime
rate holds until it changes, so it runs on to the chart's end; an average, a survey or a market's
overnight rate covers only its own day, week or month, so a missing stretch is a gap and the
line stops where its last period does. Intraday yield quotes (from CNBC's quote feed) and the
projection of each curve to today are provisional, and drawn as such. The subtitle gives the quotes' time in each market's own zone
(Toronto's, New York's, London's, Frankfurt's).

## Layout

`ratesplot/` is the program (its `__init__.py` has the module map); `tools/` holds the checks
used when it is changed (`regress_charts.py`, `verify_cli.py`, `verify_web.py`, `verify_gui.py`, the
window driven from a script, its charts against the command line's and its controls' behaviour, `check_sources.py`,
`check_drawn_values.py`, every curve on the yield axis against its sources, `check_reg_labels.py`,
what the regression segments' labels cover, `check_regression.py`, how the pieces cover a curve,
`check_legend_fallback.py`, the legend where no shape fits, `check_export.py`, the data Export chart writes
against the lines drawn and a file at each of the saved files' settings, read back, `check_refresh.py`, the automatic refresh's rules and the files `--save`
writes again, `check_last_good.py`, the charts drawn from the
last good copies with every source cut off, `check_requests.py`, which failed requests are
asked again and when a source is asked nothing more, against a server on the same machine,
`check_monitors.py`, a window kept on its monitor, `check_help.py`, the help beside each control: its texts, its topics' files, and a reason given
exactly where a control is greyed, and
`check_baked.py`, the built-in history's files and how a drawing joins them to what it asks for;
`check_ecb.py`, how the ECB is asked and what the daily job does when it does not answer;
`check_none_drawn.py`, which charts warn of a curve they do not draw; `check_log_names.py`, every download a
drawing makes named in the message log;
`check_settings.py`, the settings: that every number of the program is listed, and a chart at each one's least and most;
`run_checks.py`, all of them side by side in one bounded pool;
`temp_folders.py`, which the checks that make folders in Temp use, removing them as they end,
and `check_temp_folders.py`, its check)
and the bake of the historical data (`bake_archives.py`), which also writes `ratesplot/data/`:
the live sources' history, one file per series (`bake_archives.py --only boe`, `--only boc`,
`--only fred`, `--only ecb`, `--only eurostat`, `--only ons`, `--only bbk`, `--only statcan`, and Poland's, Czechia's, Hungary's and
Romania's own offices' `--only nbp`, `--only cnb`, `--only akk`, `--only mnb`, `--only bnr`), re-baked by running it again or by the daily job
(`rebake.py`); nothing else writes there. `docs/help/` holds the longer help texts, one Markdown
file per topic an option names.

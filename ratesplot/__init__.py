"""ratesplot: Canadian/U.S./UK/German bond yields vs public debt, GDP and interest charts.

Package layout
--------------
config            constants, per-country metadata, HTTP session, PlotConfig; the
                  nations (Nation, NATIONS) and the choices each may have its own of
settings          the program's own rules (batch 55): those that may be changed, with their
                  bounds, those shown and fixed, those left out; --settings' text. Read by
                  config, and by every drawing module through PlotConfig.setting; it imports
                  none of them as it loads
gui_settings, web_settings  its window, and its page
saved_files       the files a chart is saved as (batch 55), for the window, the page and the
                  command line alike: a picture by the saved files' settings (its packing, dots,
                  page, ground), the data as export writes them
watermark         words on a saved picture, under the curves, or hidden in dots a little less
                  blue than the ground, and those found again
file_properties   what a saved file says about itself: one list, written as XMP and as each
                  format's own fields, and read again
pdf_files         a PDF's properties, page and hidden words, added to its end, and a PDF of a
                  picture alone; no library for it
file_reader       --about-file and the window's "What does a file hold?"
frames            small DataFrame helpers shared by the layers below
http              GET helpers (a failed request asked once more only if dropped or 5xx; a
                  source that does not answer asked nothing more in the drawing), FRED CSV
                  reader, BoC CSV parser, session download cache, the message log's line for
                  each real download and one warning per source that fails, "NOT DRAWN",
                  one request at a time per host
console           printed output routed by thread (the message log; the trial pass discarded)
axes              y-axis configuration, limit padding, currency and percent formatters
legend            legend auto-placement, title/subtitle/layout finishing
occupancy         every drawn line sampled into a grid of the axes, for finding free room
endlabels         -l: each line's last value at its end; widens the date axis to fit
regression        --reg: the right-axis curves fitted by straight pieces on their log
                  axis, each labelled with its growth in %/yr
joins             a nation's sources joined into one series (baked history to live
                  tables), and the series laid on the chart's dates
cdn_data          Bank of Canada / Statistics Canada fetch, splice and align; both
                  sources' series read through their bake and recent part
                  (boc_valet_series, also for rates; statcan_table)
cdn_archive_data  baked historical CDN rows: debt, GDP, interest, population, yield
                  stand-ins, the balance of payments before 1981 (rewritten by
                  tools/bake_archives.py)
cdn_hist_yields   transcribed Bank of Canada historical yield tables (1919-2000)
bake              the bake of the historical data (run by tools/bake_archives.py), and of
                  the live sources' history into data/
baked             the live sources' history as data files (data/SOURCE/CODE.csv, batch
                  19.2): their form, their reading, and each joined to the recent part a
                  drawing asks for (the Bank of England's database, the Bank of
                  Canada's Valet, FRED, the ECB's Data Portal, Eurostat, the ONS, the
                  Bundesbank, Statistics Canada); nothing asked for a chart that
                  ends more than a year before the recent part
us_data           FRED fetch for U.S. yields and macro series; every FRED series read
                  through its bake and recent part (fred_series, also for rates and cdn_data)
latest            --cur: newer values than the regular series (Treasury daily yields and
                  debt, intraday quotes)
us_archive_data   baked Census counts of U.S. state and local debt apart
                  (rewritten by tools/bake_archives.py)
uk_data           Bank of England database / ONS fetch for the UK's yields and macro
                  series (batch 3); both sources' series read through their bake and
                  recent part (iadb_series, also for rates; ons_series)
de_data           Bundesbank / ECB / Eurostat fetch for Germany's yields and macro
                  series (batch 4); the Bundesbank's, the ECB's and Eurostat's series
                  read through their bake and recent part (bundesbank_series;
                  ecb_series, also for rates; eurostat_series)
euro_data         the euro area's nations after Germany (batch 14.3): France, Portugal,
                  Italy, Spain, the Netherlands, Finland and Ireland, and Denmark,
                  Norway, Sweden, Poland, Czechia, Hungary, Romania and the European Union as one
                  beside them, on Germany's code paths, each one's code in the
                  same queries
                  (EuroNation, EURO_NATIONS, EUROSTAT_NATIONS)
dk_data           Statistics Denmark's fetch for Denmark's policy and overnight rates
                  (batch 14.3); the rest of its chart is euro_data's
metals            gold's, silver's, platinum's and palladium's prices, U.S. dollars per troy ounce: their sources
                  joined and stood in for, which fx reads as currencies (XAU, XAG, XPT, XPD)
commodities       every commodity's price: those four from metals, the EIA's spot prices
                  of oil, gasoline, diesel and natural gas from FRED (WTI, BRT, GSL, DSL, HHG),
                  the World Bank's monthly averages of copper, wheat, rice, soybeans, maize and gas
                  in Europe and Japan (CPR, WHT, RIC, SOY, MAZ, EUG, LNG), five metals more, iron ore, coal,
                  coffee, cocoa, sugar, cotton and beef (ALU, NKL, ZNC, LED, TIN, IRO, COA, COF, COC, SUG, CTN, BEE),
                  and Alberta's oil and gas (WCS, AEC)
alberta_data      those two's sources, the Government of Alberta's files and dashboard, asked by the bake alone (56.10)
level_groups      prices at or below zero drawn, with their neighbours, at their average (56.10)
metal_quotes      their prices of the moment (CNBC, then gold-api.com)
private_data      what may be drawn for its user alone, in the window: the password, four U.S. indexes (57.1)
companies         the largest companies' market values by the quarter, worked out from filings with the SEC, and what
                  each was worth before its listing, estimated (14.0); a share's price, earnings and revenue, in the
                  shares of today (14.1)
companies_sources how: a share's price from money managers' reports times the shares outstanding; twelve months put
                  together from the companies' own reports; asked by the bake alone
companies_releases TSMC's and ASML's quarters, from their releases, which the SEC's tables lack (14.1)
companies_abroad  Saudi Aramco, Samsung, SK hynix and Tencent: a share's price from American index funds' reports of what
                  they hold, their shares and results typed by hand from their own; read by the bake alone
gui_private       its password's boxes in the window's Settings
equities          the nations' share-price indexes, the OECD's by the month (batch 57), what is
                  left out of them, and each in another currency
listed            the value of each nation's listed companies (25.1), from its files alone, and the
                  share prices it is carried on to today by
listed_sources    where it comes from: the OECD, the Federal Reserve, the Bank of Japan, Eurostat and
                  the World Bank, asked by the bake alone
bis_data          the BIS's daily policy rates, a nation's by its key, and South Africa's
                  consumer prices (batch 14.3)
imf_data          the IMF's data service: consumer prices, government finance and balance of
                  payments of the nations read there, a series by its key (batch 14.3)
no_data           Norway's policy rate, the BIS's, and Statistics Norway's fetch for its
                  mortgage rates (batch 14.3); the rest of its chart is euro_data's
kr_data           South Korea's readers (batch 14.3): FRED's series, and the IMF's for interest,
                  the levels of government, the balance of payments and consumer prices
in_data           India's readers (batch 14.3): FRED's series, the BIS's policy rate, the IMF's
                  balance of payments and consumer prices, and the Reserve Bank of India's
                  figures from their bake alone
rbi_data          the Reserve Bank of India's pages, read by the bake alone (batch 14.3): no
                  drawing asks the Bank anything
cn_data           China's readers (batch 14.3): FRED's series, the BIS's lending rate, the IMF's GDP,
                  balance of payments and consumer prices, and from their bake alone the
                  Ministry of Finance's figures and the World Bank's central debt
mx_data           Mexico's readers (batch 14.3): Banco de México's series, a bond's yield worked out
                  from its daily price, FRED's, the IMF's, and the World Bank's debts from
                  their bake alone
za_data           South Africa's readers (batch 14.3): FRED's series, the IMF's rates, GDP, interest and
                  balance of payments, the BIS's policy rate and consumer prices, its prime
                  lending rate by the day worked out from the policy rate, and the World
                  Bank's general government debt from its bake alone
br_data           Brazil's readers (batch 14.3), from 1995 on: its Treasury's daily bond rates, its
                  central bank's rates, second debt and first months of GDP, FRED's debt and
                  population, the IMF's GDP, interest, levels, payments and prices
tesouro_data      Brazil's Treasury's file of bond rates (batch 14.3): its first bytes asked for by the
                  bake alone, a yield of each term read from it; a drawing reads the daily bake
bcb_data          the Central Bank of Brazil's series service (batch 14.3), a series by its number
ch_data           Switzerland's readers (batch 14.3): the Swiss National Bank's yields, rates and
                  balance of payments as baked, FRED's debt, population and 10-year before 1988,
                  Eurostat's GDP and interest, the IMF's prices, levels and older GDP
snb_data          the Swiss National Bank's data portal and rate feed (batch 14.3): asked by the
                  bake alone, where a new edition is out; a drawing reads the daily bake
se_data           the Riksbank's yields, policy rates and overnight rate for Sweden (batch 14.3): asked
                  by the bake alone; the rest of its chart is euro_data's
ce_data           Poland's, Czechia's, Hungary's and Romania's own offices (batch 14.3): Hungary's and
                  Romania's yields and the four overnight rates, asked by the bake alone, and their
                  policy rates, the BIS's; the rest of their charts is euro_data's
nz_data           New Zealand's readers (batch 14.3): FRED's series, the IMF's and the BIS's, prices
                  by the quarter, its government's years to 30 June
is_data           Iceland's readers (batch 14.3): Statistics Iceland's yearly debt, asked by the bake
                  alone, Eurostat's accounts, the IMF's index-linked yield, the BIS's rate and prices
banxico_data      Banco de México's data service (batch 14.3): asked with the user's own token, a
                  chart's series together, or the daily bake read without one
mofcn_data        China's Ministry of Finance's pages, read by the bake alone (batch 14.3): no
                  drawing asks the ministry anything
qpsd_data         the World Bank's Quarterly Public Sector Debt database, read by the bake alone
                  (batch 14.3): China's central government debt, Mexico's general
                  government's and its states', South Africa's general government's
bake_asker        how a source the bake alone may ask is asked (batch 14.3): its requests spaced,
                  counted, none after a refusal
de_archive_data   baked German history: the Bundesbank's yield on public debt
                  securities before 1972 (rewritten by tools/bake_archives.py)
uk_archive_data   baked UK history from the Bank of England's "A millennium of
                  macroeconomic data" (rewritten by tools/bake_archives.py)
rates             the yield axis's other curves, each only when chosen: policy rates,
                  mortgage rates, yield spreads
announced         policy rates as announced (batch 32): Canada's and the UK's change
                  read from the bank's own release, drawn before its series has it;
                  carried to the prime rate and the UK tracker (32.5, rates)
targets           the central banks' inflation targets, and the made-up real rates: each
                  nominal yield less the target (batch 51.4 (b)) or less later inflation
                  (51.6), made from a nation's yields after they are fetched
later_inflation   the average yearly rise in consumer prices over the years after a date,
                  those still to come at the target in force today (batch 51.6)
fx                exchange rates, for Top and Bottom given in another currency
                  (batch 18.3): FRED's from 1971, older ones baked (18.4)
real_fx           exchange rates adjusted for the consumer prices of both currencies (54.54):
                  the program's own sum, from the rates of fx and the indexes of prices
land              each nation's land area by the territory its population counts, a cited
                  table, for the population density compared (batch 54.6)
measures          the right-axis measure: dollars, % of GDP (-r) or per person (-p)
export            Export chart (batch 11.1): the data a chart shows (XLSX, CSV, TSV), each curve
                  marked as plotting draws it; the formats by the file's extension, and the
                  name a file goes under (SavedFiles)
hover             the hover read-out (batch 11.2): where each line runs on the picture
                  and what it says by the pointer, the nearest line within 3 px; its
                  timing; the plain matplotlib windows' (the window and the page read it).
                  A copy of the master shared with NG_analysis (batch 45):
                  hover.py in a folder "shared" beside this repository on Buddug;
                  changed there, not here
refresh           the automatic refresh (batch 11.3): whether each tick draws again
                  (within market hours always, outside them when a quote has
                  changed); the plain matplotlib windows' timer
plotting         line drawing, draw_country, build_figure (no pyplot), COUNTRIES, run_cdn / run_us / run_uk / run_de / run_fr / run_pt / run_it / run_es / run_nl / run_fi / run_ie / run_dk / run_no / run_kr / run_in / run_cn / run_mx / run_za / run_br / run_ch / run_se / run_nz / run_is / run_pl / run_cz / run_hu / run_ro / run_eu
compare           the comparison chart (batch 26, a prototype): one measure, a curve for
                  each nation, drawn by the nations' own drawers; CHARTS, the nations'
                  charts and it, as the front ends draw them (build_chart)
redraw            what a drawing draws again, and in what order (54.39): the chart of the tab
                  in front first, the others after it, those that would come out the same
                  kept; the window's and the page's
options           the option table, value parsers/formatters, choices <-> PlotConfig, --help text
frontend          what the window and the web page share without a GUI toolkit: starting
                  choices, remembered settings, each nation's own controls, option
                  help, PNG bytes and file names
version           the version as shown and saved, with the commit started from (batch 11.7)
monitors          a window kept on its monitor (batch 39): the monitors, the corner that
                  suits, the factor that fits; no tkinter (the window is handed in)
web_window        the page's window sized by the browser's zoom and moved by the mouse off a chart's
                  axes, and a chart opened in a window of its own (batch 59)
window_zoom       everything in the window larger or smaller, and the window moved, by the mouse off a
                  chart's axes (batch 59)
tab_rows          the window's tabs in as many rows as they need (56.4): which tab goes on which
                  row, and the widget that draws them above the notebook of the charts' pages
                  (the page's tabs, by the same rule: ``web``)
gui               the interactive window (default; --no-gui for plain matplotlib windows)
web               the web page (Streamlit; streamlit_app.py): the same charts in a browser
cli               argument parsing (driven by the options table) and main()

Dependency direction is strictly downward: cli -> gui -> {redraw, frontend, options,
plotting, http}; web -> {cli (its token matching), redraw, frontend, options,
plotting, http}; redraw -> {compare, frontend, plotting, wait, http}; cli -> {options, plotting, http}; frontend -> {options,
config}; plotting -> {axes, legend, endlabels, regression, measures, rates,
cdn_data, us_data, uk_data, de_data, joins, latest, baked} -> {frames, http} -> config;
{cdn_data, uk_data, us_data, de_data, measures} -> joins; {cdn_data, uk_data, us_data, de_data} -> baked -> {http, config};
rates -> {cdn_data, uk_data, us_data, de_data, baked, announced, prices, http}; announced -> http;
prices -> {cdn_data, uk_data, us_data, de_data, uk_archive_data} (batch 13.1); plotting -> prices (batch
13.2, --constant); {plotting, payments, prices, bake} -> euro_data -> {de_data, us_data, joins, http, config}
(batch 14.3); cdn_data -> us_data (FRED's
Canadian GDP); plotting -> fx -> {us_data, cdn_archive_data, uk_archive_data};
{plotting, compare} -> real_fx -> {prices, measures, baked, http} (54.54);
plotting, gui, web, http -> console;
{us_data, bake} -> latest -> {baked, http}; legend -> {axes, endlabels, regression, occupancy, http};
regression -> {occupancy, http} (http: a drawing left behind stops, 54.39); options -> config -> settings;
gui -> gui_settings -> settings; web -> web_settings -> settings (batch 55); {plotting, legend, options, cli,
gui, web} -> export -> {config, version}; {plotting, compare, gui, web} -> hover -> export;
{plotting, cli, gui, web} -> refresh -> {latest, http, config}; {plotting, gui} -> monitors; gui -> tab_rows -> {frontend, config};
{gui, gui_settings} -> window_zoom, which imports none; web -> web_window -> {hover, options};
{cli, gui, web} -> compare -> {plotting and what it imports, land} (batch 26). Data modules never import
plotting. Nothing imports web or gui, and cli imports gui only when the
window is opened, so --no-gui and the web page never load tkinter.
"""

# The version (batch 11.7; Terry, 2026-10-27): major.minor. The major goes up when a batch of the plan adds a new
# type of series (CPI, population and the like), batch 11 being 6; the minor goes up by one at each push of a
# build, in a commit of its own made before the push (the daily data job's commits leave it). It counts from 0 at
# the first work on batch 11: its four pushes of 2026-10-27 made 6.4. Shown with the commit the program was
# started from (version.version_text).
__version__ = "14.15"

# Web page

The line under the command line is these charts' link on the program's web page, [ratesplot.streamlit.app](https://ratesplot.streamlit.app). Opened in a browser, it draws the same charts, for anyone and with nothing to install: the chart's command line is in the link, after `?chart=`. It follows every change of the controls, as the page's own address does.

## Using it

In the window, Copy beside the link puts it on the clipboard, and Go opens it in your browser. On the web page, the copy button at the right of its box does the same, and Go beside it opens the link in a new tab: a copy of the charts that goes on by itself, the tab it came from left as it is. A copied link can be bookmarked, or sent to someone to show them the same charts.

## What it draws

The same charts, drawn from the sources as they stand when the link is opened. With End left blank it draws up to that day, so the same link opened later shows the latest data; with a date typed, the same span ([Start and End](?help=dates)). On a narrow screen the page draws a smaller chart with larger text, but the link is the controls', so it draws the full-size chart on a wider one ([Size and layout](?help=layout)).

On the web page FRED's series (most of the United States', some of the other nations') are drawn from the copy of their history that RatesPlot brings up to date each day, kept on GitHub, without asking FRED: its daily yields reach the last day FRED had then, usually the working day before ([The United States](?help=united-states)).

The factory settings' link ends `?chart=` with nothing after it. The page's address with no `?chart=` at all opens on what your browser remembers from your last visit, what is changed inside Settings and everything else, each while its box under "Remember my" was ticked ([Settings](?help=settings)), and otherwise on the factory settings (since version 9.50: Canada, the U.S. and the UK; the 10-year yield, the policy rate, inflation and one mortgage rate for each nation; the latest values labelled; from 2026-01-01). Settings remembered before 9.50 draw as they did; a link written before then draws the factory settings where it named nothing.

A link draws only the series it names, as a command line does ([Command line](?help=command-line)). One that names a series opens with both "Remember my" boxes unticked, so that someone else's chart leaves what your browser remembers as it was; reloading a chart of your own leaves the boxes as they were. `--rem` or `--no-rem` in the link ticks or unticks both, and neither is written in the link the page gives.

The data exported from the page end their subtitle with the version that wrote them; `--no-ver` in the link leaves it out ([Command line](?help=command-line)).

The same charts with the program on your own computer: [Command line](?help=command-line).

# Size and layout of the chart

## Size

The chart's width and height in pixels, from 800 to 8192 each way; 2048 by 1536 when blank, unless [Settings](?help=settings) gives another size. A chart of 8192 by 8192 takes about half a minute to draw. The web page draws no larger than 4096 each way, and less where it draws many charts at once: its server is shared by every visitor. A larger size is drawn there at the same shape, smaller, and the line under the chart says so; the command line draws it in full on your own computer. In the window and on the page the two are typed in their own boxes, and "Preserve aspect ratio" keeps their ratio as one is changed. Export chart writes a PNG of exactly this size. In the plain chart windows of `--no-gui` a blank size too large for the monitor is drawn at the size that fits; a size given is kept.

The text and the lines are scaled with the size: every font by the smaller of width ÷ 2048 and height ÷ 1536, never below half its size, with the spacing tied to the text (the legend's margins, the gaps around the titles); the lines never thinner than on the default chart. On a narrow screen (under 700 pixels wide) the page draws 800 by 800 unless a size is typed, and its text is never below 80 % of its size: at half size, with the chart shown as a phone shows it, the legend and the ticks could not be read.

## How large everything in the window is shown

This is the window's alone, and changes no chart's size in pixels. With the pointer anywhere but over a chart's axes, Ctrl and the wheel make everything in the window larger or smaller about the pointer, the window's frame with it: a tenth for each notch, from a window of 640 by 480 pixels to four times the usual size. Ctrl and 0 go back to the usual size. The chart grows with the rest: with "Fit to window" it fills its tab as before, and at "Actual size" it is shown at so many times its own pixels. How large is remembered with the window's size and place, whatever "Remember my" says. On the page the browser's own zoom does it: Ctrl and the wheel off the axes, or Ctrl with + and -, and the page scrolls sideways where the chart no longer fits.

A right or middle drag begun there moves the window, as its title bar does, which may be off the screen.

## The title and the subtitle

The title is made from what the chart draws, its phrases joined by commas and a last "&": "Canadian Benchmark Yields, Aggregate Public Debt, TTM GDP & Interest Outlays". The nation is named once, near the beginning: by its adjective (Canadian, German; US and UK), or by its short form (CDN, DEU) only where that lets a long title be drawn in larger type. A title that doesn't name the nation in its first phrase begins with its name ("Canada: Policy Rate"); a title too wide for the chart is drawn smaller until it fits.

The subtitle names the first and last dates of the data drawn, which can be narrower than Start and End ([Start and End](?help=dates)), and the time of the day's quotes where they are drawn, "intraday, provisional" ([Latest values](?help=latest-values)).

## The axes

- **Left:** the yields, spreads and rates, in percent, on a linear scale, with ticks at steps of 1, 2 or 5 times a power of ten, so that they fall on round values.
- **Right:** GDP, debt and interest, on a log scale, where equal distances are equal ratios, so steady growth draws a straight line and a doubling is the same height at any level. Ticks at the powers of ten and at round values between, written with T, B, M and K for trillions, billions, millions and thousands. Under [As % of GDP](?help=percent-of-gdp) the right axis is in percent, also on a log scale.

The limits of both: [Axis limits](?help=limits).

## The legend

The legend is placed last, once everything else is laid out, where it covers no line: in two columns, then three, then one, then the same with smaller type; at least 40 pixels from the frame and, where it can be, 200 pixels clear of every line, as near a corner as that allows, otherwise centred in the largest open space (both distances on the default chart, scaled with the text). Where no shape fits anywhere without covering a line, a place that covers no label and only a little of a line is taken as it is, since the legend is see-through (a line under it shows through its background). Failing that, room is made: if every upper [limit](?help=limits) on the chart is automatic, the top of every axis is raised by the same share of its height, just enough for the shape that needs the least; if not, and every lower limit is automatic, the bottom of every axis is lowered instead. The curves keep at least half the height, and the [regression segments](?help=regression) stay as they were fitted. Where the limits are set, or that is not enough, the legend goes where the lines under it are least busy: the fewest of the labels of [Latest value](?help=end-labels) and [Regression segments](?help=regression) under it, then the fewest reversals of direction, then the fewest changes, then the least ink. It is drawn above every curve.

The mortgage rates are listed first, then the yields from the longest term down, then the policy rate, inflation and the spreads, to echo the order of the curves on the chart, where the mortgage rates usually run highest; the right axis's curves are a group of their own.

## On the command line

`--dimensions:WxH` or `--dim:WxH` (`--dim:1600x1200`); one number is the width, with the height at three quarters of it (`--dim:1600`), and `x` and a number the height, with the width at four thirds (`--dim:x1200`).

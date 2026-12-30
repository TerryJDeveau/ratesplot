# Start and End (-s, -e)

Start and End set the span of dates the charts cover, the same for every chart shown. A date is written `YYYY-MM-DD`, or `YYYY-MM` or `YYYY` for the first day of the month or the year (`--start:2001`), with a slash allowed in place of each dash. The earliest date a chart can show is 1600-01-01, and End must be at least seven days after Start.

The subtitle under the title names the first and last dates of the data actually drawn, which can be narrower than Start and End: a curve that begins later, or ends earlier, is drawn where its data are.

## A blank Start, and auto

Left blank, Start is 2026-01-01, the factory setting, while that is no more than 24 months back; after that it is 1 January of last year, so the window is 12 to 24 months long (the first change on 2028-01-02, to 2027-01-01). With an End given and Start left blank, the window moves back with the End: 2026-01-01 if that is at least seven days before the End, else 1 January of the year before the End's.

Start written `auto` (`--start:auto`) is the automatic start, the default until version 9.50: 2000-01-01, or the first date on which every curve chosen has data, if that is later, so that no curve is cut short at the left. The program finds that date from the data at each drawing, so it follows the curves ticked, and the message log names it. A chart that ends before 2000 starts at the first date on which every curve has data.

[Settings](?help=settings) can change both dates, the one a blank Start stands for and the earliest the automatic start takes. The floor of 2000 was chosen on 2026-10-06, since Start was being set by hand each time; before then the automatic start was always the first date on which every curve had data. Settings remembered before 9.50 with Start blank open with `auto` in it, as they drew.

A curve that begins within seven days of the End, or after it, can't be whole in any span: it is left out of the choice of Start, the log says so, and it is drawn from where it begins, if at all.

## A blank End

Left blank, End is today. When a chart shown draws a policy rate whose change has been announced for a day after today (Canada's target for the overnight rate or the UK's Bank Rate, or Canada's prime rate or the UK tracker, which follow them), a blank End is that day instead, for every chart shown, so the change is drawn ([Policy rates](?help=policy-rates)). The log says so: "End 2026-10-29, the last day a rate drawn holds (a change announced)".

An End later than today can also be typed. The yields and the other published series end by today; the rates that hold until they are changed (the central banks' official rates, the prime rates, the UK tracker) are drawn on to the End; and the [projections](?help=projections) of GDP, debt and interest are carried to it.

The day's quotes are added only when the End is no more than four days before today ([Latest values](?help=latest-values)), and the projections drawn only then.

## Moving the dates

In the window and on the page alike:

- **A box dragged over a chart** zooms to it: its width sets Start and End, its height the [axis limits](?help=limits) of that chart.
- **Ctrl and the wheel over a chart** zoom the dates about the pointer (on the page a trackpad's pinch does too). The wheel alone scrolls: the page, and in the window the chart itself where it is larger than its tab.
- **Dragging with the right or middle button** moves the dates and the axes' limits, the chart following the pointer. With a mouse: on a phone a finger drag scrolls the page.
- **These two are the chart's only over its axes.** Anywhere else, the titles and figures around the axes among it, they are the window's: Ctrl and the wheel make everything in it larger or smaller, its frame with it, as a browser's zoom does ([how large everything is shown](?help=layout)), and a drag moves the window, as its title bar would.
- **On the page** Ctrl and the wheel there are the browser's own zoom, and on Windows a right drag opens the chart in a window of its own and goes on moving it (elsewhere the browser's menu comes as the button is pressed); the tab stays. In that window a right drag moves it, and the browser's zoom makes it larger or smaller with what is in it. The browser keeps such a window on its monitor until you let the page manage windows on all your displays, which a note offers to ask for (Chrome and Edge). Its title bar takes it anywhere.
- **"◀ Earlier" and "Later ▶"** move the dates by half their span, and **"Zoom out"** doubles the span about its middle, kept between 1600 and today. Each is greyed where it would do nothing: Earlier at 1600, Later at today, Zoom out at both.
- **Back** undoes one zoom, move, Unzoom or Reset; **Unzoom** returns to the dates before the first zoom or move since the last Reset. Each is greyed while it would do nothing.

The dates are shared by every chart, so a zoom on one moves them all; the axis limits are each nation's own.

## On the command line

`--start:DATE` or `-s:DATE`, and `--end:DATE` or `-e:DATE`, as in `-s:2015 -e:2026-09-01`.

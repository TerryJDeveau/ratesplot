# Settings

The program makes many choices of its own: how large a chart is drawn, how closely a regression segment follows its curve, how long a figure is carried on after its last date. Settings lists them. Those that can be changed without spoiling a chart have a box, a default and bounds; the others are shown too, in grey, with their values and why they are fixed, so that a discussion of the program's design has something to point at.

It opens from the button Settings, under Refresh: in a window of its own, or, on the web page, in place of the charts until "Back to the charts". The button says how many are changed: "Settings (2 changed)".

## Changing one

A blank box is the default, shown in grey. Type a value and press Enter or leave the box; the window draws the charts again at once, the web page when you go back to them. A value outside its bounds is refused under the box, in words, and what was in force stays. "Default" beside a box puts that rule back, "All to their defaults" every one.

A change is part of the chart, as every other choice is: it is written into the command line and the web page's address, so a link draws the same chart for anyone. "Remember my settings" keeps it for your next visit. Reset doesn't touch it, since these are the defaults Reset goes back to: with the chart's size set to 1600 by 1200, Reset gives 1600 by 1200. A line or a link that names a series starts from the program's own values unless it carries `--settings` itself.

## On the command line

`--settings:NAME=VALUE`, or at least `--set:`, with a comma between two: `--settings:segment-months=120,size=1600x1200`. The names are those in the lists below, in either case, and any leading part no other name shares will do (`segment-m=120`). `--settings:none` puts every rule back at its default over the settings remembered. A name there is none of, or a value out of bounds, is an error, and nothing is drawn.

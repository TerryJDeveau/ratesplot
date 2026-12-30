# Settings

The program makes many choices of its own: how large a chart is drawn, how closely a regression segment follows its curve, how long a figure is carried on after its last date, what a saved file is. Settings lists them. Those that can be changed without spoiling a chart have a box, a default and bounds; the others are shown too, in grey, with their values and why they are fixed, so that a discussion of the program's design has something to point at.

In the window a group stands between the two, [Private data](?help=private-data): a password there opens four share-price indexes that may not be published. It is no setting: no command line, web address or remembered setting names it, and only a hash of the password is kept.

It opens from the button Settings, under Refresh: in a window of its own, or, on the web page, in place of the charts until "Back to the charts". The button says how many are changed: "Settings (2 changed)".

## Changing one

A blank box is the default, shown in grey; where a rule is one of a few words, the box is a list of them. Type a value and press Enter or leave the box; the window draws the charts again at once, the web page when you go back to them. The settings of the saved files draw nothing: the next file saved has them. A value outside its bounds is refused under the box, in words, and what was in force stays. "Default" beside a box puts that rule back, "All to their defaults" every one.

A change is part of the chart, as every other choice is: it is written into the command line and the web page's address, so a link draws the same chart for anyone. Under the button, "Remember my: settings" keeps it for your next visit, and "other choices" keeps everything chosen outside Settings, and which of the blocks with a Select button are open. Either can be unticked by itself: what was kept of its part before is then left as it was, whatever you change meanwhile. Both are ticked at first, and then start as you left them (with "other choices" unticked, only that is kept, and the other box starts as it was kept before). Reset doesn't touch a change made here, nor the two boxes, since these figures are the defaults Reset goes back to: with the chart's size set to 1600 by 1200, Reset gives 1600 by 1200. A line or a link that names a series starts from the program's own values unless it carries `--settings` itself.

## What a saved file is

A picture saved with Export chart or `--save:FILE` is made by three groups of settings, listed below; the chart on the screen has none of it.

- **Saved pictures**: how hard a PNG is packed (as hard as can be by default: nothing is lost by it), a JPG's quality, more dots than the chart's for print, a PDF on a Letter or A4 page, or holding a picture rather than a drawing, an SVG's letters as shapes or as text, and a transparent ground.
- **Watermark**: words of your own on every picture, in one place or repeated over all of it, under the curves so that no figure is hidden; or hidden, in the file's properties, in the picture itself, or both.
- **What a saved file says about itself**: by default its title, the program and its version, the sources that ask to be named, and, with its dates, the command line that draws the chart again and the web page's link that does, for whoever hasn't the program. An author, a comment and the time are there only when you put them in, and each item can be left out. They are in the file's properties (as XMP, and as the older fields of a PNG, a JPG, a PDF and an XLSX); a CSV and a TSV have none. The program never puts in a folder, the computer's name or yours: only what you type for the author, the title, the comment or the watermark. The command line and the link in the file leave these settings of the saved files out, so a hidden watermark's words aren't in them.

The command line and the link under the charts do have them, as they have every setting: a watermark's words and an author's name go with a link you share, and with the settings remembered.

## A hidden watermark, and what it survives

In faint pixels the words are written large, twice or four times over the picture, two steps of 255 less blue than what they lie on (three in a JPG of quality below 60). That is too little for the eye to tell; a program can. Measured on two charts, and the main cases on some 430: the words are found again after a change of size from a half to twice (a quarter, if they are short), in a screenshot, in a JPG of quality 60 or more made from the file (55, if they are short), in a WebP, and in a JPG of 75 made from the picture at half its size. They are lost in a JPG of quality 50 made from the file, and sometimes on a small chart crowded with curves; print wasn't tried. Short words are written larger, and last better. A picture edited by hand, or cut to a small part, can lose them too.

The properties are another matter: they last as long as the file is copied as it is, and are gone from a screenshot and from most pictures sent through a web site or a messenger. "Hidden in both" has each make up for the other.

An SVG, and a PDF that holds a drawing, have no pixels: there the words are a text drawn wholly transparent, which a search in the file finds.

## What does a file hold?

The button at the foot of the window's Settings, or `--about-file:FILE` on the command line (at least `--ab:`), says what a saved PNG, JPG, PDF, SVG or XLSX holds, from this program or another: its properties, the watermark in them, and whether there are faint words in its pixels. Where there are, a picture that shows them in black is written beside the file, `rates_us_mark.png` for `rates_us.png`: it is you who reads them, and a picture of some other kind is taken for one with words now and then (one of some 700 tried). The web page has no such button, since it would have to be sent the file.

## On the command line

`--settings:NAME=VALUE`, or at least `--set:`, with a comma between two: `--settings:segment-months=120,size=1600x1200`. The names are those in the lists below, in either case, and any leading part no other name shares will do (`segment-m=120`). `--settings:none` puts every rule back at its default over the settings remembered. A name there is none of, or a value out of bounds, is an error, and nothing is drawn. In a text, as the watermark's words, a comma is written `%2C` and, where the line isn't in quotation marks, a space `%20`: `--settings:watermark=Draft%2C%20not%20final,watermark-place=top-left`. The line under the charts writes them so.

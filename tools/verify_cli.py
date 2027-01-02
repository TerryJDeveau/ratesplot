#!/usr/bin/env python3
"""Record how the command line parses, so a parser change can be proved behaviour-neutral.

Each case in ``CASES`` is passed to ``ratesplot.cli.parse_args``. What gets
recorded is the resulting ``PlotConfig`` (the fields that differ from the
defaults), or else the exit code and the text written to stdout/stderr
(``--help``, argparse errors). No data is downloaded and no chart is drawn.

Usage (from the project root)::

    python tools/verify_cli.py out/cli_before.txt
    <change the parser>
    python tools/verify_cli.py out/cli_after.txt --compare out/cli_before.txt

With ``--compare`` the records are paired by the case itself, its ``### [...]``
line, wherever in ``CASES`` it stands (a case listed twice: the first with the
first). Until 2026-12-27 they were paired by position, and 10.32's 23 changed
cases read "649 DIFFER", a merge having put new cases ahead of old ones. A case
is shown whole only if it differs; one that is not in the earlier record is
named as NEW, one that is only there as GONE. The exit code is 1 if any case
differs or is gone. The default end date (today) is a default like any other, so
records made on different days still compare.

The case list is deliberately heavy on odd spellings: ``Canada`` needs no
dashes, ``--rel`` is ``-r``. Those behaviours are part of what must not
change by accident. Until 2026-09-29 the parser matched on first letters,
so ``--dimensions`` without a colon was the *debt* curve and ``--reg:1`` was
``-r``; since then a token must be a leading part of an option's name, and
the records of those cases changed with it. (The ``--bake-archives`` cases
stay: since the bake moved to ``tools/bake_archives.py`` they record that
the option is gone.)
"""

from __future__ import annotations

import argparse
import collections
import contextlib
import dataclasses
import io
import re
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ratesplot.cli import parse_args  # noqa: E402
from ratesplot.config import PlotConfig  # noqa: E402

CASES: list[list[str]] = [
    [],
    # Country selection: any leading part of a name, dashes optional.
    ["--C"], ["-C"], ["--canada"], ["--cdn"], ["-c"], ["c"], ["Canada"],
    ["--U"], ["-u"], ["--usa"], ["--us"], ["-c", "-u"], ["--cdn:x"], ["--u:1"],
    # Curves: any leading part of a name, after an optional "no-".
    ["--GDP"], ["--gdp"], ["-g"], ["--g"], ["gdp"], ["--no-GDP"], ["--no-g"],
    ["--debt"], ["--dept"], ["-d"], ["--dimensions"], ["--no-debt"],
    ["--interest"], ["--i"], ["--no-interest"], ["--yield"], ["--y"], ["--yes"], ["--no-yield"],
    ["--gdp", "--no-debt"], ["--no-gdp", "--no-debt", "--no-interest", "--no-yield"],
    ["--gdp", "--no-gdp"], ["--no-gdp", "--gdp"], ["--gui"], ["--no-gui"],
    # --gui is spelled in full: these must not fall through to the GDP curve.
    ["--GUI"], ["--No-Gui"], ["gui"], ["--gu"], ["--guix"], ["--gui:1"], ["--no-gui", "--gui"],
    ["--no-c"], ["--no-"], ["--no"],
    # Dates.
    ["--start:2001"], ["--s:2001-05"], ["--s:2001/5/7"], ["--START:2001-05-07"], ["--s:"],
    ["--s:20011"], ["--s:2001-13"], ["--s:2001-02-30"], ["--s:2000-02-29"], ["--e:2026-09-01"],
    ["--end:2026"], ["--s:2020", "--e:2020-01-05"], ["--s:2021", "--e:2020"], ["--s:2001", "--s:2005"],
    # Canvas.
    ["--d:1100"], ["--dim:1100x900"], ["--dimensions:x900"], ["--d:800"], ["--D:1100X1000"],
    ["--d:abc"], ["--d:"], ["--d:1100x"], ["--d:4096x3072"], ["--d:x600"],
    # Yield bounds.
    ["--min:1"], ["--mn:0.5"], ["--mi:2"], ["--max:5"], ["--mx:5.5"], ["--ma:6"],
    ["--min:5", "--max:3"], ["--min:-1"], ["--max:100"], ["--min:abc"], ["--m:5"], ["--max"],
    ["--min:"], ["--min:2", "--max:4"],
    # Dollar bounds.
    ["--top:5t"], ["--t:500"], ["--t:2.5T"], ["--bottom:10b"], ["--b:100m"], ["--b:5k"],
    ["--b:0"], ["--b:-1"], ["--b:5t", "--t:1t"], ["--t:x"], ["--t:"], ["--t:k"],
    # Flags handled by argparse, and unknown tokens.
    ["--bake-archives"], ["--bake"], ["--b"], ["--ba"], ["--bottom"], ["--h:1"],
    ["--Bake-Archives"], ["bake-archives"], ["--bake-archive"], ["--no-bake-archives"],
    ["--x"], ["foo"], ["--"], ["-"], ["--help"], ["-h"], ["--h"], ["--he"],
    # A realistic combination.
    ["-c", "--gdp", "--debt", "-s:1990", "--e:2026-09-01", "--d:1100", "--min:1", "--max:5", "--t:5t", "--b:10b"],
    ["-u", "--no-interest", "--s:1980", "--e:1995", "--D:1400x1000"],
    # Appended cases (new options). Earlier records compare against the cases above.
    # -r: debt and interest as % of GDP; a switch, like the countries.
    ["-r"], ["--r"], ["--R"], ["--relative"], ["Relative"], ["--rel"], ["--no-relative"],
    ["-r", "--no-gdp"], ["-r", "--gdp"], ["-r", "-c", "--debt", "-s:1926"],
    # Right-axis limits: percentages with -r, dollars without.
    ["-r", "--top:150%"], ["-r", "--top:150"], ["-r", "--b:5%", "--t:200%"], ["-r", "--b:200%", "--t:5%"],
    ["--top:150%"], ["-r", "--t:x%"], ["-r", "--t:0%"], ["-r", "--t: 80 %"],
    # -p: per capita; not with -r.
    ["-p"], ["--p"], ["--P"], ["--per-capita"], ["--percapita"], ["Per"], ["--no-per-capita"],
    ["-p", "-r"], ["-r", "-p"], ["-p", "--top:100k", "--b:100"], ["-p", "--top:50%"], ["-p", "-c", "-s:1867"],
    # Canvas size needs at least "dim" since 2026-09-27: "--d:" is left for the debt sub-options.
    ["--dim:1100"], ["--DIM:1100X1000"], ["--dims:x900"], ["-dim:800x800"], ["--dimension:1400"], ["--di:1100"],
    # Debt and interest by level: letters f n p/s m in any order; the option names its curve.
    ["--d:fp"], ["--debt:PF"], ["--debt:s"], ["--d:ps"], ["--d:fnpsm"], ["--d:ff"], ["-i:m"], ["--interest:nm", "--gdp"],
    ["--d:fp", "--i:pf"], ["--d:fp", "--i:m"], ["--d:fp", "--no-debt", "--interest"], ["--d:"], ["--d:fx"], ["--d:1100"],
    ["--d:fp", "-r"], ["--d:fp", "-p", "-u"], ["--dept:f"],
    # -l: each line's last value at its end; a switch like the measures, and combines with them.
    ["-l"], ["--l"], ["--L"], ["--label"], ["--labels"], ["Label"], ["--lab"], ["--no-label"], ["--l:1"],
    ["-l", "-r", "-c"], ["-l", "-p", "-u", "--d:fp"], ["-L", "--gdp"],
    # --cur: on by default; at least "cur", so never Canada; --no-cur turns it off.
    ["--cur"], ["--curr"], ["--current"], ["--CURRENT"], ["--no-cur"], ["--no-current"], ["--No-Cur"],
    ["--cu"], ["--cur:1"], ["current"], ["-c", "--no-cur"], ["--no-cur", "--cur"], ["--no-cur", "-l", "-u"],
    # --reg: off by default; at least "reg", so never -r; "--re" and "--rel" are still -r.
    ["--reg"], ["--regr"], ["--regression"], ["--REGRESSION"], ["reg"], ["-reg"], ["--no-reg"], ["--no-regression"],
    ["--re"], ["--rel"], ["--reg:1"], ["--reg", "-r"], ["--reg", "-l", "-p", "-c"], ["--no-reg", "--reg"], ["--reg", "--no-reg"],
    # 2026-09-29: a token must be a leading part of a name (Terry: "--reg must never invoke -r";
    # "-r:yyy is an error, not a shorthand for --reg:yyy"). A value on a flag is an error, a
    # value option needs its value, and two options sharing a leading part is an error.
    ["-r:1"], ["-r:yyy"], ["--r:1"], ["--rel:1"], ["--relative:1"], ["--ra"], ["--ratio"], ["--relatives"],
    ["--regx"], ["--regressions"], ["--curx"], ["--currents"], ["--c:1"], ["-c:1"], ["--g:1"], ["--y:1"],
    ["--canadas"], ["--cdnx"], ["--usb"], ["pizza"], ["--per"], ["--per_capita"], ["--percap"], ["--pc"],
    ["--yields"], ["--no-yields"], ["--yieldx"], ["--gdpx"], ["--debts"], ["--interests"], ["--lab"], ["--labelx"],
    ["--deb:fp"], ["--de:fp"], ["--int:m"], ["--dime:1100"], ["--no-dim"], ["--no-d:fp"],
    ["--st:2001"], ["--starts:2001"], ["--en:2026"], ["--ends:2026"], ["--start"], ["--s"], ["--e"],
    ["--minimum:2"], ["--maximum:5"], ["--minimums:2"], ["--mix:2"], ["--to:5t"], ["--bot:10b"], ["--tops:5t"],
    # --reg:TOL: the regression's tolerance in % of the axis height; turns --reg on unless --no-reg is given.
    ["--reg:1.5"], ["--reg:1.5%"], ["--regression:2"], ["--REG: 0.5 %"], ["--regr:3"], ["--reg:1e-3"],
    ["--reg:2", "--no-reg"], ["--no-reg", "--reg:2"], ["--reg", "--reg:2"], ["--reg:2", "-r", "-c"],
    ["--reg:0"], ["--reg:-1"], ["--reg:100"], ["--reg:101"], ["--reg:"], ["--reg:x"], ["--reg:%"], ["--reg:nan"],
    ["--re:1"], ["-r:1.5"],
    # --yields:LIST / --no-yields:LIST (2026-10-06): the yield terms; years unless m. "--y:" is now
    # --yields: (it was "--yield takes no value"); "no-" before a value is new to the matcher.
    ["--yields:3m,10"], ["--y:2,10y"], ["--yield:30"], ["--yields:1m,6m,1,7,20"], ["--yields:10,3m,10"], ["--Y:10Y"],
    ["--yields:4"], ["--yields:3x"], ["--yields:"], ["--yields:,"], ["--yields:12m"], ["--yields: 10 , 2 "],
    ["--no-yields:30"], ["--no-y:30y,3m"], ["--no-yield:30"], ["--NO-Y:2"], ["--no-y:7"], ["--no-y:3m,2,5,10,30"],
    ["--no-y:"], ["--no-y:x"], ["--yields:7,1m,10", "--no-y:10"], ["--yields:7", "--no-y:7"],
    ["--no-y:30", "--yields:10"], ["--y:10", "--no-yield"], ["--y:10", "-c"], ["--y:10", "--gdp"],
    ["--no-debt:fp"], ["--no-dim:1100"], ["--no-reg:2"], ["--no-s:2001"], ["--yieldsx:10"],
    # --policy: a flag, off by default, adds its curve; at least "po", so "-p" stays per capita.
    ["--policy"], ["--po"], ["--pol"], ["--policy-rates"], ["--policyrates"], ["policy"], ["--no-policy"], ["--no-po"],
    ["--policy", "--no-policy"], ["--policy", "--gdp"], ["--policy", "-c", "--no-yield"], ["--policy", "-p"],
    ["--po:1"], ["--policyx"], ["--no-p"], ["--p"], ["--pe"],
    # --mortgages[:LIST]: a flag and its terms (turning it on); at least "mo", so "--m:" stays ambiguous.
    ["--mortgages"], ["--mo"], ["--mort"], ["mortgage"], ["--no-mortgages"], ["--no-mo"], ["--mo:30"], ["--mort:15,30"],
    ["--mortgages:5,3,1,5v"], ["--mo:30y,5"], ["--mo:5V"], ["--mo:5,5"], ["--mo:20"], ["--mo:x"], ["--mo:"], ["--mo:,"],
    ["--mo:30", "--no-mo"], ["--no-mo", "--mo:30"], ["--mo", "--mo:1"], ["--mo:1", "--gdp"], ["--mo:5", "-c", "--no-yield"],
    ["--m"], ["--m:5"], ["--mo:1", "--min:1"], ["--mortgagesx"], ["--no-mo:30"],
    # --spreads[:LIST]: a flag and its pairs (turning it on); at least "sp", so "--s:" stays the start.
    ["--spreads"], ["--sp"], ["--spr"], ["spreads"], ["--no-spreads"], ["--no-sp"], ["--sp:10-2"], ["--spreads:10y-3m,30-10"],
    ["--sp:2-10"], ["--sp:10-2,10y-2y"], ["--sp:10-10"], ["--sp:10"], ["--sp:10-2-1"], ["--sp:10-4"], ["--sp:"], ["--sp:-"],
    ["--sp:10-2", "--no-sp"], ["--sp", "--no-yield"], ["--sp:7-1m", "-u"], ["--sp", "--gdp"], ["--s"], ["--s:2001", "--sp"],
    ["--spreadsx"], ["--no-sp:10-2"], ["--po", "--mo", "--sp"],
    # Yield-axis bounds may be negative since 2026-10-06 (spreads invert), above -100.
    ["--min:-0.5"], ["--min:-1", "--max:2"], ["--min:-100"], ["--max:-1"], ["--min:1", "--max:-1"],
    # A nation's code in front (batch 2): a value for that chart only; exact codes ca, cdn, us.
    ["--us:top:20t"], ["--US:t:20t"], ["--cdn:yields:2,10"], ["--ca:y:2,10"], ["-us:max:8"], ["us:min:-1"],
    ["--us:no-y:30"], ["--y:10,30", "--us:no-y:30"], ["--us:y:7,20", "--cdn:y:10"], ["--max:8", "--us:max:10"],
    ["--cdn:mo:5,3"], ["--us:mo:15"], ["--cdn:sp:10-2"], ["--us:sp:7-1m", "--sp:10-2"], ["--cdn:sp:10-2", "--no-sp"],
    ["--ca:y:7"], ["--cdn:sp:10-1"], ["--us:mo:5"], ["--cdn:no-y:7"], ["--cdn:no-y:3m,2,5,10,30"],
    ["--us:min:3", "--us:max:2"], ["--max:5", "--us:min:6"], ["--min:3", "--cdn:max:2"], ["--us:top:150%"],
    ["-r", "--us:top:150%"], ["-r", "--us:top:20t"], ["--top:20t", "--us:bottom:30t"],
    ["--us:start:2000"], ["--us:reg"], ["--us:reg:2"], ["--us:top"], ["--us:zz:1"], ["--us:m:5"], ["--us:"],
    ["--u:top:20t"], ["--usa:top:20t"], ["--c:top:20t"], ["--canada:top:20t"], ["--cdn:x"], ["--us:dim:800"],
    ["--us:top:20t", "--us:top:30t"], ["--us:yields:"],
    # The Canadian banks' prime rate, a mortgage-list term (batch 2).
    ["--mo:prime"], ["--mo:5,PRIME"], ["--cdn:mo:prime,5v"], ["--us:mo:prime"], ["--mo:pr"], ["--mo:primey"],
    # --nations:LIST (batch 2): the charts by the nations' codes; the same as their switches.
    ["--nations:us"], ["--na:ca,us"], ["--nations:CDN"], ["--nations:us", "-c"], ["--nations:uk"], ["--nations:"],
    ["--nations"], ["--n:us"], ["--us:nations:us"], ["--no-nations:us"], ["--nations:us", "--gdp"],
    # The UK (batch 3): a switch spelled with at least "uk" or "gb" ("-u" stays the U.S., "-g" GDP),
    # drawn only when named; its codes gb and uk; its terms, mortgage terms and own defaults.
    ["--uk"], ["--UK"], ["--gb"], ["uk"], ["--u"], ["--un"], ["--g"], ["--gbp"], ["--uk:1"], ["--no-uk"],
    ["--uk", "-c"], ["--uk", "-c", "-u"], ["--nations:gb"], ["--na:ca,us,gb"], ["--nations:UK,us"], ["--nations:gb,uk"],
    ["--uk:top:5t"], ["--gb:y:10,20"], ["--UK:max:8"], ["--uk:y:2"], ["--uk:y:3m,10"], ["--uk:no-y:20"],
    ["--uk:no-y:5,10,20"], ["--uk:mo:svr,2f"], ["--uk:mo:5"], ["--cdn:mo:2f"], ["--us:mo:svr"], ["--mo:2f,3f,5f,svr"],
    ["--mo:2F,SVR"], ["--mo:svry"], ["--mo:2"], ["--uk:sp:20-5"], ["--uk:sp:10-2"], ["--sp:20-5", "--uk"],
    ["--y:2,10", "--uk"], ["--uk", "-r", "--uk:top:150%"], ["--uk", "-r", "--uk:top:5t"], ["--uk", "--d:fp"],
    ["--uk:min:3", "--uk:max:2"], ["--uk:dim:800"], ["--g:top:5t"], ["--u:max:8"], ["--uk:start:2000"], ["--gb:"],
    ["--uk", "--policy", "--mo", "--sp", "-l"], ["--uk", "--yields:5,10,20"], ["--uk", "--yields:3m,2,5,10,30"],
    # Germany (batch 4): a switch spelled with at least "ger" ("--de" stays --debt, "-g" GDP); its
    # prefix "--ger:"; its code "de" in --nations only ("--de:fp" stays --debt:fp); its terms,
    # mortgage bands and own defaults.
    ["--ger"], ["--GER"], ["--germany"], ["germany"], ["--germ"], ["--ge"], ["--gem"], ["--germanyx"], ["--no-ger"],
    ["--ger:1"], ["--de"], ["--de:fp"], ["--de:max:8"], ["--deu"], ["--ger", "-c"], ["--ger", "--uk", "-u"],
    ["--nations:de"], ["--nations:ger"], ["--na:ca,us,gb,de"], ["--nations:DE,uk"], ["--nations:de,ger"],
    ["--ger:top:4t"], ["--GER:y:10,30"], ["--ger:max:6"], ["--germ:max:6"], ["--germany:max:6"], ["--ger:y:3m"],
    ["--ger:y:7,20"], ["--ger:no-y:30"], ["--ger:no-y:2,5,10,30"], ["--ger:mo:5-10,over10"], ["--ger:mo:5"],
    ["--uk:mo:1-5"], ["--mo:1-5,5-10,over10"], ["--mo:5-10Y,OVER10"], ["--mo:10+"], ["--mo:over"], ["--ger:sp:30-2"],
    ["--ger:sp:10-3m"], ["--sp:30-2", "--ger"], ["--y:3m,10", "--ger"], ["--ger", "-r", "--ger:top:150%"],
    ["--ger", "-r", "--ger:top:4t"], ["--ger", "--d:fnpm"], ["--ger:min:3", "--ger:max:2"], ["--ger:dim:800"],
    ["--ger:start:2000"], ["--ger:"], ["--ger", "--policy", "--mo", "--sp", "-l"], ["--ger", "--yields:2,5,10,30"],
    ["--ger", "--yields:3m,2,5,10,30"], ["--ger", "--mo:30,5"],
    # 2026-10-07 (Terry): only Canada and the U.S. have switches of their own; the UK and Germany are
    # chosen with --nations:LIST alone. Their former switches are errors naming --nations; their
    # prefixes (--uk:, --gb:, --ger:) still set their own values.
    ["--nations:gb", "--uk:max:8"], ["--na:de", "--ger:max:6"], ["--na:ca,gb"], ["-c", "--na:de"], ["--na:gb", "-u"],
    ["--no-ger"], ["--gb:"], ["--ger:"], ["--germany:1"], ["--deu"], ["--DE"], ["--na:de", "--de:fp"],
    ["--usa", "--na:gb"], ["--canada", "--na:de"], ["--nations:gb", "--nations:de"],
    # Germany's ISO three-letter code as a prefix too (Terry, 2026-10-07: "--deu:max:6 is ok").
    ["--na:de", "--deu:max:6"], ["--DEU:y:10,30"], ["--nations:deu"], ["--deu:"], ["--deu:fp"],
    # 2026-10-07 (Terry): a list for every chart that leaves a shown nation none of its terms draws
    # none of them there, with a warning. A nation's own list may be "none"; a list for every chart
    # may not (each has its --no- switch), and a removal of none drops nothing.
    ["--cdn:yields:none"], ["--cdn:y:NONE"], ["--us:mo:none"], ["--ger:sp:none"], ["--uk:y:none", "--na:gb"],
    ["--yields:none"], ["--y:none"], ["--mo:none"], ["--sp:none"], ["--no-y:none"], ["--us:no-y:none"],
    ["-c", "--y:7,20"], ["--na:gb", "--mo:30"], ["--na:de", "--sp:10-3m"], ["--cdn:y:none", "--us:y:none"],
    ["--cdn:y:none,10"],
    # Batch 9.3: Canada's new terms (1m 6m 1 3 7), the 3-year a new term that the U.S. does not have.
    ["--cdn:y:3"], ["-c", "--y:3"], ["-u", "--y:3"], ["--y:3"], ["--y:3y,7"], ["--cdn:y:1m,6m,1,3,7"],
    ["--cdn:sp:7-1m"], ["--us:y:3"], ["--mo:3", "--y:3"], ["-c", "--y:20"],
    # Batch 9.4: the prime margin, for every chart and for one nation; it names
    # the prime term unless a list is given; the UK has no prime rate.
    ["--prime:0.5"], ["--pr:-0.25"], ["--prime:+0.5"], ["--prime:0.125"], ["--cdn:prime:-0.25"], ["--us:prime:1"],
    ["--uk:prime:0.5"], ["--prime:x"], ["--prime:20"], ["--prime:"], ["--prime"], ["--pr"], ["--p:0.5"],
    ["--mo:5", "--prime:0.5"], ["--prime:0.5", "--no-mo"], ["--na:gb", "--prime:0.5"], ["--mo:30,prime", "-u"],
    # Batch 9.1: the policy terms, for every chart and for one nation; they turn --policy on.
    ["--policy:target"], ["--policy:market"], ["--po:market,target"], ["--po:Market"], ["--po:target,target"],
    ["--policy-rates:market"], ["--po:none"], ["--us:po:market"], ["--cdn:po:none", "--po"], ["--ger:po:target,market"],
    ["--po:t"], ["--po:"], ["--po:market", "--no-po"], ["--p:market"], ["--pol:market"], ["--no-po:market"],
    # Batch 9.5: the UK tracker and its margin, for every chart and for the UK; only the UK has one;
    # "--t:" stays Top; a list without it; the prime margin beside it.
    ["--tracker:1.5"], ["--tr:0.5"], ["--uk:tracker:2"], ["--gb:tr:-0.25"], ["--cdn:tracker:1"], ["--tracker:x"],
    ["--tracker:11"], ["--tracker:"], ["--tracker"], ["--t:1"], ["--na:gb", "--tracker:1"], ["--na:gb", "--mo:svr", "--tracker:1"],
    ["--na:gb", "--uk:mo:2f,tracker"], ["--mo:tracker"], ["--na:ca,gb", "--prime:0.5", "--tracker:1"], ["--mo:trackers"],
    # Batch 10.4: the aggregate debts, for every chart and for one nation; only the UK has net debt;
    # at least "agg"; never none; beside --no-debt and the levels; it names no curve.
    ["--agg:gross,net"], ["--aggregate:net"], ["--agg:Net,gross"], ["--agg:net,net"], ["--uk:agg:net"],
    ["--gb:aggregate:gross,net"], ["--cdn:agg:net"], ["--ger:agg:gross"], ["--agg:none"], ["--uk:agg:none"], ["--agg:"],
    ["--agg"], ["--ag:net"], ["--a:net"], ["--agg:gro"], ["--na:gb", "--agg:net", "--no-debt"], ["--na:gb", "--agg:net", "--d:f"],
    ["--na:gb", "--agg:net", "--gdp"],
    # Batch 10.5: the levels for one nation; a level it has not; its own debt and interest letters
    # agree; they name their curve on every chart; the UK's "n".
    ["--cdn:debt:fp"], ["--cdn:d:fs"], ["--us:interest:f"], ["--uk:debt:p"], ["--uk:debt:fn"], ["--gb:d:m"],
    ["--ger:d:pm"], ["--cdn:debt:f", "--cdn:interest:p"], ["--cdn:debt:f", "--cdn:interest:f"],
    ["--debt:fp", "--cdn:interest:f"], ["--cdn:debt:fp", "--gdp"], ["--cdn:debt:x"], ["--cdn:debt:"], ["--na:gb", "--debt:p"],
    # Batch 18.3: Top and Bottom in a currency, by its code or its symbol, letters in either case; a bare "$" or
    # a percentage with a currency refused; under -r refused; crossed limits refused only in one currency; a
    # nation's own currency the same as none.
    ["--top:USD20t"], ["--top:usd20t"], ["--top:US$20t"], ["--t:C$5t"], ["--top:CAD 5t"], ["--top:£1t"], ["--top:€2t"],
    ["--top:EUR2T", "--bottom:EUR100b"], ["--top:$20t"], ["--top:USD150%"], ["--top:USD20t", "-r"], ["--top:XYZ5t"],
    ["--top:USD5t", "--bottom:USD10t"], ["--top:USD5t", "--bottom:CAD10t"], ["--us:top:USD20t"], ["--cdn:top:USD20t"],
    ["--uk:bottom:CAD1t", "--uk:top:3t"], ["--top:USD60k", "-p"], ["--na:ca,us,gb,de", "--top:GBP10t"],
    # Batch 11 (decisions 68 and 72): --projections, on by default, a switch of its own with no connection to --cur;
    # at least "pro", since "--pr" is --prime:MARGIN.
    ["--pro"], ["--proj"], ["--projections"], ["--PROJECTIONS"], ["--no-pro"], ["--no-projections"], ["--No-Proj"],
    ["--pr"], ["--pro:1"], ["projections"], ["--no-cur", "--no-pro"], ["--no-cur", "--pro"], ["--no-pro", "--cur"],
    ["--no-pro", "--pro"], ["--no-pro", "-l", "-u"],
    # Batch 11.1 (decision 46): --save:FILE, at least "sa" ("--s:" is the start); every format by its extension, in
    # any case; none, or another, refused; a name with dots and folders; the last one given wins.
    ["--save:rates.png"], ["--sa:rates.png"], ["--sav:rates.csv"], ["--SAVE:Rates.PDF"], ["--save:r.jpg"], ["--save:r.jpeg"],
    ["--save:r.svg"], ["--save:r.xlsx"], ["--save:r.tsv"], ["--s:rates.png"], ["--save:rates"], ["--save:rates.txt"],
    ["--save:"], ["--save"], ["--sa"], ["--no-save"], ["--save:out/2026.10.27/rates.png"], ["--save:C:/charts/rates.xlsx"],
    ["--save:a.png", "--save:b.csv"], ["--save:r.png", "--no-gui"], ["--save:r.png", "-u", "-s:2015"],
    # Batch 11.2 (decisions 21 and 68): --hover, on by default, at least "ho" ("--h" is argparse's --help).
    ["--ho"], ["--hov"], ["--hover"], ["--HOVER"], ["--no-ho"], ["--no-hover"], ["--No-Hover"], ["--h"], ["--hover:1"],
    ["hover"], ["--no-hover", "--hover"], ["--hover", "--no-hover"], ["--no-hover", "--no-gui", "-u"], ["--no-hover", "--save:r.png"],
    # Batch 11.3 (decision 23): --auto-refresh[:MIN], off by default, at least "au"; 5 minutes without a value, never
    # fewer, at most a day; the minutes turn it on unless --no-au is given; "--a" is no spelling of it.
    ["--au"], ["--aut"], ["--auto"], ["--auto-refresh"], ["--autorefresh"], ["--AUTO-REFRESH"], ["--no-au"],
    ["--no-auto-refresh"], ["--a"], ["auto"], ["--au:5"], ["--au:10"], ["--auto-refresh:15"], ["--au:1440"], ["--au:4"],
    ["--au:0"], ["--au:1441"], ["--au:-5"], ["--au:2.5"], ["--au:x"], ["--au:"], ["--au:10m"], ["--au:10", "--no-au"],
    ["--no-au", "--au:10"], ["--au", "--au:20"], ["--au:20", "--au"], ["--au", "--save:r.png"], ["--au:30", "--no-gui", "-u"],
    ["--au", "--no-cur"], ["--au", "--no-yields"], ["--au", "--no-yields", "--sp"], ["--au", "-e:2020-01-01"],
    # Batch 11.7: --version, in the option table; "--v" and "--ve" refused until batch 37.1 made -v a spelling of it.
    ["--version"], ["--ver"], ["--VERSION"], ["--vers"], ["--v"], ["--ve"], ["--version:1"], ["--version", "-c"],
    # Batch 55 (decisions 276 to 281): --settings:NAME=VALUE, at least "set" ("--s:" is the start, "sa" --save, "sp" the
    # spreads); a leading part of a name, either case, the last of two; at its default nothing; none; out of bounds,
    # unknown, shared by several, or not NAME=VALUE, refused. And the largest canvas, 8192 each way.
    ["--settings:segment-months=120"], ["--set:segment-m=120"], ["--SET:Segment_Months=120"], ["--sett:size=1600x1200"], ["--se:size=1600x1200"],
    ["--settings"], ["--settings:"], ["--no-settings"], ["--us:settings:title-size=30"], ["--settings:none"], ["--set:title-size=24"],
    ["--set:title-size=30,title-size=20"], ["--set:title-size=49"], ["--set:title-size=large"], ["--set:segment-months=1.5"], ["--set:segment=1"],
    ["--set:colour=1"], ["--set:title-size"], ["--set:title-size=30,"], ["--set:multiples-share=30%"], ["--set:multiples-under=-75"],
    ["--set:start=2010"], ["--set:start=2010", "-e:2005"], ["--set:start=2999"], ["--set:auto-start=1950", "--start:auto"], ["--set:size=1600x1200", "--dim:1000x900"],
    ["--set:size=700x700"], ["--set:size=9000x900"], ["--dim:8192x8192"], ["--dim:8193x8192"], ["--dim:60000x45000"], ["--dim:x8000"],

    # Batch 30 (decisions 77 and 78): --master:CODE, at least "mas" ("--ma" is --max); a code or a mark, in either
    # case; a bare "$", another currency, none, or no value refused; no nation's own (--us:master); the last given
    # wins; taken with -r and with one nation, where it changes nothing (the record shows the field kept).
    ["--master:USD"], ["--mas:usd"], ["--mast:Cad"], ["--MASTER:gbp"], ["--master:EUR"], ["--master:US$"], ["--master:C$"],
    ["--master:£"], ["--master:€"], ["--ma:usd"], ["--ma:8"], ["--master:$"], ["--master:JPY"], ["--master:"], ["--master"],
    ["--master:usd20t"], ["--us:master:usd"], ["--master:usd", "--master:cad"], ["--master:usd", "-r"], ["--master:usd", "-u"],
    ["--na:ca,us,gb,de", "--master:gbp", "--top:20t"], ["master:usd"],
    # Batch 13.6: the U.S. 3-year, named for the U.S. alone, in a spread of its own, and taken out again;
    # Germany still has none.
    ["--us:yields:2,3,5"], ["--us:sp:5y-3y"], ["-u", "--y:3,10", "--sp:10-3"], ["--us:no-y:3"], ["--ger:y:3", "--na:de"],
    # Batch 13.1: --inflation, at least "inf" ("--in" and "--i" stay interest); a flag, so no value and no
    # nation's own; with the yields off it is the yield axis's only curve.
    ["--inflation"], ["--inf"], ["--infl"], ["--INF"], ["--no-inflation"], ["--no-inf"], ["--in"], ["--inflation:1"],
    ["--us:inflation"], ["inflation"], ["--inf", "--no-yield"], ["--inf", "--po", "--mo", "--sp"], ["--inflationx"],
    # Batch 13.2: --constant, at least "con" ("--co" and "--c" are not it: "-c" is Canada); a flag, so no value
    # and no nation's own; with -p; refused with -r; greyed with no right-axis curve.
    ["--constant"], ["--con"], ["--cons"], ["--CON"], ["--co"], ["--no-constant"], ["--no-con"], ["--constant:1"],
    ["--us:constant"], ["--con", "-p"], ["--con", "-r"], ["-r", "--con"], ["--con", "--no-gdp", "--no-debt", "--no-interest"],
    ["--con", "--master:usd"], ["--constantx"],
    # 58.2: U.S. debt and interest at each level's own prices, a value that turns --constant on
    ["--constant:own"], ["--con:own", "--debt"], ["--con:OWN", "--debt:fn"], ["--co:own", "--debt"], ["--constant:"], ["--constant:cpi"], ["--no-constant:own"], ["--us:constant:own"],
    ["--constant:own", "--debt", "-p"], ["--constant:own", "--debt", "-r"], ["--constant:own", "--debt", "--own"], ["--constant:own", "--debt", "--no-constant"], ["--na:ca", "--constant:own", "--debt"],
    ["--constant:own", "--gdp"], ["--constant:own", "--com:debt", "--compare-con"], ["--na:us", "--constant:own", "--interest", "--master:CAD"],
    # Batch 13.4: --cpi, at least "cp" ("--c" is Canada), a flag; --cpi:sa its one value, which turns it on
    # (and --no-cpi off); no nation's own; beside the amounts or alone; --reg not idle with the index alone on
    # the right axis; the same under -r and -p.
    ["--cpi"], ["--cp"], ["--CPI"], ["--no-cpi"], ["--cpi:1"], ["--us:cpi"], ["--cpix"],
    ["--cpi:sa"], ["--cp:sa"], ["--cpi:SA"], ["--cpi:nsa"], ["--cpi:"], ["--us:cpi:sa"], ["--no-cpi:sa"],
    ["--cpi", "--cpi:sa"], ["--cpi:sa", "--no-cpi"], ["--cpi:sa", "--na:gb"], ["--cpi", "--yield"],
    ["--cpi", "--reg", "--no-gdp", "--no-debt", "--no-interest"], ["--cpi", "-r"], ["--cpi:sa", "-p", "--con"],
    # Batch 13.5: --population, at least "pop" ("--po" stays --policy, "--p" -p), a flag; no nation's own; refused
    # beside --cpi however that is turned on, unless turned off again; beside the amounts or alone; --reg not idle
    # with it alone on the right axis; the same under -r and -p.
    ["--population"], ["--pop"], ["--popu"], ["--POP"], ["--po"], ["--no-population"], ["--no-pop"], ["--population:1"],
    ["--us:population"], ["--popx"], ["--pop", "--cpi"], ["--cpi", "--pop"], ["--pop", "--cpi:sa"], ["--pop", "--cpi", "--no-cpi"],
    ["--pop", "--cpi:sa", "--no-cpi"], ["--cpi", "--pop", "--no-pop"], ["--pop", "--yield"],
    ["--pop", "--reg", "--no-gdp", "--no-debt", "--no-interest"], ["--pop", "-r"], ["--pop", "-p", "--con"],
    # Batch 13.3: the real yields: r10 and r10y, in any case; each nation's own, a term it lacks refused or left
    # off; no real term in months or at a term no nation has; a spread of nominal less real; taken out again.
    ["--y:r10"], ["--y:r10y"], ["--y:R10"], ["--y:10,r10"], ["--y:r5,r7,r10,r20,r30"], ["--y:r3"], ["--y:r3m"], ["--y:r"], ["--y:rr10"],
    ["--us:y:r5,r30"], ["--cdn:y:r30"], ["--cdn:y:r10"], ["--uk:y:r20"], ["--ger:y:r10", "--na:de"], ["--ger:y:r30", "--na:de"],
    ["--sp:10y-r10"], ["--us:sp:10-r10"], ["--cdn:sp:30-r30"], ["--y:10,r10", "--no-y:r10"], ["--no-y:r10"],
    # Batch 37: -v, and no value; --ver with --save (it saves, 37.2); --no-ver, the last given winning; no nation's own.
    ["-v"], ["v"], ["-V"], ["-v:1"], ["-v", "-c"], ["--no-v"], ["--no-ver"], ["--no-version"], ["--NO-VER"], ["--no-ver:1"],
    ["-v", "--save:r.png"], ["--ver", "--save:r.csv"], ["--no-ver", "--save:r.xlsx"], ["--no-ver", "-v"], ["-v", "--no-ver"],
    ["--us:v"], ["--us:no-ver"],
    # Batch 38.1: --rem, at least "rem" ("--re" stays -r, "--reg" the regression segments), a flag, so no value and
    # no nation's own; the last given winning; nothing drawn differently.
    ["--rem"], ["rem"], ["--remember"], ["--REM"], ["--no-rem"], ["--no-remember"], ["--re"], ["--rem:1"], ["--remx"],
    ["--rem", "--no-rem"], ["--no-rem", "--rem"], ["--rem", "--save:r.png"], ["--no-rem", "--no-gui"], ["--us:rem"],
    # Batch 38.2, the series rule: every switch and every value naming one, beside another; what names nothing.
    ["--gdp", "--policy"], ["--debt", "--mo:5"], ["--interest", "--sp"], ["--yield", "--inf"], ["--gdp", "--cpi"], ["--gdp", "--pop"],
    ["--gdp", "--y:2,10"], ["--gdp", "--agg:net"], ["--gdp", "--prime:0.5"], ["--gdp", "--tracker:2"], ["--gdp", "--cpi:sa"], ["--gdp", "--d:fp"],
    ["--gdp", "--debt", "--interest", "--yield", "--policy"], ["--gdp", "--debt", "--interest", "--y:2,10"],
    ["--no-yield", "--y:2,10"], ["--no-yield", "--gdp", "--y:2,10"], ["--no-debt", "--agg:net"], ["--no-mo", "--prime:0.5"],
    ["--no-y:30", "--no-gdp"], ["--no-gdp", "--policy"], ["--us:no-y:30", "--no-gdp"], ["--no-policy", "--no-gdp"],
    ["--cdn:y:none"], ["--cdn:y:none", "--policy"], ["--us:po:none"], ["--us:po:none", "--gdp"], ["--cdn:mo:none", "--us:mo:30"],
    # Batch 23: --payments, at least "pay" ("--pa" too short, "--p" -p); a pair by --payments:LIST, an item by a
    # leading part, one at a time, never none; it names the series and turns the flag on; no nation's own; the
    # measures, --reg, Top and Bottom not idle with it alone; --no-payments.
    ["--payments"], ["--pay"], ["--PAY"], ["--pa"], ["--paymentsx"], ["--no-payments"], ["--no-pay"], ["--pay:current"],
    ["--pay:trade"], ["--pay:cur"], ["--pay:tr"], ["--pay:c"], ["--pay:TRADE"], ["--pay:current,trade"], ["--pay:trade,tr"],
    ["--pay:none"], ["--pay:"], ["--pay:goods"], ["--us:pay:trade"], ["--pay", "--gdp"], ["--pay:trade", "--no-pay"],
    ["--pay", "-r"], ["--pay", "-p", "--con"], ["--pay", "--reg"], ["--pay", "--t:5t", "--b:10b"], ["--pay", "-r", "--t:30%"],
    ["--pay", "--debt", "--interest", "--gdp", "--yield"],
    # Batch 42.2 (decisions 125 and 129): --daily, Daily values, on by default; at least "da", since "--d:" is
    # --debt's levels; a value refused; idle (greyed) with no smooth series, written all the same.
    ["--da"], ["--dai"], ["--daily"], ["--DAILY"], ["--no-da"], ["--no-daily"], ["--No-Daily"], ["--d"], ["--da:1"],
    ["daily"], ["--no-da", "--da"], ["--no-da", "-r", "-u"], ["--no-da", "--no-debt", "--no-gdp", "--no-interest"],
    ["--no-da", "--inf", "--no-debt", "--no-gdp", "--no-interest"],
    # Batch 26 (decision 146): --compare, at least "com" ("--co" spells nothing: --constant needs "con"); a measure by
    # --compare:MEASURE, a yield term or a name's leading part, one at a time, never none; it turns the flag on; no
    # nation's own; not a series of the nations' charts, which it leaves as they are; with the measures.
    ["--compare"], ["--com"], ["--COM"], ["--co"], ["--comparex"], ["--no-compare"], ["--no-com"], ["--com:10y"],
    ["--com:10"], ["--com:r10"], ["--com:2y"], ["--com:pol"], ["--com:inf"], ["--com:debt"], ["--com:gdp"], ["--com:int"],
    ["--com:pop"], ["--com:p"], ["--com:i"], ["--com:10y,2y"], ["--com:debt,debt"], ["--com:none"], ["--com:"],
    ["--com:xyz"], ["--com:40y"], ["--us:com:debt"], ["--com:debt", "--no-com"], ["--com", "--gdp"],
    ["--com:debt", "-r"], ["--com:debt", "-p", "--con"], ["--com:debt", "--master:EUR", "--nations:ca,us,gb,de"],
    ["--com:pol", "--nations:ca,us,gb,de", "-l", "--reg"],
    # Batch 26.3 (decision 147): --base, at least "bas", the U.S. by default; --base:NATION by a code as --nations
    # takes it, one at a time, never none; it turns the flag on; the nation back to its default with the flag off.
    ["--com", "--base"], ["--com", "--bas"], ["--com", "--ba"], ["--com", "--b"], ["--com", "--basex"], ["--com", "--no-base"],
    ["--com", "--base:gb"], ["--com", "--base:uk"], ["--com", "--base:ca"], ["--com", "--base:cdn"], ["--com", "--base:deu"],
    ["--com", "--base:us,ca"], ["--com", "--base:none"], ["--com", "--base:"], ["--com", "--base:fr"],
    ["--com", "--base:gb", "--no-base"], ["--base"], ["--base:de"], ["--com:debt", "--base:de", "-r"],
    # Batch 47.3 (decision 154): --ttm, the whole name its shortest; a flag, no value; with a base and the amounts.
    ["--com", "--ttm"], ["--com", "--TTM"], ["--com", "--tt"], ["--com", "--ttmx"], ["--com", "--ttm:yes"],
    ["--com", "--no-ttm"], ["--com", "--ttm", "--no-ttm"], ["--ttm"], ["--com:debt", "--ttm", "-r", "--base:de"],
    ["--com:pop", "--ttm", "-s:2000"],
    # Batch 47.4 (decision 154): the mortgage rate, the price index and the two balances, each by a leading part; "c"
    # shared by cpi and current, refused; with -r, a base and --ttm.
    ["--com:mortgage"], ["--com:mo"], ["--com:cpi"], ["--com:cp"], ["--com:c"], ["--com:current"], ["--com:cu"],
    ["--com:trade"], ["--com:t"], ["--com:trade", "-r"], ["--com:cur", "--base:de"], ["--com:cur", "--ttm", "-p"],
    ["--com:cpi", "--cpi:sa"], ["--com:mort,cpi"],
    # Batch 14.1: two kinds of unit on the right at most. The price index and the population together with no amount
    # (with yields, seasonally adjusted, with -r and -p idle); refused beside debt, GDP, interest or the balance of
    # payments, the default four included; kept where one of the three is turned off again.
    ["--cpi", "--pop", "--yield"], ["--cpi:sa", "--pop", "-l", "--reg"], ["--cpi", "--pop", "-r"], ["--cpi", "--pop", "-p"],
    ["--cpi", "--pop", "--debt"], ["--cpi", "--pop", "--gdp"], ["--cpi", "--pop", "--int"], ["--cpi", "--pop", "--pay"],
    ["--cpi", "--pop", "--pay:trade"], ["--cpi", "--pop", "--debt", "--no-debt"], ["--cpi", "--pop", "--debt", "--no-pop"],
    ["--cpi", "--pop", "--no-yield", "--no-gdp", "--no-debt", "--no-interest"], ["--debt", "--gdp", "--interest", "--cpi", "--pop"],
    # Batch 14.2: --fx, at least "fx" ("--f" names nothing alone); alone, beside the amounts or one other extra kind;
    # a third kind refused, with one amount or two; --no-fx; -r and --reg with it; one nation (drawn, nothing to show).
    ["--fx"], ["--f"], ["--no-fx"], ["--fx", "--no-fx"], ["--fx", "--yield"], ["--fx", "--debt", "--gdp", "--int"],
    ["--fx", "--cpi"], ["--fx", "--pop"], ["--fx", "--cpi", "--pop"], ["--fx", "--cpi", "--debt"], ["--fx", "--pop", "--pay"],
    ["--fx", "--cpi", "--pop", "--debt"], ["--fx", "--reg:8", "-l"], ["--fx", "-r"], ["--fx", "--debt", "-r"],
    ["--na:ca", "--fx"], ["--na:ca,us,gb,de", "--fx", "--cpi"], ["--fx:x"],
    # Batch 14.3: France, by --nations:fr (or fra) and its prefixes --fr: and --fra:; its own defaults (the 10-year,
    # three mortgage bands, no spreads); its levels f and m (no p); a term it lacks; --cpi:sa, which it has not;
    # the comparison and a base with it; "--fran" names no nation.
    ["--na:fr"], ["--na:fra"], ["--na:ca,us,gb,de,fr"], ["--na:fr", "--fr:max:6"], ["--na:fr", "--fra:top:4t"],
    ["--na:fr", "--fr:d:fm"], ["--na:fr", "--fr:d:p"], ["--na:fr", "--fr:y:2,10"], ["--na:fr", "--fr:mo:over10"],
    ["--na:fr", "--mo"], ["--na:fr", "--sp"], ["--na:fr", "--policy"], ["--na:fr", "--cpi:sa"], ["--na:fr", "--inf"],
    ["--na:de,fr", "--com"], ["--na:de,fr", "--com:mortgage"], ["--na:us,fr", "--com", "--base:fr"],
    ["--na:fr", "--master:eur"], ["--fran:max:6"], ["--na:fr", "--fr:top:USD3t"],
    # Batch 14.3, decision 175: Portugal, as France: --nations:pt (or prt), its prefixes --pt: and --prt:, its own
    # defaults, its levels f and m, a term it lacks, --cpi:sa, the comparison and a base with it, all six nations;
    # "--port" names no nation.
    ["--na:pt"], ["--na:prt"], ["--na:ca,us,gb,de,fr,pt"], ["--na:pt", "--pt:max:9"], ["--na:pt", "--prt:top:400b"],
    ["--na:pt", "--pt:d:fm"], ["--na:pt", "--pt:d:p"], ["--na:pt", "--pt:y:2,10"], ["--na:pt", "--pt:mo:1-5"],
    ["--na:pt", "--pt:mo:var,1-5"], ["--na:de,pt", "--mo:var"],
    ["--na:pt", "--mo"], ["--na:pt", "--sp"], ["--na:pt", "--policy"], ["--na:pt", "--cpi:sa"], ["--na:pt", "--inf"],
    ["--na:fr,pt", "--com"], ["--na:fr,pt", "--com:mortgage"], ["--na:us,pt", "--com", "--base:pt"],
    ["--na:pt", "--master:eur"], ["--port:max:6"], ["--na:pt", "--pt:top:USD300b"], ["--na:pt,fr", "--pt:max:9", "--fr:max:6"],
    # 9.8, decision 176: var for Germany and France too, offered, not ticked at the start; a nation without it.
    ["--na:de", "--ger:mo:var"], ["--na:fr", "--fr:mo:var,over10"], ["--na:de,fr,pt", "--mo:var"], ["--na:de", "--mo"],
    ["--na:fr", "--mo"], ["--na:gb", "--uk:mo:var"], ["--mo:VAR"], ["--mo:variable"],
    # Batch 14.3, decision 177: Italy, as France: --nations:it (or ita), its prefixes --it: and --ita:, its own
    # defaults, its levels f and m, a term it lacks, --cpi:sa, the comparison and a base with it, all seven nations;
    # "--ital" names no nation.
    ["--na:it"], ["--na:ita"], ["--na:ca,us,gb,de,fr,pt,it"], ["--na:it", "--it:max:9"], ["--na:it", "--ita:top:4t"],
    ["--na:it", "--it:d:fm"], ["--na:it", "--it:d:p"], ["--na:it", "--it:y:2,10"], ["--na:it", "--it:mo:1-5"],
    ["--na:it", "--it:mo:var,over10"], ["--na:de,fr,pt,it", "--mo:var"],
    ["--na:it", "--mo"], ["--na:it", "--sp"], ["--na:it", "--policy"], ["--na:it", "--cpi:sa"], ["--na:it", "--inf"],
    ["--na:fr,it", "--com"], ["--na:pt,it", "--com:mortgage"], ["--na:us,it", "--com", "--base:it"],
    ["--na:it", "--master:eur"], ["--ital:max:6"], ["--na:it", "--it:top:USD3t"], ["--na:it,pt", "--it:max:9", "--pt:max:6"],
    # Batch 14.3, decision 180: Spain, as Italy: --nations:es (or esp), its prefixes --es: and --esp:, its own
    # defaults, its four levels (f, p, m and n), a term it lacks, --cpi:sa, the comparison and a base with it, all eight
    # nations; "--espa" names no nation.
    ["--na:es"], ["--na:esp"], ["--na:ca,us,gb,de,fr,pt,it,es"], ["--na:es", "--es:max:9"], ["--na:es", "--esp:top:4t"],
    ["--na:es", "--es:d:fpm"], ["--na:es", "--es:d:n"], ["--na:es", "--es:d:s"], ["--na:es", "--es:y:2,10"],
    ["--na:es", "--es:mo:1-5"], ["--na:es", "--es:mo:var,over10"], ["--na:de,fr,pt,it,es", "--mo:var"],
    ["--na:es", "--mo"], ["--na:es", "--sp"], ["--na:es", "--policy"], ["--na:es", "--cpi:sa"], ["--na:es", "--inf"],
    ["--na:it,es", "--com"], ["--na:pt,es", "--com:mortgage"], ["--na:us,es", "--com", "--base:es"],
    ["--na:es", "--master:eur"], ["--espa:max:6"], ["--na:es", "--es:top:USD3t"], ["--na:es,it", "--es:max:9", "--it:max:6"],
    # Batch 14.3, decision 182: the Netherlands, as Italy: --nations:nl (or nld), its prefixes --nl: and --nld:, its own
    # defaults, its two levels (f and m) and two it lacks (p, n), a term it lacks, --cpi:sa, the comparison and a base
    # with it, all nine nations; "--nldx" names no nation.
    ["--na:nl"], ["--na:nld"], ["--na:ca,us,gb,de,fr,pt,it,es,nl"], ["--na:nl", "--nl:max:9"], ["--na:nl", "--nld:top:2t"],
    ["--na:nl", "--nl:d:fm"], ["--na:nl", "--nl:d:p"], ["--na:nl", "--nl:d:n"], ["--na:nl", "--nl:y:2,10"],
    ["--na:nl", "--nl:mo:1-5"], ["--na:nl", "--nl:mo:var,over10"], ["--na:de,fr,pt,it,es,nl", "--mo:var"],
    ["--na:nl", "--mo"], ["--na:nl", "--sp"], ["--na:nl", "--policy"], ["--na:nl", "--cpi:sa"], ["--na:nl", "--inf"],
    ["--na:es,nl", "--com"], ["--na:pt,nl", "--com:mortgage"], ["--na:us,nl", "--com", "--base:nl"],
    ["--na:nl", "--master:eur"], ["--neth:max:6"], ["--na:nl", "--nl:top:USD3t"], ["--na:nl,es", "--nl:max:9", "--es:max:6"],
    # Batch 14.3, decision 190: Japan, on readers of its own: --nations:jp (or jpn), its prefixes --jp: and --jpn:, its
    # own defaults, its two levels (f and m) and one it lacks (p), no mortgage term, its policy terms (the call rate
    # once), --cpi:sa, the yen as the master currency, the comparison and a base with it, all ten nations; "--jpnx"
    # names no nation.
    ["--na:jp"], ["--na:jpn"], ["--na:ca,us,gb,de,fr,pt,it,es,nl,jp"], ["--na:jp", "--jp:max:9"], ["--na:jp", "--jpn:top:2000t"],
    ["--na:jp", "--jp:d:fm"], ["--na:jp", "--jp:d:p"], ["--na:jp", "--jp:y:2,10"], ["--na:jp", "--jp:y:1,3,5,7,20"],
    ["--na:jp", "--jp:mo:var"], ["--na:jp", "--mo"], ["--na:jp", "--sp"], ["--na:jp", "--policy"],
    ["--na:jp", "--po:target,market"], ["--na:jp", "--cpi:sa"], ["--na:jp", "--inf"], ["--na:jp", "--master:jpy"],
    ["--na:us,jp", "--master:¥"], ["--na:de,jp", "--com"], ["--na:de,jp", "--com:mortgage"], ["--na:us,jp", "--com", "--base:jp"],
    ["--japa:max:6"], ["--jpnx:max:6"], ["--na:jp", "--jp:top:USD3t"], ["--na:jp,nl", "--jp:max:9", "--nl:max:6"],
    # Batch 14.3, decision 195: Australia, on readers of its own: --nations:au (or aus), its prefix --aus: alone (--au
    # is --auto-refresh, as Germany's de is --debt), its levels f and n, its four terms, no mortgage rate.
    ["--na:au"], ["--na:aus"], ["--na:ca,us,gb,de,fr,pt,it,es,nl,jp,au"], ["--na:au", "--aus:max:9"], ["--na:au", "--aus:top:3t"],
    ["--na:au", "--au:max:9"], ["--na:au", "--au:30"], ["--na:au", "--aus:d:fn"], ["--na:au", "--aus:d:p"], ["--na:au", "--aus:i:n"],
    ["--na:au", "--aus:y:2,10"], ["--na:au", "--aus:y:1,30"], ["--na:au", "--aus:mo:var"], ["--na:au", "--mo"], ["--na:au", "--sp"],
    ["--na:au", "--policy"], ["--na:au", "--po:target,market"], ["--na:au", "--cpi:sa"], ["--na:au", "--inf"],
    ["--na:au", "--master:aud"], ["--na:us,au", "--master:A$"], ["--na:jp,au", "--com"], ["--na:jp,au", "--com:mortgage"],
    ["--na:us,au", "--com", "--base:au"], ["--na:us,au", "--com", "--base:aus"], ["--austr:max:6"], ["--ausx:max:6"],
    ["--na:au", "--aus:top:USD2t"], ["--na:au,jp", "--aus:max:9", "--jp:max:6"], ["--master:AUD"], ["--master:A$"],
    # Batch 51.2, decision 199: the comparison's own measure of amounts, --compare-relative, --compare-per-capita and
    # --compare-constant, each spelled from "compare-" and a letter (at least 8 letters: --com and --compare stay the
    # comparison's), with a --no- form; the nations' where not given; % of GDP excluding the other two; greyed where it
    # changes nothing (a rate compared; GDP's % of GDP); with the comparison off, none.
    ["--com:debt", "--compare-relative"], ["--com:debt", "--compare-r"], ["--com:debt", "--comparer"], ["--com:debt", "--compare-"],
    ["--com:debt", "--compare-per-capita"], ["--com:debt", "--compare-p"], ["--com:debt", "--compare-percap"],
    ["--com:debt", "--compare-constant"], ["--com:debt", "--compare-c"], ["--com:debt", "--compare-con"],
    ["--com:debt", "-p", "--no-compare-p"], ["--com:debt", "-p", "--compare-r"], ["--com:debt", "-r", "--compare-p"],
    ["--com:debt", "-r", "--compare-c"], ["--com:debt", "--compare-r", "--compare-p"], ["--com:debt", "--compare-r", "--compare-c"],
    ["--com:debt", "--compare-p", "--compare-c"], ["--com:debt", "-p", "--con", "--no-compare-c"], ["--com:debt", "-r", "--no-compare-r"],
    ["--com:policy", "--compare-p"], ["--com:gdp", "-r", "--compare-r"], ["--com:gdp", "--compare-r", "--compare-p"],
    ["--compare-p"], ["--no-com", "--compare-r"], ["--com", "--compare"], ["--compare-r:1"], ["--com:current", "-p", "--compare-r"],
    ["--com:debt", "--yields:10", "-r", "--compare-r"], ["--com:debt", "--compare-relative", "--no-compare-relative"],
    # 25.1: the listed companies' value, at least "lis"; its measures and limits; greyed for Iceland alone; compared.
    ["--listed"], ["--lis"], ["--li"], ["--listed:1"], ["--no-listed"], ["--listed", "--no-listed", "--debt"], ["--listed", "-r"], ["--listed", "-r", "--top:300%"],
    ["--listed", "--top:300%"], ["--listed", "--own"], ["--listed", "--debt", "--own"], ["--na:is", "--listed"], ["--listed", "--cpi", "--pop"],
    # Batch 25: each nation's share prices, at least "sto"; beside one other kind of unit, refused beside two; its measures and the master.
    ["--stocks"], ["--sto"], ["--st"], ["--stocks:1"], ["--no-stocks"], ["--stocks", "--no-stocks", "--debt"], ["--stocks", "--constant"], ["--stocks", "-p"], ["--na:ca,us", "--stocks", "--master:USD"],
    ["--na:ca,us", "--stocks", "--debt", "-r", "--master:USD"], ["--stocks", "--cpi"], ["--stocks", "--fx", "--debt"], ["--stocks", "--fx", "--pop"], ["--stocks", "--fx", "--pop", "--cpi", "--debt"], ["--stocks", "--share"],
    ["--com:listed"], ["--com:lis"], ["--com:l"], ["--com:listed", "--compare-r"], ["--com:listed", "--compare-o"], ["--com:listed", "--base-total"],
    # Batch 58.1: debt and interest as % of each government's own revenue, from "own"; not with -r, -p or --constant; its limits
    # percentages; without debt or interest none; the comparison's own, from "compare-o", greyed but for debt and interest.
    ["--own"], ["--own-revenue"], ["--ownrev"], ["--ow"], ["--o"], ["--no-own"], ["--own:1"], ["--own", "--debt"], ["--own", "--no-own", "--debt"],
    ["--own", "--debt", "-r"], ["--own", "--debt", "-p"], ["--own", "--debt", "--constant"], ["--own", "--gdp"], ["--own", "--debt", "--gdp", "--pay"],
    ["--own", "--debt", "--top:500%"], ["--own", "--debt", "--top:5t"], ["--own", "--top:500%"], ["--debt", "--top:500%"], ["--own", "--debt:fpmn", "--us:top:800%"],
    ["--own", "--debt", "--master:USD"], ["--com:debt", "--compare-own-revenue"], ["--com:debt", "--compare-o"], ["--com:debt", "--own", "--debt"],
    ["--com:debt", "--own", "--debt", "--no-compare-o"], ["--com:debt", "-r", "--debt", "--compare-o"], ["--com:debt", "--compare-o", "--compare-r"],
    ["--com:debt", "--compare-o", "--compare-p"], ["--com:debt", "--compare-o", "--compare-c"], ["--com:market", "--compare-o"], ["--com:gdp", "--compare-o"],
    ["--com:10y", "--compare-o"], ["--com:current", "--compare-o"], ["--com:debt", "--compare-o", "--base-total"], ["--compare-o"],
    # Batch 51.3, decision 202: Spain's three daily terms from the Banco de España (3, 5 and 10 years): its own
    # defaults (3 and 10, the spread 10y-3y), each term alone, a term it lacks (2-year, 30-year) noted, its spreads
    # named, a spread of a term it lacks, the comparison of its 3-year with Portugal's.
    ["--na:es", "--es:y:3,5,10"], ["--na:es", "--es:y:5"], ["--na:es", "--esp:y:3"], ["--na:es", "--es:y:2,30"],
    ["--na:es", "--sp", "--es:sp:10-5"], ["--na:es", "--sp", "--es:sp:10-2"], ["--na:es", "--sp", "--es:sp:5-3,10-3"],
    ["--na:es", "--es:sp:none"], ["--na:es,pt", "--com:3y"], ["--na:es,de", "--y:3,10", "--sp"],
    # Batch 51.4 (b), decision 206: the made-up real rates, t5 to t30 (t10y read too, in any case; t3, t10m, t and tt10
    # refused); a nation's own list refusing a term it lacks (the U.S. and the UK none, Germany only t20 and t30); never
    # in a spread or the comparison; dropped by --no-yields; beside the real yields.
    ["--y:t10"], ["--y:t10y"], ["--y:T10"], ["--y:10,t10"], ["--y:t5,t7,t10,t20,t30"], ["--y:t3"], ["--y:t10m"], ["--y:t"],
    ["--y:tt10"], ["--cdn:y:t5,t7,t10"], ["--cdn:y:t30"], ["--us:y:t10"], ["--uk:y:t10"], ["--ger:y:t20,t30", "--na:de"],
    ["--ger:y:t10", "--na:de"], ["--na:fr,jp", "--y:t5,t7,t10,t20,t30"], ["--na:pt,es,it,nl,au", "--y:t5,t10"],
    ["--na:it", "--it:y:t10"], ["--na:au", "--aus:y:t20"], ["--sp:10y-t10"], ["--sp:t10-t5"], ["--us:sp:10-t10"], ["--com:t10"],
    ["--y:10,t10", "--no-y:t10"], ["--no-y:t10"], ["--y:r30,t10"], ["--na:ca,us,gb,de", "--y:r10,t10"],
    # Batch 51.6, decision 209: the second made-up real rate, i5 to i30 (i10y read too, in any case; i3, i10m, i and it10
    # refused), each nation's own list refusing a term it has no nominal yield of; never in a spread or the comparison.
    ["--y:i10"], ["--y:i10y"], ["--y:I10"], ["--y:10,t10,i10"], ["--y:i5,i7,i10,i20,i30"], ["--y:i3"], ["--y:i10m"], ["--y:i"],
    ["--y:it10"], ["--cdn:y:i5,i7,i10,i30"], ["--cdn:y:i20"], ["--us:y:i5,i7,i10,i20,i30"], ["--uk:y:i5,i10,i20"], ["--uk:y:i30"],
    ["--ger:y:i10,i30", "--na:de"], ["--na:pt,es,it,nl,au", "--y:i5,i10"], ["--na:it", "--it:y:i10"], ["--na:it", "--it:y:i5"],
    ["--na:au", "--aus:y:i20"], ["--sp:10y-i10"], ["--sp:i10-i5"], ["--us:sp:10-i10"], ["--com:i10"], ["--y:10,i10", "--no-y:i10"],
    ["--no-y:i10"], ["--y:r30,t10,i30"],
    # Batch 14.3, decision 210: Finland, as the Netherlands: --nations:fi (or fin), its prefixes --fi: and --fin:, its own
    # defaults (its variable mortgage rate), its two levels (f and m) and two it lacks (p, n), a term it lacks, t10 and
    # i10, --cpi:sa, the comparison and a base with it, all twelve nations; "--finl" and "--finx" name no nation.
    ["--na:fi"], ["--na:fin"], ["--na:ca,us,gb,de,fr,pt,it,es,nl,jp,au,fi"], ["--na:fi", "--fi:max:9"], ["--na:fi", "--fin:top:400b"],
    ["--na:fi", "--fi:d:fm"], ["--na:fi", "--fi:d:p"], ["--na:fi", "--fi:d:n"], ["--na:fi", "--fi:y:2,10"], ["--na:fi", "--fi:y:t10,i10"],
    ["--na:fi", "--fi:y:i5"], ["--na:fi", "--fi:mo:1-5"], ["--na:fi", "--fi:mo:var,over10"], ["--na:de,es,fi", "--mo:var"],
    ["--na:fi", "--mo"], ["--na:fi", "--sp"], ["--na:fi", "--policy"], ["--na:fi", "--cpi:sa"], ["--na:fi", "--inf"],
    ["--na:nl,fi", "--com"], ["--na:pt,fi", "--com:mortgage"], ["--na:us,fi", "--com", "--base:fi"],
    ["--na:fi", "--master:eur"], ["--finl:max:6"], ["--finx:max:6"], ["--na:fi", "--fi:top:USD400b"],
    ["--na:fi,nl", "--fi:max:9", "--nl:max:6"],
    # Batch 14.3, decision 211: Ireland, as Finland: --nations:ie (or irl), its prefixes --ie: and --irl:, its own
    # defaults (its 1-to-5-year and variable mortgage rates), its two levels (f and m) and two it lacks (p, n), a
    # mortgage band and a yield term it lacks, t10 and i10, --cpi:sa, the comparison and a base with it, all thirteen
    # nations; "--irel" and "--irx" name no nation.
    ["--na:ie"], ["--na:irl"], ["--na:ca,us,gb,de,fr,pt,it,es,nl,jp,au,fi,ie"], ["--na:ie", "--ie:max:9"], ["--na:ie", "--irl:top:800b"],
    ["--na:ie", "--ie:d:fm"], ["--na:ie", "--ie:d:p"], ["--na:ie", "--ie:d:n"], ["--na:ie", "--ie:y:2,10"], ["--na:ie", "--ie:y:t10,i10"],
    ["--na:ie", "--ie:y:i5"], ["--na:ie", "--ie:mo:1-5"], ["--na:ie", "--ie:mo:over10"], ["--na:ie", "--ie:mo:var,5-10"], ["--na:de,ie", "--mo:over10"],
    ["--na:ie", "--mo"], ["--na:ie", "--sp"], ["--na:ie", "--policy"], ["--na:ie", "--cpi:sa"], ["--na:ie", "--inf"],
    ["--na:nl,ie", "--com"], ["--na:pt,ie", "--com:mortgage"], ["--na:us,ie", "--com", "--base:ie"],
    ["--na:ie", "--master:eur"], ["--irel:max:6"], ["--irx:max:6"], ["--na:ie", "--ie:top:USD800b"],
    ["--na:ie,nl", "--ie:max:9", "--nl:max:6"],
    # Batch 14.3, decision 212: Denmark, as Ireland: --nations:dk (or dnk), its prefixes --dk: and --dnk:, its own
    # defaults (its mortgage rates fixed over 1 to 5 and over 10 years), its two levels (f and m) and two it lacks (p,
    # n), a yield term it lacks, t10 (none: no inflation target) and i10, its policy rates, the krone as the master and
    # in a limit by its code and its mark, the comparison and a base with it, all fourteen nations; "--denm" and
    # "--dkx" name no nation; "--de" still --debt.
    ["--na:dk"], ["--na:dnk"], ["--na:ca,us,gb,de,fr,pt,it,es,nl,jp,au,fi,ie,dk"], ["--na:dk", "--dk:max:9"], ["--na:dk", "--dnk:top:4t"],
    ["--na:dk", "--dk:d:fm"], ["--na:dk", "--dk:d:p"], ["--na:dk", "--dk:d:n"], ["--na:dk", "--dk:y:2,10"], ["--na:dk", "--dk:y:t10"],
    ["--na:dk", "--dk:y:10,t10,i10"], ["--na:dk,fi", "--y:t10"], ["--na:dk", "--dk:mo:1-5"], ["--na:dk", "--dk:mo:var,5-10"], ["--na:dk,ie", "--mo:over10"],
    ["--na:dk", "--mo"], ["--na:dk", "--sp"], ["--na:dk", "--policy"], ["--na:dk", "--po:target,market"], ["--na:dk", "--cpi:sa"],
    ["--na:nl,dk", "--com"], ["--na:pt,dk", "--com:mortgage"], ["--na:us,dk", "--com", "--base:dk"], ["--na:us,dk", "--fx"],
    ["--na:us,dk", "--master:dkk"], ["--na:us,dk", "--master:DKr"], ["--master:kr"], ["--na:us,dk", "--us:top:DKK200t"], ["--na:dk", "--dk:top:DKr4t"],
    ["--na:dk", "--dk:top:EUR500b"], ["--denm:max:6"], ["--dkx:max:6"], ["--na:dk", "--de"], ["--na:dk,nl", "--dk:max:9", "--nl:max:6"],
    # Batch 14.3, decision 215: Norway, as Denmark: --nations:no (or nor), its prefix --nor: alone (--no: would spell the
    # --no-... options), its own defaults (its floating mortgage rate), its two levels (f and m) and two it lacks (p, n),
    # a yield term it lacks, t10 (Norges Bank's target) and i10, its policy rate and no overnight rate (a note), its
    # mortgage bands, the krone as the master and in a limit by its code and its mark, the comparison and a base with it,
    # all fifteen nations; "--no:max:9" and "--norw:max:6" name no nation.
    ["--na:no"], ["--na:nor"], ["--na:ca,us,gb,de,fr,pt,it,es,nl,jp,au,fi,ie,dk,no"], ["--na:no", "--nor:max:9"], ["--na:no", "--nor:top:NKr4t"],
    ["--na:no", "--nor:d:fm"], ["--na:no", "--nor:d:p"], ["--na:no", "--nor:d:n"], ["--na:no", "--nor:y:2,10"], ["--na:no", "--nor:y:t10"],
    ["--na:no", "--nor:y:10,t10,i10"], ["--na:no,dk", "--y:t10"], ["--na:no", "--nor:mo:1-3"], ["--na:no", "--nor:mo:var,over5"],
    ["--na:no,dk", "--mo:over5"], ["--na:no", "--mo"], ["--na:no", "--sp"], ["--na:no", "--policy"], ["--na:no", "--po:market"],
    ["--na:no", "--po:target,market"], ["--na:no", "--cpi:sa"], ["--na:dk,no", "--com"], ["--na:pt,no", "--com:mortgage"],
    ["--na:us,no", "--com", "--base:no"], ["--na:us,no", "--fx"], ["--na:us,no", "--master:nok"], ["--na:us,no", "--master:NKr"],
    ["--na:us,no", "--us:top:NOK200t"], ["--na:no", "--nor:top:EUR500b"], ["--na:no", "--no:max:9"], ["--norw:max:6"],
    ["--na:no,nl", "--nor:max:9", "--nl:max:6"],
    # Decision 220: each nation's ISO three-letter code, and "usa", the U.S.' sign on cars in international traffic;
    # a one-letter sign (Germany's D) is no code.
    ["--nations:usa,can,gbr"], ["--can:top:20t"], ["--gbr:top:20t"], ["--nations:d"], ["--base:gbr", "--com"],
    # 54.13 and 54.14 (10.0): gold and silver, by code and by name; drawn without --fx too since 56.1; their own limits, plain
    # numbers; as the master and as the base; what is refused.
    ["--na:ca,xau", "--fx"], ["--na:gold,silver", "--fx"], ["--na:ca,us,xag", "--debt"], ["--na:xau"],
    ["--na:ca,us,xau", "--fx", "--xau:top:5000", "--gold:bottom:1k"], ["--na:us,xau", "--fx", "--xau:max:5"], ["--na:us,xau", "--fx", "--xau:top:USD5000"],
    ["--na:ca,us,xau", "--debt", "--master:gold"], ["--na:ca,us", "--debt", "--master:XAG"], ["--na:ca,us,xag", "--debt", "--mas:xag", "--top:XAG5b"],
    ["--na:ca,us", "--com:fx", "--base:gold"], ["--na:ca,us", "--com:debt", "--base:xag"], ["--na:ca,us", "--com:fx", "--base:gold,silver"],
    # Batch 54.1: the exchange rates compared, spelled as --fx is; with --ttm and a base; -r greyed there.
    ["--com:fx"], ["--com:f"], ["--com:fx", "--ttm", "--base:gb"], ["--com:fx", "-r"],
    # Batch 54.5 (a): the made-up real rates compared, t10y and r10y read as --yields reads them; i4 refused.
    ["--com:t10"], ["--com:i30", "--base:gb"], ["--com:t10y"], ["--com:r10y"], ["--com:i4"],
    # Batch 54.5 (b): a spread compared, spelled as --spreads spells one; a made-up leg, a repeated term and two
    # measures refused; a pair no box offers, with a base.
    ["--com:10y-2y"], ["--com:10-3m"], ["--com:10y-t10"], ["--com:2y-2y"], ["--com:10y-2y,5y-2y"],
    ["--com:7y-1m", "--base:gb"],
    # Batch 54.3: the shares of the nations' total, at least --base-t (--base and --bas stay the base nation's); refused
    # beside a base; with -r, --ttm, the population; --no-base-total.
    ["--com:debt", "--base-total"], ["--com:debt", "--base-t"], ["--com:debt", "--baset"], ["--com:debt", "--base-"],
    ["--com:debt", "--bas"], ["--com:debt", "--base-total", "--base:gb"], ["--com:debt", "--base-total", "--base"],
    ["--com:debt", "--base-total", "-r"], ["--com:pop", "--base-total", "--ttm"], ["--no-base-total"],
    # Batch 54.6: the population density compared, by three letters ("d" and "de" still the debt's), against a base, its
    # TTM change, asked for as shares (which it has none of), beside a greyed -p.
    ["--com:density"], ["--com:den"], ["--com:de"], ["--com:d"], ["--com:dx"], ["--com:density", "--base:us"], ["--com:density", "--ttm"],
    ["--com:density", "--base-total"], ["--com:density", "-p"], ["--com:density,population"],
    # 9.55: a master currency with the comparison alone drawn in it; one no chart is in.
    ["--com:fx", "--master:CAD"], ["--com:debt", "--master:CAD"], ["--com:debt", "--master:EUR"], ["-c", "--com:debt", "--master:CAD"],
    # Batches 54.17 and 54.18: --ttm on the nations' charts; the End date's exchange rates, on by default, at least "end-r"
    # ("--end" the End date still); a value refused.
    ["--ttm", "--debt", "--top:5t", "--reg:2"], ["--no-end-rates"], ["--no-end-r"], ["--end-rates"], ["--end-r"], ["--no-end-"], ["--no-end"],
    ["--end-rates:no"], ["--no-end-rates", "--end:2020"], ["--debt", "--master:usd", "--no-end-rates", "--ttm"],
    # Batch 54.37: Japan's and Australia's debt at market value, for every chart and for one nation; a nation without it.
    ["--agg:market"], ["--jp:agg:market"], ["--jpn:aggregate:gross,market"], ["--aus:agg:market,gross"], ["--agg:market,net,gross"],
    ["--jp:agg:net"], ["--uk:agg:market"], ["--cdn:agg:market"], ["--agg:mark"], ["--na:jp", "--agg:market", "--d:f"],
    ["--na:jp,au", "--jp:agg:market", "--no-debt"],
    # Batch 54.55: fifteen nations' more, the UK's three; the two comparisons, a leading part of each name, and those that still
    # mean what they meant before them (m, g, d).
    ["--uk:agg:gross,net,market"], ["--na:gb,de,ch", "--agg:gross,market"], ["--us:agg:gross,market", "-r"], ["--swe:agg:market"], ["--ch:agg:market", "--ch:d:f"], ["--na:nz", "--agg:market"],
    ["--na:is", "--is:agg:market"], ["--na:eu", "--eu:agg:market"], ["--com:market"], ["--com:mar"], ["--com:ma"], ["--com:m"], ["--com:gap"], ["--com:ga"], ["--com:g"],
    ["--com:market,gap"], ["--com:market", "--compare-relative"], ["--com:market", "--base-total"], ["--com:gap", "--base-total"], ["--com:gap", "-r"], ["--com:gap", "--base:gb"], ["--com:gap", "--ttm"],
    ["--com:gap", "--compare-relative"], ["--com:gap", "--reg"],
    # 54.38: gold and silver compared without --fx, with it, and with a metal the base.
    ["--na:ca,us,xau", "--com:fx"], ["--na:ca,us,xau,xag", "--com:fx", "--fx"], ["--na:us,xau,xag", "--com:fx", "--base:gold"],
    # Batch 14.3, decision 260: South Korea: --nations:kr (or kor, or rok), each its prefix too; its two levels (f and m)
    # and two it lacks (p, n), a yield term it lacks, t10 and i10, its policy rate and call rate, no mortgage rate, one
    # aggregate debt whatever --aggregate names, the won as the master and in a limit by its code and its sign, the
    # comparison and a base with it, all sixteen nations; "--korea:max:6" names no nation.
    ["--na:kr"], ["--na:kor"], ["--na:rok"], ["--na:ca,us,gb,de,fr,pt,it,es,nl,jp,au,fi,ie,dk,no,kr"], ["--na:kr", "--kr:max:6"],
    ["--na:kr", "--kor:max:6"], ["--na:kr", "--rok:max:6"], ["--na:kr", "--kr:d:fm"], ["--na:kr", "--kr:d:p"], ["--na:kr", "--kr:d:n"],
    ["--na:kr", "--kr:y:2,10"], ["--na:kr", "--kr:y:10,t10,i10"], ["--na:kr,dk", "--y:t10"], ["--na:kr", "--mo"], ["--na:kr", "--kr:mo:var"],
    ["--na:kr", "--sp"], ["--na:kr", "--po:target,market"], ["--na:kr", "--cpi:sa"], ["--na:kr", "--kr:agg:market"], ["--na:kr", "--agg:net"],
    ["--na:ca,us,jp,kr", "--com:debt", "--compare-relative"], ["--na:us,kr", "--com", "--base:kor"], ["--na:us,kr", "--fx"],
    ["--na:us,kr", "--master:krw"], ["--na:us,kr", "--master:\u20a9"], ["--na:us,kr", "--us:top:KRW2000t"], ["--na:kr", "--kr:top:\u20a95000t"],
    ["--na:kr", "--kr:top:USD2t"], ["--korea:max:6"], ["--na:kr,no", "--kr:max:9", "--nor:max:6"],
    # Batch 14.3, decision 264: India: --nations:in (or ind), --ind: its prefix alone ("--in" is --interest); its two levels (f
    # and p) and one it lacks (m), its yield terms and one it lacks, t10 and i10, its policy rate and call rate, its one
    # mortgage rate and one it lacks, its spreads, the rupee as the master and in a limit by its code and its sign, the
    # comparison and a base with it, all seventeen nations; "--india:max:9" names no nation.
    ["--na:in"], ["--na:ind"], ["--na:ca,us,gb,de,fr,pt,it,es,nl,jp,au,fi,ie,dk,no,kr,in"], ["--na:in", "--ind:max:9"], ["--na:in", "--in:max:9"],
    ["--ind"], ["--na:in", "--in"], ["--na:in", "--ind:d:f"], ["--na:in", "--d:f"], ["--na:in", "--ind:y:2,10"], ["--na:in", "--ind:y:10,t10,i10"],
    ["--na:in,dk", "--y:t10"], ["--na:in", "--mo"], ["--na:in", "--ind:mo:var"], ["--na:in", "--sp"], ["--na:in", "--po:target,market"],
    ["--na:in", "--cpi:sa"], ["--na:in", "--ind:agg:market"], ["--na:in", "--agg:market"], ["--na:ca,us,kr,in", "--com:debt", "--compare-relative"],
    ["--na:us,in", "--com", "--base:in"], ["--na:us,in", "--fx"], ["--na:us,in", "--master:inr"], ["--na:us,in", "--master:\u20b9"],
    ["--na:us,in", "--us:top:INR3000t"], ["--na:in", "--ind:top:\u20b9500t"], ["--na:in", "--ind:top:USD5t"], ["--india:max:9"],
    ["--na:in,kr", "--ind:max:9", "--kr:max:6"], ["--na:in", "--ind:d:fp"], ["--na:in", "--ind:d:m"], ["--na:in", "--ind:mo:new"], ["--mo:new"],
    ["--na:in", "--ind:y:1,2,3,5,7,10,20,30"], ["--na:in", "--ind:y:6m"], ["--na:in", "--ind:sp:10-2,30-2"], ["--na:in", "--ind:y:t5,t30,i20"],
    # Batch 14.3, decisions 271 and 272: China: --nations:cn (or chn), --cn: and --chn:, its prefixes alone; its two levels (f
    # and m) and one it lacks (p); its yield terms, those less later inflation, and what it lacks (20, t10, i30); its lending
    # rate, no overnight rate, no mortgage rate; its two aggregate debts, the official one and the IMF's estimate (imf), one
    # it lacks (net), and imf for a nation without it; the yuan as the master and in a limit by its code and its sign; the
    # comparison and a base with it, all eighteen nations; "--china:max:6" names no nation.
    ["--na:cn"], ["--na:chn"], ["--na:ca,us,gb,de,fr,pt,it,es,nl,jp,au,fi,ie,dk,no,kr,in,cn"], ["--na:cn", "--cn:max:6"], ["--na:cn", "--chn:max:6"],
    ["--cn"], ["--chn"], ["--na:cn", "--cn:d:f"], ["--na:cn", "--cn:d:fm"], ["--na:cn", "--d:m"], ["--na:cn", "--cn:d:p"], ["--na:cn", "--cn:y:3m,6m,1,2,3,5,7,10,30"],
    ["--na:cn", "--cn:y:20"], ["--na:cn", "--cn:y:10,i5,i7,i10"], ["--na:cn", "--cn:y:t10"], ["--na:cn", "--cn:y:i30"], ["--na:cn", "--y:t10,i30"],
    ["--na:cn", "--po:target,market"], ["--na:cn", "--cn:po:target"], ["--na:cn", "--mo"], ["--na:cn", "--cn:mo:var"], ["--na:cn", "--cpi:sa"],
    ["--na:cn", "--agg:imf"], ["--na:cn", "--agg:gross,imf"], ["--na:cn", "--cn:agg:imf"], ["--na:cn", "--cn:agg:net"], ["--na:us,cn", "--us:agg:imf"], ["--agg:imf"],
    ["--na:gb,jp,cn", "--agg:gross,net,market,imf"], ["--na:cn", "--cn:sp:10-2,30-10"], ["--na:cn", "--sp"], ["--na:us,cn", "--com:policy"],
    ["--na:ca,us,in,cn", "--com:debt", "--compare-relative"], ["--na:us,cn", "--com", "--base:cn"], ["--na:us,cn", "--fx"], ["--na:us,cn", "--master:cny"],
    ["--na:us,cn", "--master:cn\u00a5"], ["--na:us,cn", "--master:\u00a5"], ["--na:us,cn", "--us:top:CNY300t"], ["--na:cn", "--cn:top:cn\u00a5200t"],
    ["--na:cn", "--cn:top:\u00a5200t"], ["--na:cn", "--cn:top:USD20t"], ["--china:max:6"],
    # Batch 14.3: Mexico: --nations:mx (or mex), --mx: and --mex:, its prefixes alone; its two levels, federal (f) and the states
    # and municipalities (p, or n, all but the federal), and one it lacks (m); its yield terms, real ones and made-up ones,
    # and what it lacks (7, r5, t10, i7); its own spread; its one mortgage term, the U.S.' too; its target and overnight rate;
    # the peso as the master and in a limit by its code and its sign; the comparison and a base with it, its interest's
    # among them, all nineteen nations; "--mexico:max:12" names no nation.
    ["--na:mx"], ["--na:mex"], ["--na:ca,us,gb,de,fr,pt,it,es,nl,jp,au,fi,ie,dk,no,kr,in,cn,mx"], ["--na:mx", "--mx:max:12"], ["--na:mx", "--mex:max:12"],
    ["--mx"], ["--mex"], ["--na:mx", "--mx:d:f"], ["--na:mx", "--mx:d:fp"], ["--na:mx", "--d:n"], ["--na:mx", "--mx:d:m"], ["--na:mx", "--mx:y:1m,3m,6m,1,2,3,5,10,20,30"],
    ["--na:mx", "--mx:y:7"], ["--na:mx", "--mx:y:r10,r20,r30"], ["--na:mx", "--mx:y:r5"], ["--na:mx", "--mx:y:t5,i5,i10,i20,i30"], ["--na:mx", "--mx:y:t10"],
    ["--na:mx", "--mx:y:i7"], ["--na:mx", "--y:t5,i30"], ["--na:mx", "--sp"], ["--na:mx", "--mx:sp:10-1,30-10"], ["--na:mx", "--mo"], ["--na:mx", "--mx:mo:15"],
    ["--na:mx", "--mx:mo:30"], ["--na:us,mx", "--mo:15"], ["--na:us,mx", "--us:mo:15"], ["--na:mx", "--po:target,market"], ["--na:mx", "--mx:po:market"],
    ["--na:mx", "--cpi:sa"], ["--na:mx", "--agg:net"], ["--na:us,mx", "--com:10y-1y"], ["--na:us,mx", "--com:mortgage"], ["--na:ca,us,mx", "--com:interest", "--compare-relative"],
    ["--na:us,mx", "--com", "--base:mx"], ["--na:us,mx", "--fx"], ["--na:us,mx", "--master:mxn"], ["--na:us,mx", "--master:mx$"], ["--na:us,mx", "--us:top:MXN900t"],
    ["--na:mx", "--mx:top:mx$50t"], ["--na:mx", "--mx:top:$50t"], ["--na:mx", "--mx:top:USD3t"], ["--mexico:max:12"],
    # Its public sector's debt (decision 274): beside general government's, alone, refused for a nation without it, its own only.
    ["--na:mx", "--agg:public"], ["--na:mx", "--mx:agg:gross,public"], ["--na:mx", "--mx:agg:imf"], ["--na:us,mx", "--us:agg:public"], ["--na:cn", "--cn:agg:public"],
    ["--na:cn,mx", "--agg:gross,imf,public"], ["--agg:public"],
    # Batch 55, 10.15 (decisions 278 to 281): the saved files' settings: a word, in either case or a leading part, another
    # refused; a text, its commas and spaces encoded or typed as they are, "none" no text, too long or of two lines refused.
    ["--set:png-compression=0"], ["--set:png-compression=10"], ["--set:jpg-q=49"], ["--set:picture-scale=1.5,picture-dpi=300"], ["--set:pdf-page=A4"],
    ["--set:pdf-page=let,pdf-holds=pic"], ["--set:pdf-page=legal"], ["--set:background=t"], ["--set:watermark=Draft"], ["--set:watermark=NONE"],
    ["--set:watermark=Draft%2C%20copy%20%3D%2050%20%25"], ["--set:watermark=50 % off"], ["--set:watermark=Draft, copy"], ["--set:watermark=a%0Ab"],
    ["--set:watermark=" + "x" * 201], ["--set:watermark-place=top"], ["--set:watermark-place=TOP_LEFT", "--set:watermark-sh=b"], ["--set:file-title=own"],
    ["--set:file-title=none,file-author=A.%20B.,file-time=in"], ["--set:file=out"],
    # And --about-file:FILE, at least "ab".
    ["--about-file:rates_us.png"], ["--ab:C:/charts/rates us.pdf"], ["--about-file:"], ["--about-file"], ["--a:x.png"], ["--us:ab:x.png"], ["--no-about-file"],
    # 54.50: a tolerance with the comparison's curves alone to fit, the default's own 0.3 typed among them (``check_round_trip`` writes such lines back).
    ["--na:us,jp", "--com:fx", "--base:jp", "--reg:3", "-s:2010"], ["--com:debt", "--reg:0.3"], ["--com:pop", "--reg:2", "--no-da", "--no-pro"],
    # Batch 14.3: South Africa: --nations:za (or zaf), --za: and --zaf:, its prefixes alone; its yield terms and what it lacks (2, r10,
    # t5, i5); its own spread; no level of government, its own refused, every chart's left to the others; its two debts, general
    # government's refused for a nation whose gross is that already; the prime rate, its one term, a margin on it, and what it lacks
    # (30, the tracker); its policy rate and money market rate; the rand as the master and in a limit by its code and its sign, R,
    # in either case, and what only begins with it (Rs, R$, "rand"); the comparison and a base with it, all twenty nations; its name
    # in full, and "--sou", which is South Korea's too.
    ["--na:za"], ["--na:zaf"], ["--na:ca,us,gb,de,fr,pt,it,es,nl,jp,au,fi,ie,dk,no,kr,in,cn,mx,za"], ["--na:za", "--za:max:12"], ["--na:za", "--zaf:max:12"],
    ["--za:max:12"], ["--za"], ["--zaf"], ["--na:za", "--za:y:3m,10"], ["--na:za", "--za:y:t10,i10"], ["--na:za", "--za:y:2"], ["--na:za", "--za:y:r10"],
    ["--na:za", "--za:y:t5"], ["--na:za", "--za:y:i5"], ["--na:za", "--sp"], ["--na:za", "--za:sp:10-3m"], ["--na:za", "--za:sp:10-2"], ["--na:za", "--za:d:f"],
    ["--na:za", "--d:f"], ["--na:ca,za", "--d:fp"], ["--na:za", "--agg:general"], ["--na:za", "--za:agg:gross,general"], ["--na:za", "--za:agg:public"],
    ["--na:us,za", "--us:agg:general"], ["--agg:general"], ["--na:cn,mx,za", "--agg:gross,imf,public,general"], ["--na:za", "--mo"], ["--na:za", "--mo:prime"],
    ["--na:ca,us,za", "--prime:0.5"], ["--na:za", "--za:prime:-0.5"], ["--na:za", "--za:mo:30"], ["--na:za", "--mo:5"], ["--na:za", "--za:tracker:1"],
    ["--na:za", "--po:target,market"], ["--na:za", "--za:po:market"], ["--na:za", "--cpi:sa"], ["--na:us,za", "--com:debt"], ["--na:us,za", "--com:mortgage"],
    ["--na:us,za", "--com", "--base:za"], ["--na:us,za", "--fx"], ["--na:us,za", "--master:zar"], ["--na:us,za", "--master:R"], ["--na:us,za", "--master:r"],
    ["--na:us,za", "--master:rand"], ["--na:us,za", "--us:top:ZAR900t"], ["--na:za", "--za:top:R5t"], ["--na:za", "--za:top:r5t"], ["--na:za", "--za:top:R 5t"],
    ["--na:za", "--za:top:Rs5t"], ["--na:za", "--za:top:R$5t"], ["--na:za", "--za:top:R150%", "-r"], ["--na:za", "--za:top:USD300b"], ["--south-africa"], ["--sou"],
    ["--south-africa:max:12"],
    # 54.54: the exchange rates adjusted for inflation, --fx's one value, which turns it on; and compared, a measure of its own.
    ["--fx:real"], ["--fx:REAL"], ["--f:real"], ["--fx:"], ["--fx:nominal"], ["--no-fx:real"], ["--us:fx:real"], ["--fx", "--fx:real"], ["--fx:real", "--no-fx"],
    ["--na:ca,us,xau", "--fx:real"], ["--fx:real", "--constant", "--debt"], ["--fx:real", "--ttm"], ["--fx:real", "--master:USD"], ["--fx:real", "--cpi", "--debt"],
    ["--com:rfx"], ["--com:rf"], ["--com:r"], ["--com:fx,rfx"], ["--com:rfx", "--base:jp"], ["--com:rfx", "--base:gold", "--ttm"], ["--com:rfx", "--fx"],
    # Batch 14.3: Brazil: --nations:br (or bra), --br: and --bra:, its prefixes alone; its yield terms and what it lacks (3m, 7, t5, t10);
    # its spreads; its levels, f and p, n and s in p's place; its two debts, the central bank's refused for a nation without it;
    # its home loans, the term it shares with India, and another's; its Selic; the real as the master and in a limit by its code and its
    # sign, R$, in either case, beside the rand's R, which begins it, and what is neither; the comparison and a base with it, all
    # twenty-one nations; its name in full, and a leading part of it.
    ["--na:br"], ["--na:bra"], ["--na:BRA"], ["--na:ca,us,gb,de,fr,pt,it,es,nl,jp,au,fi,ie,dk,no,kr,in,cn,mx,za,br"], ["--na:br", "--br:max:16"], ["--na:br", "--bra:max:16"],
    ["--br:max:16"], ["--br"], ["--bra"], ["--na:br", "--br:y:1,2,5,10"], ["--na:br", "--br:y:r5,r10,r20,r30"], ["--na:br", "--br:y:i5,i10"], ["--na:br", "--br:y:3m"],
    ["--na:br", "--br:y:7"], ["--na:br", "--br:y:t5"], ["--na:br", "--br:y:t10"], ["--na:br", "--y:3m,10"], ["--na:br", "--sp"], ["--na:br", "--br:sp:10-1"], ["--na:br", "--br:sp:10-3m"],
    ["--na:br", "--d:f"], ["--na:br", "--br:d:fp"], ["--na:br", "--br:d:n"], ["--na:br", "--br:d:s"], ["--na:ca,br", "--d:fp"], ["--na:br", "--agg:bcb"], ["--na:br", "--br:agg:gross,bcb"],
    ["--na:br", "--br:agg:net"], ["--na:us,br", "--us:agg:bcb"], ["--agg:bcb"], ["--na:mx,za,br", "--agg:gross,public,general,bcb"], ["--na:br", "--mo"], ["--na:br", "--mo:new"],
    ["--na:in,br", "--mo:new"], ["--na:br", "--br:mo:30"], ["--na:br", "--br:prime:0.5"], ["--na:br", "--po:target,market"], ["--na:br", "--br:po:market"], ["--na:br", "--cpi:sa"],
    ["--na:us,br", "--com:debt"], ["--na:in,br", "--com:mortgage"], ["--na:us,br", "--com", "--base:br"], ["--na:us,br", "--com:rfx", "--base:br"], ["--na:us,br", "--fx"],
    ["--na:us,za,br", "--master:brl"], ["--na:us,za,br", "--master:R$"], ["--na:us,za,br", "--master:r$"], ["--na:us,za,br", "--master:R"], ["--na:us,za,br", "--master:real"],
    ["--na:za,br", "--br:top:R$5t"], ["--na:za,br", "--br:top:r$5t"], ["--na:za,br", "--br:top:R5t"], ["--na:za,br", "--za:top:R$5t"], ["--na:br", "--br:top:R$ 5t"], ["--na:br", "--br:top:BRL5t"],
    ["--na:br", "--br:top:$5t"], ["--na:br", "--br:top:R$$5t"], ["--na:br", "--br:top:R$150%", "-r"], ["--na:br", "--br:top:USD3t"], ["--brazil"], ["--braz"], ["--brazil:max:12"],
    # A limit that is a currency's mark alone, what PowerShell hands on of an unquoted R$120t: refused in words.
    ["--na:br", "--br:top:R"], ["--na:br", "--br:top:R$"], ["--us:top:USD"], ["--bottom:C$"],
    # Batch 14.3: Switzerland: --nations:ch (or che), --ch: and --che:, its prefixes alone; its yield terms and what it lacks (3m, 6m,
    # r10, t10, i30); its spreads; its levels, all four; a debt it has no second of; its mortgage terms, three of them the UK's too, its
    # own 10f, and another's; no overnight rate; the franc as the master and in a limit by its code, in either case, and what is
    # neither; the comparison and a base with it, all twenty-two nations; its name in full, and a leading part of it.
    ["--na:ch"], ["--na:che"], ["--na:CHE"], ["--na:ca,us,gb,de,fr,pt,it,es,nl,jp,au,fi,ie,dk,no,kr,in,cn,mx,za,br,ch"], ["--na:ch", "--ch:max:4"], ["--na:ch", "--che:max:4"], ["--na:ch", "--ch:min:-1"],
    ["--ch:max:4"], ["--ch"], ["--che"], ["--na:ch", "--ch:y:1,2,3,5,7,10,20,30"], ["--na:ch", "--ch:y:i5,i7,i10,i20"], ["--na:ch", "--ch:y:3m"], ["--na:ch", "--ch:y:r10"],
    ["--na:ch", "--ch:y:t10"], ["--na:ch", "--ch:y:i30"], ["--na:ch", "--y:3m,10"], ["--na:ch", "--sp"], ["--na:ch", "--ch:sp:30-10"], ["--na:ch", "--ch:sp:10-3m"],
    ["--na:ch", "--d:f"], ["--na:ch", "--ch:d:fpm"], ["--na:ch", "--ch:d:n"], ["--na:ch", "--ch:d:s"], ["--na:ca,ch", "--d:fpmn"], ["--na:ch", "--ch:agg:net"], ["--na:ch", "--ch:agg:gross"],
    ["--na:ch", "--mo"], ["--na:ch", "--mo:10f"], ["--na:ch", "--mo:var,2f,3f,5f,10f"], ["--na:gb,ch", "--mo:2f,5f,10f"], ["--na:gb", "--uk:mo:10f"], ["--na:ch", "--ch:mo:svr"],
    ["--na:ch", "--ch:mo:10"], ["--na:ch", "--ch:mo:30"], ["--na:ch", "--po:target,market"], ["--na:ch", "--ch:po:market"], ["--na:ch", "--cpi:sa"],
    ["--na:us,ch", "--com:debt"], ["--na:gb,ch", "--com:mortgage"], ["--na:us,ch", "--com:t10"], ["--na:us,ch", "--com", "--base:ch"], ["--na:us,ch", "--com:rfx", "--base:che"], ["--na:us,ch", "--fx"],
    ["--na:us,ch", "--master:chf"], ["--na:us,ch", "--master:CHF"], ["--na:us,ch", "--master:franc"], ["--na:us,ch", "--master:Fr"],
    ["--na:ch", "--ch:top:CHF1t"], ["--na:ch", "--ch:top:chf900b"], ["--na:ch", "--ch:top:CHF 1t"], ["--na:ch", "--ch:top:CHF"], ["--na:ch", "--ch:top:$1t"], ["--na:ch", "--ch:top:Fr1t"],
    # Batch 14.3: Sweden: --nations:se (or swe), --swe: its prefix alone, --se: --settings'; its yield terms and what it lacks (1y, 3, 20,
    # 30, r10, t20); its spreads; its levels, two; a debt it has no second of; its mortgage terms, and another's; its overnight rate;
    # the krona as the master and in a limit, by its mark and its code, in either case, and what is neither; the comparison and a base
    # with it, all twenty-three nations; its name in full, and a leading part of it.
    ["--na:se"], ["--na:swe"], ["--na:SE"], ["--na:ca,us,gb,de,fr,pt,it,es,nl,jp,au,fi,ie,dk,no,kr,in,cn,mx,za,br,ch,se"], ["--na:se", "--swe:max:4"], ["--na:swe", "--swe:max:4"], ["--na:se", "--se:max:4"], ["--na:se", "--swe:min:-1"],
    ["--swe:max:4"], ["--swe"], ["--se"], ["--na:se", "--swe:y:1m,3m,6m,2,5,7,10"], ["--na:se", "--swe:y:t5,t7,t10"], ["--na:se", "--swe:y:i5,i7,i10"], ["--na:se", "--swe:y:1"],
    ["--na:se", "--swe:y:3"], ["--na:se", "--swe:y:20"], ["--na:se", "--swe:y:r10"], ["--na:se", "--swe:y:t20"], ["--na:se", "--y:3m,30"], ["--na:se", "--sp"], ["--na:se", "--swe:sp:10-2"], ["--na:se", "--swe:sp:10-3m"],
    ["--na:se", "--d:f"], ["--na:se", "--swe:d:fm"], ["--na:se", "--swe:d:p"], ["--na:se", "--swe:d:s"], ["--na:ca,se", "--d:fpmn"], ["--na:se", "--swe:agg:net"], ["--na:se", "--swe:agg:gross"],
    ["--na:se", "--mo"], ["--na:se", "--mo:var"], ["--na:se", "--mo:var,1-5,5-10"], ["--na:se", "--swe:mo:over10"], ["--na:se", "--swe:mo:svr"], ["--na:se", "--swe:mo:30"],
    ["--na:se", "--po:target,market"], ["--na:se", "--swe:po:market"], ["--na:se", "--cpi:sa"],
    ["--na:us,se", "--com:debt"], ["--na:no,se", "--com:mortgage"], ["--na:us,se", "--com:t10"], ["--na:us,se", "--com", "--base:se"], ["--na:us,se", "--com:rfx", "--base:swe"], ["--na:us,se", "--fx"],
    ["--na:us,se", "--master:sek"], ["--na:us,se", "--master:SEK"], ["--na:us,se", "--master:SKr"], ["--na:us,se", "--master:skr"], ["--na:us,se", "--master:kr"], ["--na:us,se", "--master:krona"],
    ["--na:se", "--swe:top:SKr8t"], ["--na:se", "--swe:top:sek900b"], ["--na:se", "--swe:top:SEK 1t"], ["--na:se", "--swe:top:SKr"], ["--na:se", "--swe:top:$1t"], ["--na:se", "--swe:top:kr1t"],
    ["--na:se", "--swe:top:SKr50%", "-r"], ["--na:se", "--swe:top:USD1t"], ["--sweden"], ["--swed"], ["--sweden:max:4"],
    # Batch 14.3: New Zealand: --nations:nz (or nzl), each its prefix too; its yield terms and what it lacks (1y, 2, 30, r10, t5); its one
    # spread; its levels, two; a debt it has no second of; a mortgage rate, which it has none of; its money market rate; its dollar as the
    # master and in a limit, by its mark and its code, in either case, and what is neither ("$" alone the U.S. dollar's); the comparison and
    # a base with it, all twenty-four nations; its name in full, a leading part of it, and "--new", a mortgage term's name.
    ["--na:nz"], ["--na:nzl"], ["--na:NZ"], ["--na:ca,us,gb,de,fr,pt,it,es,nl,jp,au,fi,ie,dk,no,kr,in,cn,mx,za,br,ch,se,nz"], ["--na:nz", "--nz:max:4"], ["--na:nzl", "--nzl:max:4"], ["--na:nz", "--nz:min:-1"],
    ["--nz:max:4"], ["--nz"], ["--nzl"], ["--na:nz", "--nz:y:3m,10"], ["--na:nz", "--nz:y:t10"], ["--na:nz", "--nz:y:i10"], ["--na:nz", "--nz:y:1"],
    ["--na:nz", "--nz:y:2"], ["--na:nz", "--nz:y:30"], ["--na:nz", "--nz:y:r10"], ["--na:nz", "--nz:y:t5"], ["--na:nz", "--y:3m,30"], ["--na:nz", "--sp"], ["--na:nz", "--nz:sp:10-3m"], ["--na:nz", "--nz:sp:10-2"],
    ["--na:nz", "--d:f"], ["--na:nz", "--nz:d:fm"], ["--na:nz", "--nz:d:p"], ["--na:nz", "--nz:d:s"], ["--na:ca,nz", "--d:fpmn"], ["--na:nz", "--nz:agg:net"], ["--na:nz", "--nz:agg:gross"],
    ["--na:nz", "--mo"], ["--na:nz", "--nz:mo:var"], ["--na:nz", "--mo:30"], ["--na:nz", "--po:target,market"], ["--na:nz", "--nz:po:market"], ["--na:nz", "--cpi:sa"],
    ["--na:us,nz", "--com:debt"], ["--na:us,nz", "--com:mortgage"], ["--na:us,nz", "--com:t10"], ["--na:us,nz", "--com", "--base:nz"], ["--na:us,nz", "--com:rfx", "--base:nzl"], ["--na:us,nz", "--fx"],
    ["--na:us,nz", "--master:nzd"], ["--na:us,nz", "--master:NZD"], ["--na:us,nz", "--master:NZ$"], ["--na:us,nz", "--master:nz$"], ["--na:us,nz", "--master:nz"], ["--na:us,nz", "--master:kiwi"],
    ["--na:nz", "--nz:top:NZ$500b"], ["--na:nz", "--nz:top:nzd500b"], ["--na:nz", "--nz:top:NZD 1t"], ["--na:nz", "--nz:top:NZ$"], ["--na:nz", "--nz:top:$1t"], ["--na:nz", "--nz:top:A$1t"],
    ["--na:nz", "--nz:top:NZ$50%", "-r"], ["--na:nz", "--nz:top:USD1t"], ["--new-zealand"], ["--new-z"], ["--new"], ["--new-zealand:max:4"],
    # Batch 14.3: Iceland: --nations:is (or isl), each its prefix too, "--i" and "--in" being other options'; its yield terms and what
    # it lacks (the 10-year, shared with other nations' and its own); no spread but one typed; its levels, two; a debt it has no second
    # of; no mortgage rate; its overnight rate; its krónur as the master and in a limit, by their mark and code, in either case, and what
    # is neither; the comparison and a base with it, all twenty-five nations; its name in full and a leading part of it.
    ["--na:is"], ["--na:isl"], ["--na:IS"], ["--na:ca,us,gb,de,fr,pt,it,es,nl,jp,au,fi,ie,dk,no,kr,in,cn,mx,za,br,ch,se,nz,is"], ["--na:is", "--is:max:4"], ["--na:isl", "--isl:max:4"], ["--na:is", "--is:min:-1"],
    ["--is:max:4"], ["--is"], ["--isl"], ["--na:is", "--is:y:5,r10"], ["--na:is", "--is:y:r10"], ["--na:is", "--is:y:t5"], ["--na:is", "--is:y:i5"], ["--na:is", "--is:y:10"], ["--na:is", "--y:10"], ["--na:is", "--y:5,10"],
    ["--na:us,is", "--y:10"], ["--na:is", "--is:y:2"], ["--na:is", "--is:y:t10"], ["--na:is", "--is:y:3m"], ["--na:is", "--sp"], ["--na:is", "--is:sp:5-r10"], ["--na:is", "--is:sp:10-2"],
    ["--na:is", "--d:f"], ["--na:is", "--is:d:fm"], ["--na:is", "--is:d:p"], ["--na:is", "--is:d:s"], ["--na:ca,is", "--d:fpmn"], ["--na:is", "--is:agg:net"], ["--na:is", "--is:agg:gross"],
    ["--na:is", "--mo"], ["--na:is", "--is:mo:var"], ["--na:is", "--mo:30"], ["--na:is", "--po:target,market"], ["--na:is", "--is:po:market"], ["--na:is", "--cpi:sa"], ["--na:is", "--i"], ["--na:is", "--in"], ["--na:is", "--inf"],
    ["--na:us,is", "--com:debt"], ["--na:us,is", "--com:mortgage"], ["--na:us,is", "--com:10y"], ["--na:us,is", "--com:r10"], ["--na:us,is", "--com", "--base:is"], ["--na:us,is", "--com:rfx", "--base:isl"], ["--na:us,is", "--fx"],
    ["--na:us,is", "--master:isk"], ["--na:us,is", "--master:ISK"], ["--na:us,is", "--master:IKr"], ["--na:us,is", "--master:ikr"], ["--na:us,is", "--master:is"], ["--na:us,is", "--master:kr"],
    ["--na:is", "--is:top:IKr6t"], ["--na:is", "--is:top:isk6t"], ["--na:is", "--is:top:ISK 6t"], ["--na:is", "--is:top:IKr"], ["--na:is", "--is:top:$20b"], ["--na:is", "--is:top:NKr6t"],
    ["--na:is", "--is:top:IKr50%", "-r"], ["--na:is", "--is:top:USD20b"], ["--iceland"], ["--ice"], ["--iceland:max:4"],
    # Batch 14.3: the European Union: --nations:eu (or eu27), each its prefix too, no option beginning so; its one yield, less the
    # euro area's target and less later inflation, and what it lacks; the euro area's policy rate and overnight rate, its own list and one for
    # every chart; no mortgage rate, no spread; its levels, three,
    # and the state and local ones together; one debt; its limits in euros and in dollars; the comparison and a base with it, the total with
    # a member and without; all twenty-six nations; its name in full and a leading part of it.
    ["--na:eu"], ["--na:eu27"], ["--na:EU"], ["--na:ca,us,gb,de,fr,pt,it,es,nl,jp,au,fi,ie,dk,no,kr,in,cn,mx,za,br,ch,se,nz,is,eu"], ["--na:eu", "--eu:max:4"], ["--na:eu27", "--eu27:max:4"], ["--na:eu", "--eu:min:-1"],
    ["--eu:max:4"], ["--eu"], ["--eu27"], ["--na:eu", "--eu:y:10"], ["--na:eu", "--eu:y:10,i10"], ["--na:eu", "--eu:y:i10"], ["--na:eu", "--eu:y:t10"], ["--na:eu", "--eu:y:5"], ["--na:eu", "--y:5,10"], ["--na:eu", "--y:5"],
    ["--na:eu", "--po"], ["--na:eu", "--po:market"], ["--na:us,eu", "--po:target,market"], ["--na:eu", "--eu:po:target"], ["--na:eu", "--eu:po:market"], ["--na:eu", "--eu:po:none"], ["--na:us,eu", "--eu:po:none"], ["--na:us,eu", "--us:po:market"],
    ["--na:eu", "--mo"], ["--na:eu", "--eu:mo:var"], ["--na:eu", "--sp"], ["--na:eu", "--eu:sp:10-2"], ["--na:eu", "--inf"], ["--na:eu", "--cpi:sa"],
    ["--na:eu", "--d:f"], ["--na:eu", "--eu:d:fpm"], ["--na:eu", "--eu:d:n"], ["--na:eu", "--eu:d:s"], ["--na:eu", "--eu:agg:net"], ["--na:eu", "--eu:agg:gross"],
    ["--na:eu", "--eu:top:30t"], ["--na:eu", "--eu:top:€30t"], ["--na:eu", "--eu:top:USD30t"], ["--na:eu", "--eu:top:120%", "-r"],
    ["--na:us,eu", "--com:debt"], ["--na:us,eu", "--com:policy"], ["--na:us,eu", "--com:t10"], ["--na:us,eu", "--com:policy", "--base:eu"], ["--na:us,eu", "--com:mortgage"], ["--na:us,eu", "--com", "--base:eu"], ["--na:us,eu", "--com", "--base:eu27"], ["--na:us,de,eu", "--com:gdp", "--base-total"],
    ["--na:us,eu", "--com:gdp", "--base-total"], ["--na:us,eu", "--master:eur"], ["--na:us,eu", "--master:eu"], ["--european-union"], ["--eur"], ["--european-union:max:4"],
    # Batch 14.3: Poland, Czechia, Hungary and Romania: --nations:pl (or pol), cz (cze), hu (hun), ro (rou), each its prefix too, but "pol",
    # --policy's in a prefix; their yields and what each lacks, their spreads, two levels, one debt, their mortgage rates and one each lacks; their
    # overnight rates; each one's money as the master and in a limit, by its mark and its code, in either case, and what is neither; the
    # comparison and a base with each; each name in full and its first four letters; the four at once; all thirty nations.
    ["--na:pl"], ["--na:pol"], ["--na:PL"], ["--na:pl", "--pl:max:8"], ["--na:pl", "--pol:max:8"], ["--na:pl", "--pl:min:-1"], ["--pl:max:8"], ["--pl"],
    ["--na:pl", "--pl:y:10"], ["--na:pl", "--pl:y:10,t10,i10"], ["--na:pl", "--pl:y:5"], ["--na:pl", "--pl:y:r10"], ["--na:pl", "--pl:y:t5"], ["--na:pl", "--y:3m,30"], ["--na:pl", "--sp"], ["--na:pl", "--pl:sp:10-2"],
    ["--na:pl", "--d:f"], ["--na:pl", "--pl:d:fm"], ["--na:pl", "--pl:d:p"], ["--na:pl", "--pl:d:s"], ["--na:pl", "--pl:agg:net"], ["--na:pl", "--mo"], ["--na:pl", "--mo:var,1-5"], ["--na:pl", "--pl:mo:5-10"],
    ["--na:pl", "--po:target,market"], ["--na:pl", "--pl:po:market"], ["--na:pl", "--pl:po:none"], ["--na:pl", "--cpi:sa"], ["--na:us,pl", "--master:pln"], ["--na:us,pl", "--master:zł"], ["--na:us,pl", "--master:ZŁ"],
    ["--na:pl", "--pl:top:zł3t"], ["--na:pl", "--pl:top:pln900b"], ["--na:pl", "--pl:top:PLN 1t"], ["--na:pl", "--pl:top:zł"], ["--na:pl", "--pl:top:€1t"], ["--na:pl", "--pl:top:zł50%", "-r"],
    ["--na:us,pl", "--com", "--base:pl"], ["--na:us,pl", "--com:rfx", "--base:pol"], ["--poland"], ["--pola"], ["--poland:max:8"],
    ["--na:cz"], ["--na:cze"], ["--na:CZ"], ["--na:cz", "--cz:max:8"], ["--na:cz", "--cze:max:8"], ["--na:cz", "--cz:min:-1"], ["--cz:max:8"], ["--cz"], ["--cze"],
    ["--na:cz", "--cz:y:10"], ["--na:cz", "--cz:y:10,t10,i10"], ["--na:cz", "--cz:y:5"], ["--na:cz", "--cz:y:r10"], ["--na:cz", "--cz:y:t5"], ["--na:cz", "--y:3m,30"], ["--na:cz", "--sp"], ["--na:cz", "--cz:sp:10-2"],
    ["--na:cz", "--d:f"], ["--na:cz", "--cz:d:fm"], ["--na:cz", "--cz:d:p"], ["--na:cz", "--cz:d:s"], ["--na:cz", "--cz:agg:net"], ["--na:cz", "--mo"], ["--na:cz", "--mo:var,1-5,5-10,over10"], ["--na:cz", "--cz:mo:svr"],
    ["--na:cz", "--po:target,market"], ["--na:cz", "--cz:po:market"], ["--na:cz", "--cz:po:none"], ["--na:cz", "--cpi:sa"], ["--na:us,cz", "--master:czk"], ["--na:us,cz", "--master:Kč"], ["--na:us,cz", "--master:kč"],
    ["--na:cz", "--cz:top:Kč4t"], ["--na:cz", "--cz:top:czk900b"], ["--na:cz", "--cz:top:CZK 1t"], ["--na:cz", "--cz:top:Kč"], ["--na:cz", "--cz:top:€1t"], ["--na:cz", "--cz:top:Kč50%", "-r"],
    ["--na:us,cz", "--com", "--base:cz"], ["--na:us,cz", "--com:rfx", "--base:cze"], ["--czechia"], ["--czec"], ["--czechia:max:8"],
    ["--na:hu"], ["--na:hun"], ["--na:HU"], ["--na:hu", "--hu:max:8"], ["--na:hu", "--hun:max:8"], ["--na:hu", "--hu:min:-1"], ["--hu:max:8"], ["--hu"], ["--hun"],
    ["--na:hu", "--hu:y:3m,6m,1,3,5,10,20"], ["--na:hu", "--hu:y:t5,t10,t20,i5,i10,i20"], ["--na:hu", "--hu:y:2"], ["--na:hu", "--hu:y:30"], ["--na:hu", "--hu:y:r10"], ["--na:hu", "--hu:y:t3"], ["--na:hu", "--y:3m,30"], ["--na:hu", "--sp"], ["--na:hu", "--hu:sp:10-3m"],
    ["--na:hu", "--d:f"], ["--na:hu", "--hu:d:fm"], ["--na:hu", "--hu:d:p"], ["--na:hu", "--hu:d:s"], ["--na:hu", "--hu:agg:net"], ["--na:hu", "--mo"], ["--na:hu", "--mo:var,1-5,5-10,over10"], ["--na:hu", "--hu:mo:2f"],
    ["--na:hu", "--po:target,market"], ["--na:hu", "--hu:po:market"], ["--na:hu", "--hu:po:none"], ["--na:hu", "--cpi:sa"], ["--na:us,hu", "--master:huf"], ["--na:us,hu", "--master:Ft"], ["--na:us,hu", "--master:ft"],
    ["--na:hu", "--hu:top:Ft90t"], ["--na:hu", "--hu:top:huf900b"], ["--na:hu", "--hu:top:HUF 1t"], ["--na:hu", "--hu:top:Ft"], ["--na:hu", "--hu:top:€1t"], ["--na:hu", "--hu:top:Ft50%", "-r"],
    ["--na:us,hu", "--com", "--base:hu"], ["--na:us,hu", "--com:rfx", "--base:hun"], ["--hungary"], ["--hung"], ["--hungary:max:8"],
    ["--na:ro"], ["--na:rou"], ["--na:RO"], ["--na:ro", "--ro:max:8"], ["--na:ro", "--rou:max:8"], ["--na:ro", "--ro:min:-1"], ["--ro:max:8"], ["--ro"], ["--rou"],
    ["--na:ro", "--ro:y:6m,1,3,5,10"], ["--na:ro", "--ro:y:t5,t10,i5,i10"], ["--na:ro", "--ro:y:3m"], ["--na:ro", "--ro:y:2"], ["--na:ro", "--ro:y:20"], ["--na:ro", "--ro:y:t3"], ["--na:ro", "--y:3m,30"], ["--na:ro", "--sp"], ["--na:ro", "--ro:sp:10-3"],
    ["--na:ro", "--d:f"], ["--na:ro", "--ro:d:fm"], ["--na:ro", "--ro:d:p"], ["--na:ro", "--ro:d:s"], ["--na:ro", "--ro:agg:net"], ["--na:ro", "--mo"], ["--na:ro", "--mo:var,1-5"], ["--na:ro", "--ro:mo:over10"],
    ["--na:ro", "--po:target,market"], ["--na:ro", "--ro:po:market"], ["--na:ro", "--ro:po:none"], ["--na:ro", "--cpi:sa"], ["--na:us,ro", "--master:ron"], ["--na:us,ro", "--master:lei"], ["--na:us,ro", "--master:LEI"],
    ["--na:ro", "--ro:top:lei2t"], ["--na:ro", "--ro:top:ron900b"], ["--na:ro", "--ro:top:RON 1t"], ["--na:ro", "--ro:top:lei"], ["--na:ro", "--ro:top:€1t"], ["--na:ro", "--ro:top:lei50%", "-r"],
    ["--na:us,ro", "--com", "--base:ro"], ["--na:us,ro", "--com:rfx", "--base:rou"], ["--romania"], ["--roma"], ["--romania:max:8"],
    ["--na:pl", "--pol"], ["--na:pl", "--pola"], ["--na:pl", "--pol:target"], ["--na:pl", "--pl:po:target"], ["--na:cz", "--cze:y:10"], ["--na:hu", "--hun:y:10"], ["--na:ro", "--rou:y:10"], ["--na:ro", "--rom"],
    ["--na:ca,us,gb,de,fr,pt,it,es,nl,jp,au,fi,ie,dk,no,kr,in,cn,mx,za,br,ch,se,nz,is,pl,cz,hu,ro,eu"], ["--na:pl,cz,hu,ro"], ["--na:pl,cz,hu,ro", "--fx"], ["--na:pl,cz,hu,ro", "--fx:real"], ["--na:pl,cz,hu,ro", "--y:5,10"], ["--na:pl,cz,hu,ro", "--sp:10-3,10-3m"], ["--na:pl,cz,hu,ro", "--mo:5-10"],
    ["--na:pl", "--agg:gross,market"], ["--na:cz", "--cz:agg:market"], ["--na:hu", "--hun:agg:market,gross"], ["--na:hu", "--hu:agg:market", "--hu:d:f"], ["--na:ro", "--ro:agg:market"], ["--na:pl,cz,hu,ro", "--agg:gross,market"],
    ["--na:pl,cz,hu,ro", "--com:market"], ["--na:pl,cz,hu,ro", "--com:gap"], ["--na:hu,ro", "--com:gap"],
    ["--na:pl,cz,hu,ro", "--com"], ["--na:pl,cz,hu,ro", "--com:t10"], ["--na:pl,cz,hu,ro", "--com:t5"], ["--na:pl,cz,hu,ro", "--com:mortgage"], ["--na:pl,cz,hu,ro", "--com:10y-2y"], ["--na:de,eu,pl", "--com:gdp", "--base-total"],
    ["--na:ch", "--ch:top:CHF50%", "-r"], ["--na:ch", "--ch:top:USD1t"], ["--switzerland"], ["--swit"], ["--sw"], ["--switzerland:max:4"],
    # 56.1 (11.0): the commodities by name and by code, alone and with nations; drawn without --fx; what is no commodity, or none;
    # their names as options of their own refused; "Also treat as currency" off, by its shortest spelling and not by a shorter one.
    ["--commodities:gold"], ["--comm:gold,silver"], ["--comm:xag,XAU"], ["--na:ca", "--comm:gold"], ["--C", "--comm:silver", "--fx"], ["--na:ca,us,gb", "--comm:gold"],
    ["--na:ca,xau", "--comm:xag"], ["--com:gold"], ["--comm:barley"], ["--comm:ca"], ["--comm:"], ["--commodities"], ["--no-comm:gold"], ["--gold"], ["--silver"], ["--xau"],
    ["--no-treat-as-currency"], ["--comm:gold,silver", "--no-tre"], ["--comm:gold,silver", "--treat"], ["--no-tr"], ["--treat:gold"], ["--na:ca,us", "--comm:gold,silver", "--fx", "--no-treat"],
    ["--na:ca,us", "--comm:gold,silver", "--com:fx", "--no-treat"], ["--na:ca,us", "--comm:gold", "--com:fx", "--base:gold", "--no-treat"], ["--na:ca,us", "--comm:gold", "--debt", "--master:gold", "--no-treat"],
    ["--comm:gold", "--xau:top:5000", "--reg:2"], ["--comm:gold", "--no-yield"], ["--comm:gold", "--com:debt"],
    # 14.12: twelve more by the month (56.2 (d)), and the commodities' prices compared (56.3), its shorter words beside the companies'.
    ["--comm:aluminium,nickel,zinc,lead,tin,ironore"], ["--comm:aluminum,COAL,coffee,cocoa,sugar,cotton,BEEF"], ["--comm:alu,nkl,znc,led,tin,iro,coa,cof,coc,sug,ctn,bee"], ["--na:ca,us", "--comm:tin", "--master:tin", "--debt"],
    ["--comm:coffee", "--cof:top:12", "--bee:bottom:1"], ["--comm:iron"], ["--comm:co"], ["--coal"], ["--beef"], ["--coffee:top:5"], ["--na:ca,us", "--com:fx", "--base:cocoa"],
    ["--comm:gold,wti", "--com:commodities"], ["--comm:gold,wti", "--com:comm"], ["--comm:gold,wti", "--com:rcomm"], ["--comm:gold,wti", "--com:com"], ["--comm:gold,wti", "--com:rc"], ["--com:co"], ["--com:comp"], ["--com:comx"],
    ["--na:ca,us", "--comm:gold,wti", "--com:commodities", "--base:gold"], ["--na:ca,us", "--comm:gold,wti", "--com:rcommodities", "--master:CAD"], ["--comm:gold", "--com:commodities", "--base-total"], ["--comm:gold,wti", "--com:commodities", "--ttm", "--reg"],
    # 56.2: the energy prices, by name and by code; a base, a master, limits; what is no commodity's name, and theirs as options refused.
    ["--comm:wti"], ["--comm:henryhub,diesel,gasoline,brent,WTI"], ["--comm:brt,gsl,dsl,hhg"], ["--na:ca,us", "--comm:wti", "--fx", "--reg:2"],
    ["--na:ca,us", "--com:fx", "--base:brent"], ["--na:ca,us", "--comm:wti", "--com:fx", "--base:hhg", "--no-treat"], ["--na:ca", "--comm:wti", "--debt", "--master:wti"],
    ["--na:ca", "--comm:brent", "--debt", "--master:brent"], ["--comm:brent", "--brent:top:200", "--brt:bottom:10"], ["--comm:gasoline", "--gsl:max:5"], ["--na:ca,wti"],
    ["--comm:wti,brent", "--treat"], ["--na:ca,us", "--comm:gold,wti", "--com:fx", "--treat-as-currency"],
    ["--comm:oil"], ["--comm:wti,ca"], ["--wti"], ["--brent"], ["--gasoline"], ["--diesel"], ["--henryhub"], ["--master:oil", "--debt"], ["--base:oil"],
    # 56.10: Alberta's oil and gas, the same.
    ["--comm:wcs"], ["--comm:AECO,wcs"], ["--comm:aec"], ["--na:ca,us", "--comm:wcs,aeco", "--fx"], ["--na:ca", "--comm:aeco", "--debt", "--master:aec"], ["--na:ca,us", "--com:fx", "--base:wcs"],
    ["--comm:wcs,aeco", "--wcs:top:120", "--aeco:top:15", "--aec:bottom:1"], ["--comm:aeco", "--aec:max:5"], ["--wcs"], ["--aeco"], ["--comm:nit"],
    # 56.2 (c): platinum and palladium, the same.
    ["--comm:platinum"], ["--comm:PALLADIUM,xpt"], ["--na:ca,us,xpt", "--fx"], ["--na:ca", "--comm:palladium", "--debt", "--master:xpd"], ["--na:ca,us", "--com:fx", "--base:platinum"],
    ["--comm:platinum", "--xpt:top:2k", "--platinum:bottom:500"], ["--comm:palladium", "--xpd:max:5"], ["--platinum"], ["--palladium"], ["--pla"], ["--pal"], ["--xpt"],
    # 56.2 (b): the monthly prices, the same.
    ["--comm:wheat"], ["--comm:japanlng,europegas,maize,soybeans,rice,WHEAT,copper"], ["--comm:cpr,wht,ric,soy,maz,eug,lng"], ["--comm:corn"], ["--na:ca,us", "--comm:copper", "--fx", "--reg:2"],
    ["--na:ca,us", "--com:fx", "--base:wheat"], ["--na:ca", "--comm:soybeans", "--debt", "--master:soy"], ["--comm:wheat", "--wheat:top:500", "--wht:bottom:100"], ["--comm:rice", "--ric:max:5"],
    ["--na:ca,cpr"], ["--comm:gas"], ["--comm:lng,ca"], ["--copper"], ["--wheat"], ["--rice"], ["--soybeans"], ["--maize"], ["--corn"], ["--europegas"], ["--japanlng"], ["--master:gas", "--debt"],
    # Batch 57 (12.0): the share-price indexes by their nations' codes and by their own, alone and with nations and commodities; what is none; their names as
    # options of their own refused; limits, a master, a base; "--e" still the End; compared.
    ["--equities:ca"], ["--eq:ca,us,ea"], ["--eq:EU,usa,cdn"], ["--eq:eqca,eqgb"], ["--na:ca,us", "--eq:jp"], ["--na:eqca"], ["--C", "--eq:ca", "--fx"], ["--na:ca", "--comm:gold", "--eq:us", "--treat"],
    ["--eq:xx"], ["--eq:gold"], ["--eq:"], ["--equities"], ["--no-eq:ca"], ["--eqca"], ["--eqea"], ["--equ:ca"], ["--e:ca"], ["--comm:eqca"], ["--shares"], ["--shares-ca"],
    ["--eq:ca", "--eqca:top:500", "--eqca:bottom:50"], ["--eq:ca", "--eqca:top:1k"], ["--eq:ca", "--eqca:max:5"], ["--eq:ca", "--eqca:top:USD500"], ["--eq:ca", "--eqca:top:10", "--eqca:bottom:20"],
    ["--na:ca,us", "--eq:ca", "--master:usd"], ["--na:ca,us", "--eq:ca", "--master:eqca"], ["--na:ca,us", "--com:fx", "--base:eqca"], ["--eq:us", "--fx:real", "--reg:2"],
    ["--na:ca,us", "--com:shares"], ["--na:ca,us", "--com:rshares"], ["--na:ca,us", "--com:share"], ["--na:ca,us", "--eq:ch", "--com:shares", "--base:us"], ["--eq:ca,us", "--com:shares", "--ttm"],
    # 14.0: the largest companies by their shares' symbols and by name, alone and with the other blocks; what is none; their names as options of their own refused;
    # limits, a master, a base; "--compa" still --compare; the shortest spelling of their box; compared.
    ["--companies:nvda"], ["--compan:nvda,apple,spacex"], ["--compan:GOOGL,brk"], ["--na:ca,us", "--compan:tsm"], ["--na:nvda"], ["--C", "--compan:meta", "--fx"], ["--na:ca", "--comm:gold", "--eq:us", "--compan:aapl", "--treat", "--treat-c"],
    ["--compan:xx"], ["--compan:gold"], ["--compan:"], ["--companies"], ["--no-compan:nvda"], ["--nvda"], ["--ant"], ["--compa:nvda"], ["--comm:nvda"], ["--eq:nvda"], ["--company-nvda"],
    ["--compan:nvda", "--nvda:top:10t", "--nvda:bottom:100b"], ["--compan:nvda", "--nvidia:top:5"], ["--compan:nvda", "--nvda:max:5"], ["--compan:nvda", "--nvda:top:USD5t"], ["--compan:nvda", "--nvda:top:1t", "--nvda:bottom:2t"],
    ["--na:us", "--compan:nvda", "--master:nvda"], ["--na:us", "--master:NVDA"], ["--na:ca,us", "--com:fx", "--base:nvda"], ["--compan:aapl", "--fx:real", "--reg:2"], ["--compan:nvda,aapl", "--treat-companies"], ["--compan:nvda,aapl", "--no-treat-companies"],
    # 14.1: what a company's chart draws, each by its shortest and one letter less; with none.
    ["--compan:nvda", "--share-price"], ["--compan:nvda", "--shar", "--earn", "--reve"], ["--compan:nvda", "--earnings-per-share", "--no-market-value"], ["--compan:nvda", "--no-mark"], ["--compan:nvda", "--revenue"], ["--no-share-price"],
    ["--sha"], ["--ear"], ["--rev"], ["--mar"], ["--share-price:5"], ["--compan:nvda", "--nvda:share-price"],
    ["--compan:nvda,aapl", "--com:companies"], ["--compan:nvda,aapl", "--com:rcompanies"], ["--compan:nvda,aapl", "--com:com"], ["--compan:nvda,aapl", "--com:companies", "--base-total"], ["--na:ca,us", "--compan:nvda", "--com:companies", "--base:ca"], ["--compan:nvda", "--com:companies", "--ttm"],
]


def record(case: list[str]) -> str:
    """Return a one-block text description of what parsing ``case`` produced."""
    out, err = io.StringIO(), io.StringIO()
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            config = parse_args(case)
    except SystemExit as exc:
        result = f"exit {exc.code}"
    else:
        # Only fields that differ from PlotConfig's defaults are recorded, so a
        # new option (a new field at its default) leaves earlier records as
        # they were. The moving default end date (today) is a default too.
        defaults = PlotConfig()
        fields = []
        for field in dataclasses.fields(config):
            value = getattr(config, field.name)
            if value != getattr(defaults, field.name):
                fields.append(f"{field.name}={value!r}")
        result = "config " + (", ".join(fields) or "(all defaults)")
    lines = [f"### {case!r}", result]
    if out.getvalue():
        lines.append("stdout:\n" + out.getvalue().rstrip())
    if err.getvalue():
        lines.append("stderr:\n" + err.getvalue().rstrip())
    return "\n".join(lines)


def records(path: Path) -> dict[tuple[str, int], str]:
    """A record file's cases: (the case as its ``###`` line has it, which of the cases so written) to what its parsing gave."""
    found: dict[tuple[str, int], str] = {}
    times: collections.Counter[str] = collections.Counter()
    # The file's final newline belongs to no case, the last one included.
    for block in re.split(r"\n\n(?=### \[)", path.read_text(encoding="utf-8").rstrip("\n")):
        case, _, result = block.removeprefix("### ").partition("\n")
        found[case, times[case]] = result
        times[case] += 1
    return found


def compare(before: Path, after: Path) -> bool:
    """Print how the record ``after`` differs from the earlier ``before``, case by case; return True if no earlier case changed or went."""
    previous, current = records(before), records(after)
    changed = [key for key in current if key in previous and current[key] != previous[key]]
    new = [key for key in current if key not in previous]
    gone = [key for key in previous if key not in current]
    for key in changed:
        print(f"DIFFER {key[0]}\n--- before\n{previous[key]}\n--- after\n{current[key]}\n")
    for verdict, keys in (("NEW", new), ("GONE", gone)):
        for case, _which in keys:
            print(f"{verdict} {case}")
    print(f"[verify_cli] {len(current) - len(changed) - len(new)} IDENTICAL, {len(changed)} DIFFER, {len(new)} NEW, {len(gone)} GONE")
    return not changed and not gone


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("outfile", type=Path, help="file to write the records into")
    parser.add_argument("--compare", type=Path, help="earlier record file to compare against")
    args = parser.parse_args(argv)
    sys.stdout.reconfigure(errors="replace")  # a difference holding ₩, on a console whose code page has none

    blocks = [record(case) for case in CASES]
    args.outfile.parent.mkdir(parents=True, exist_ok=True)
    args.outfile.write_text("\n\n".join(blocks) + "\n", encoding="utf-8")
    print(f"[verify_cli] {len(blocks)} cases written to {args.outfile}")
    return 0 if args.compare is None or compare(args.compare, args.outfile) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

#!/usr/bin/env python3
"""Command-line entry point for the ratesplot package.

Run ``python ratesplot.py --help`` for options; the implementation lives in
the ``ratesplot/`` package beside this file. (It was ``US_CDN_rates_plot.py``
until batch 3, 2026-10-06; Python imports the package, not this file, for
``import ratesplot``: a package directory wins over a module of its name.)

The version asked for alone (``-v``) is answered before ``ratesplot.cli`` is
imported, which loads pandas and matplotlib: some 800 files, seconds from a
busy disk (Terry, 2026-12-25: "Yes, speed up -v").
"""

import sys

from ratesplot.version import asks_version_alone, version_line

if __name__ == "__main__":
    if asks_version_alone(sys.argv[1:]):
        print(version_line())
    else:
        from ratesplot.cli import main

        main()

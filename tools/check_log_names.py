#!/usr/bin/env python3
"""Check that every download a drawing makes is named in the message log, never by its bare address (batch 54.24), with no network.

Terry's log of 2026-12-20, every option and fifteen nations drawn, held about a dozen lines such as
"2026-12-20 19:51:30 -> https://data-api.ecb.europa.eu/service/data/FM/B.U2.EUR.4F.KR.MRR_FR.LEV": downloads made outside
any group ``http.downloads_of`` names, logged by ``http.log_download``'s fallback (decision 233: "Name every download").

So the inputs of every case of the regression set (``regress_charts.CASES``) are prepared as its drawing prepares them,
a blank End's and an automatic start's passes first, on the program's own bake and made-up answers for the recent parts
(``synthetic_sources.synth``), and each request made outside every group is reported with the code that made it. A FRED series asked alone is named by its code ("FRED
DGS10") without a group. The cases' own Ends are left out, so each chart ends today and every series' recent part, the
quotes and the banks' announcements are asked for. Nothing is drawn but the comparison charts, which prepare as they draw.

    python tools/check_log_names.py [--only NAME,...] [--processes N]

Exit status 0 only if every case was prepared and no request was unnamed.
"""

from __future__ import annotations

import argparse
import contextlib
import importlib
import io
import os
import sys
import traceback
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT)]

import requests  # noqa: E402

import side_by_side  # noqa: E402
import synthetic_sources  # noqa: E402
from regress_charts import CASES  # noqa: E402

Found = dict[tuple[str, str], str]  # (the host, the address) -> the calls that led to the request
# The hosts no drawing may ask at all, named or not, which the daily bake alone reads (Terry, 2026-12-24): the Reserve Bank of
# India's (decision 264), China's Ministry of Finance's, its yield curve's, and the World Bank's (decisions 271 and 272); and the Government of Alberta's (56.10).
BAKE_ALONE = ("rbi.org.in", "mof.gov.cn", "chinabond.com.cn", "worldbank.org", "sdmx.oecd.org", "alberta.ca")


def _where() -> str:
    """The program's own calls that led here, the nearest first, http's left out: "jp_data.mof_download < jp_data.fetch_yields"."""
    calls = [f"{Path(frame.filename).stem}.{frame.name}" for frame in traceback.extract_stack()
             if Path(frame.filename).parent.name == "ratesplot" and Path(frame.filename).stem != "http"]
    return " < ".join(list(reversed(calls))[:6])


def _refused(*_args, **_kwargs):
    raise requests.ConnectionError("no network in this check")


def _watched(http, found: Found, asked: list[int]) -> None:
    """Have ``http`` answer from ``synth`` alone, and note in ``found`` each request made outside every group: one kept (``_cached``) or not (``log_download``, the quotes)."""
    logged = http.log_download
    answers: dict[tuple, object] = {}

    def cached(key, _download):
        asked[0] += 1
        if any(host in str(key) for host in BAKE_ALONE):
            found.setdefault(("asked by a drawing, the bake's alone", str(key[1])), _where())
        if not http._groups() and key[0] != "fred":
            found.setdefault((http.host_of(key), str(key[1])), _where())
        if key not in answers:
            try:
                answers[key] = synthetic_sources.synth(key)
            except KeyError as exc:  # the banks' announcements and the --cur sources, which it does not make up
                answers[key] = requests.ConnectionError(f"no made-up answer: {exc}")
        if isinstance(answers[key], Exception):
            raise answers[key].with_traceback(None)
        return answers[key]

    def log_download(fallback, began=None):
        if any(host in fallback for host in BAKE_ALONE):
            found.setdefault(("asked by a drawing, the bake's alone", fallback), _where())
        if not http._groups() and not fallback.startswith("FRED "):
            found.setdefault(("not kept", fallback), _where())
        logged(fallback, began)

    http._cached, http.log_download = cached, log_download
    requests.Session.get = requests.Session.post = _refused  # type: ignore[assignment, method-assign]


def prepared(part: str, names: list[str]) -> tuple[Found, dict[str, str], int]:
    """Prepare part ``part`` of the cases ``names`` in this process: the unnamed requests, the cases that failed and why, the requests made."""
    http = importlib.import_module("ratesplot.http")
    found: Found = {}
    asked = [0]
    _watched(http, found, asked)
    from ratesplot import compare, plotting
    from ratesplot.cli import parse_args

    failed: dict[str, str] = {}
    for name in side_by_side.part_of(names, part):
        tokens = [token for token in CASES[name] if not token.startswith(("-e:", "--e:", "--end:"))]
        said = io.StringIO()
        with contextlib.redirect_stdout(said), contextlib.redirect_stderr(said), http.drawing_downloads():
            try:
                config = plotting.resolve_start(parse_args(["--no-gui", *tokens]))
                for country in plotting.COUNTRIES:
                    if getattr(config, country.show_field) and not config.show_compare:
                        country.prepare(plotting.chart_config(config, country.key))
                if config.show_compare:
                    compare.build_figure(config)
            except (Exception, SystemExit) as failure:  # noqa: BLE001 - reported, not hidden
                failed[name] = f"{type(failure).__name__}: {failure}"
    return found, failed, asked[0]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--only", help="comma-separated case names")
    parser.add_argument("--processes", type=int, default=max(1, min(8, (os.cpu_count() or 4) - 3)))
    args = parser.parse_args()
    names = args.only.split(",") if args.only else list(CASES)
    count = min(args.processes, len(names))
    found: Found = {}
    failed: dict[str, str] = {}
    asked = 0
    with ProcessPoolExecutor(count) as pool:
        for part_found, part_failed, part_asked in pool.map(
            prepared, [f"{index}/{count}" for index in range(1, count + 1)], [names] * count
        ):
            found |= {key: calls for key, calls in part_found.items() if key not in found}
            failed |= part_failed
            asked += part_asked
    for (host, address), calls in sorted(found.items()):
        print(f"FAIL unnamed: {host} | {address[:120]} | {calls}")
    for name, why in failed.items():
        print(f"FAIL not prepared: {name}: {why}")
    ok = not found and not failed and asked > 0
    print(f"{'ok  ' if ok else 'FAIL'} {len(names)} cases' inputs prepared, {asked:,} requests, {len(found)} of them unnamed")
    print(f"[log_names] {'every download named' if ok else 'NOT PASSED'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())

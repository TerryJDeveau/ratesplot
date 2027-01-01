#!/usr/bin/env python3
"""Batch 53.2: the wait line's estimate set beside the time each drawing took, and the starting figures its measurements give.

Terry, 2026-12-11 (decision 214): the estimate of the time left "seems to have gotten out-of-date ... I'm not looking
for perfection, but I'm sure a little effort on this will make a big difference." So this draws each of its command
lines as the page draws them (``web._draw``), the line's figure read every half second (``wait.Wait.line``), and sets
the drawing's record (``wait.Wait.record``, 53.1) beside the time it took, three ways:

  cold     a new run, nothing kept: no download in memory, no copy on disk (a folder of its own in Temp);
  warm     the same drawing again in that run: its downloads kept, the figures moved by the first;
  restart  a new run within the hour, as the window's: the figures its settings file keeps (``wait.Figures.to_saved``,
           the first run's), the copies that run kept answering in place of their requests (54.8 (b)).

A line each: the estimate at the start, the time taken, the error, whether it is within the plan's aim (a quarter of
the time taken or 10 s, whichever is larger), the line's mean error over the drawing (each figure shown against the
time that was really left), and the parts expected and taken: the longest host, the first pass, the charts. Then the
starting figures the cold drawings give, to be written into ``ratesplot/wait.py`` with the date measured: each host's
seconds a request (the median of the cold drawings'; FRED's the share of a request of many, as the wait line counts
it), each nation's requests by host (from the cold drawing of every nation's default chart), a chart's seconds at the
default size and the first pass's own work for each nation.

A case of ``DRAWN_FIRST`` is drawn cold after another command line in the same run (53.4: the default charts, then
four nations with their rates and --payments, as found live 2026-12-16), its records left out of the starting figures.

Run it when a nation or a source is added (53.2), with the new nation in the case ``all``:

    python tools/wait_audit.py                    every case
    python tools/wait_audit.py default fr         the cases named
    python tools/wait_audit.py --list             the cases and their command lines
    python tools/wait_audit.py --report FILE      the report of records already made

It asks the sources for real, the cases one after another, about 15 minutes in all on Buddug (2026-12-16); each
drawing's record is added to ``out/wait_audit_<when>.jsonl``, which ``--report`` reads again.
"""

from __future__ import annotations

import argparse
import json
import os
import statistics
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

ALL_NATIONS = "ca,us,gb,de,fr,pt,it,es,nl,jp,au,fi,ie,dk,no,kr,in,cn,mx,za,br,ch,se,nz,is,pl,cz,hu,ro,eu"
# The cases (53.1 (a): "from a default chart to Terry's of 2026-12-11: one to fourteen nations, with and without the
# comparison, reaching today and ending before it"): a name and its command line.
CASES: dict[str, list[str]] = {
    "default": [],
    "us": ["-u"],
    "ca": ["-c"],
    "gb": ["--nations:gb"],
    "de": ["--nations:de"],
    "fr": ["--nations:fr"],
    "jp": ["--nations:jp"],
    "no_rates": ["--nations:no", "--policy", "--mortgages"],
    "kr_all": ["--nations:kr", "--payments", "--debt", "--interest", "-p"],  # its IMF series, and the won for --payments (decision 260)
    "in_all": ["--nations:in", "--payments", "--debt", "--gdp", "--interest", "-p"],  # and the rupee's (decision 264)
    "cn_all": ["--nations:cn", "--payments", "--debt", "--gdp", "--interest", "-p"],  # and the yuan's (decision 271)
    "mx_all": ["--nations:mx", "--payments", "--debt", "--gdp", "--interest", "-p"],  # and the peso's (batch 14.3)
    "za_all": ["--nations:za", "--payments", "--debt", "--gdp", "--interest", "-p"],  # and the rand's (batch 14.3)
    "br_all": ["--nations:br", "--yields:10", "--policy", "--mortgages", "--payments", "--debt", "--gdp", "--interest", "-p"],  # its two hosts, and the real's (batch 14.3)
    "ch_all": ["--nations:ch", "--yields:10", "--policy", "--mortgages", "--payments", "--debt", "--gdp", "--interest", "-p"],  # the daily job's copies, and the franc's (batch 14.3)
    "eu_all": ["--nations:eu", "--yields:10,t10,i10", "--policy:target,market", "--payments", "--debt", "--gdp", "--interest", "-p"],  # Eurostat's eight datasets, the ECB's two rates (batch 14.3)
    "is_all": ["--nations:is", "--yields:5,r10", "--policy:target,market", "--payments", "--debt", "--gdp", "--interest", "-p"],  # the IMF, the BIS's two flows, Eurostat's three datasets, FRED (batch 14.3)
    "nz_all": ["--nations:nz", "--yields:3m,10", "--policy:target,market", "--payments", "--debt", "--gdp", "--interest", "-p"],  # FRED, the IMF's five dataflows, the BIS, and its dollar's rate (batch 14.3)
    "se_all": ["--nations:se", "--yields:10", "--policy", "--mortgages", "--payments", "--debt", "--gdp", "--interest", "-p"],  # the daily job's copies, Eurostat, the ECB, and the krona's (batch 14.3)
    # The four of batch 14.3, their rates and payments: Eurostat, the BIS, the ECB, the daily job's copies of their own offices' figures.
    "pl_all": ["--nations:pl", "--yields:10", "--policy:target,market", "--mortgages", "--payments", "--debt", "--gdp", "--interest", "-p"],
    "cz_all": ["--nations:cz", "--yields:10", "--policy:target,market", "--mortgages", "--payments", "--debt", "--gdp", "--interest", "-p"],
    "hu_all": ["--nations:hu", "--yields:10", "--policy:target,market", "--mortgages", "--payments", "--debt", "--gdp", "--interest", "-p"],
    "ro_all": ["--nations:ro", "--yields:10", "--policy:target,market", "--mortgages", "--payments", "--debt", "--gdp", "--interest", "-p"],
    "four_fx": ["--nations:us,pl,cz,hu,ro", "--fx"],  # the ECB's five rates, asked together
    "gold": ["--commodities:gold"],  # one commodity, one by the month and all sixteen, their prices and the exchange rates (56.2)
    "wti": ["--commodities:wti"],
    "wheat": ["--nations:ca", "--commodities:wheat"],
    "commodities": ["--nations:ca,us,gb", "--commodities:gold,silver,platinum,palladium,wti,brent,gasoline,diesel,henryhub,copper,wheat,rice,soybeans,maize,europegas,japanlng"],
    "commodities_compared": ["--nations:ca,us,gb", "--commodities:gold,silver,copper,wti,henryhub", "--compare:commodities", "--base:ca"],  # 56.3
    "shares": ["--nations:ca,us,gb", "--equities:ca,jp"],  # the share-price indexes, in the currencies ticked, and compared (batch 57)
    "shares_compared": ["--nations:ca,us,gb,de,jp", "--compare:shares"],
    "companies": ["--nations:ca,us,gb", "--companies:nvda,spcx"],  # the largest companies, in the currencies ticked, and compared in one of them (14.0)
    "companies_compared": ["--nations:ca,us,gb", "--companies:nvda,aapl,goog,msft,amzn", "--compare:companies", "--base:ca"],
    "us_rates": ["-u", "--policy", "--mortgages", "--inflation", "-p"],
    "euro_compare": ["--nations:de,fr,it,es,nl", "--compare:debt", "-r"],
    # Terry's of 2026-12-11 as near as its log tells: five nations, their rates, a long command line, policy compared.
    "terry_1211": ["--nations:ca,us,gb,de,jp", "--policy", "--mortgages", "--inflation", "-p", "--payments",
                   "--compare:policy", "--s:2025-01-01", "--dim:3600x1800"],
    "all": [f"--nations:{ALL_NATIONS}"],
    "all_compare": [f"--nations:{ALL_NATIONS}", "--compare"],
    "past": ["--nations:ca,us,gb,de", "--e:2020-12-31"],
    # 53.4, found live 2026-12-16 after a Reboot: four nations with their rates and --payments expected 10 s and took
    # 43 s, the default charts drawn just before (``DRAWN_FIRST``).
    "options_after": ["--nations:ca,us,gb,de", "--policy", "--mortgages", "--inflation", "--payments", "--compare:policy"],
}
# A case drawn after another command line in the same run, as a visitor's drawing follows the page's first (53.4): the
# case -> that command line, drawn before its cold drawing, untimed. Its records are left out of the starting figures.
DRAWN_FIRST: dict[str, list[str]] = {"options_after": []}
SAMPLE_SECONDS = 0.5
CHILD_TIMEOUT_SECONDS = 20 * 60
# The plan's aim (53.1 (c)): within a quarter of the time taken or 10 s, whichever is larger.
AIM_SHARE = 0.25
AIM_SECONDS = 10.0


# -- the drawings (a run of their own each) ------------------------------------


def child(case: str, kind: str, copies: Path, record: Path) -> int:
    """Draw ``case`` in this run: cold then warm, or restart; each drawing's record added to ``record``."""
    os.environ.pop("RATESPLOT_WAIT_RECORD", None)  # the records are this tool's own
    import matplotlib

    matplotlib.use("Agg")
    from ratesplot import cli, http, wait, web

    if kind == "restart":  # the figures the first run left, as the window's settings file keeps them
        saved = [json.loads(line) for line in record.read_text(encoding="utf-8").splitlines() if line.strip()]
        web._FIGURES = wait.Figures(next(made["figures"] for made in reversed(saved) if made["case"] == case))
    note = http.enable_last_good_copies(copies)
    if note:
        print(f"  Note: {note}")
    tokens = tuple(CASES[case])
    config = cli.parse_args(["--no-gui", *tokens])
    if kind == "cold" and case in DRAWN_FIRST:  # the drawing before it in the same run (53.4)
        first = tuple(DRAWN_FIRST[case])
        first_config = cli.parse_args(["--no-gui", *first])
        first_job = web._new_job(first_config, first)
        web._draw(first_config, first, first_job)
        first_made = first_job.wait.record()
        print(f"{case} first ({' '.join(first) or 'the default charts'}): "
              f"{'no record' if first_made is None else f'expected {first_made['expected']:.0f} s, taken {first_made['taken']:.1f} s'}")
    for each in (("cold", "warm") if kind == "cold" else ("restart",)):
        job = web._new_job(config, tokens)
        stop = threading.Event()

        def sample(job=job, stop=stop) -> None:
            while not stop.wait(SAMPLE_SECONDS):
                job.wait.line()

        job.wait.line()  # the first figure, as the line goes up
        sampler = threading.Thread(target=sample, daemon=True)
        sampler.start()
        drawing = web._draw(config, tokens, job)
        stop.set()
        sampler.join()
        made = job.wait.record()
        if made is None:
            print(f"{case} {each}: no record (the drawing failed: {drawing.error})")
            return 1
        downloads = job.wait._downloads
        made.update(
            case=case,
            kind=each,
            tokens=list(tokens),
            error=drawing.error,
            not_drawn=sorted(drawing.failed),
            requests=[[nation, http.host_of(key), round(seconds, 3)] for nation, key, seconds in downloads.requests],
            asked={nation: len(keys) for nation, keys in downloads.asked.items()},
            figures=web._FIGURES.to_saved(),
            log=drawing.log,
        )
        with record.open("a", encoding="utf-8") as file:
            file.write(json.dumps(made, separators=(",", ":")) + "\n")
        print(f"{case} {each}: expected {made['expected']:.0f} s, taken {made['taken']:.1f} s")
    return 0


def run_cases(names: list[str], record: Path) -> None:
    """Each case cold (and warm) in a new run, then restart in another, the copies of the first kept between them."""
    import temp_folders

    temp_folders.begin()
    try:
        for name in names:
            copies = temp_folders.make(f"wait_audit_{name}")
            for kind in ("cold", "restart"):
                began = time.monotonic()
                done = subprocess.run(
                    [sys.executable, "-X", "utf8", str(Path(__file__).resolve()), "--child", name, kind, str(copies), str(record)],
                    cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=CHILD_TIMEOUT_SECONDS,
                )
                print(f"{name} {kind} ({time.monotonic() - began:.0f} s):", done.stdout.strip().replace("\n", "; "), flush=True)
                if done.returncode:
                    print(done.stderr[-3000:], flush=True)
    finally:
        temp_folders.end(False)


# -- the report ------------------------------------------------------------------


def _short(host: str) -> str:
    """A host named briefly in the report."""
    for prefix in ("www150.", "www.", "api.", "data-api.", "data.", "home."):
        if host.startswith(prefix):
            host = host[len(prefix):]
    return host.split(".")[0]


def _longest(hosts: dict) -> tuple[str, int, float]:
    if not hosts:
        return ("-", 0, 0.0)
    host, (count, seconds) = max(hosts.items(), key=lambda item: item[1][1])
    return (_short(host), count, seconds)


def _line_error(record: dict) -> float:
    """The mean of |figure shown - time really left| over the drawing."""
    taken = record["taken"]
    errors = [abs(figure - (taken - at)) for at, figure in record["shown"] if at <= taken]
    return statistics.fmean(errors) if errors else 0.0


def within_aim(record: dict) -> bool:
    """Whether the estimate at the start is within the plan's aim."""
    return abs(record["expected"] - record["taken"]) <= max(AIM_SHARE * record["taken"], AIM_SECONDS)


def report(records: list[dict]) -> None:
    """A line for each drawing, then the starting figures the cold drawings give."""
    print(f"{'case':<13}{'kind':<8}{'expect':>7}{'taken':>7}{'error':>7}  aim  {'line':>5}  "
          f"{'downloads expected':<26}{'first pass taken':<28}{'charts exp/taken':<16}")
    for record in records:
        plan, measured = record["plan"], record["measured"]
        host, count, seconds = _longest(plan.get("hosts", {}))
        m_host, m_count, m_seconds = _longest(measured["hosts"])
        first = measured["first_pass"]
        error = record["expected"] - record["taken"]
        print(f"{record['case']:<13}{record['kind']:<8}{record['expected']:>7.0f}{record['taken']:>7.1f}{error:>+7.0f}  "
              f"{'yes' if within_aim(record) else 'NO ':<3}  {_line_error(record):>5.1f}  "
              f"{f'{plan.get('downloads', 0):.0f} s {host} {count}':<26}"
              f"{f'{first or 0:.0f} s, {m_host} {m_count} in {m_seconds:.0f} s':<28}"
              f"{f'{plan.get('charts', 0):.1f}/{measured['charts']:.1f}':<16}"
              f"{' NOT DRAWN ' + ','.join(record['not_drawn']) if record.get('not_drawn') else ''}")
    for kind in ("cold", "warm", "restart"):
        some = [record for record in records if record["kind"] == kind]
        if some:
            print(f"{kind}: {sum(within_aim(record) for record in some)} of {len(some)} within the aim")
    cold = [record for record in records if record["kind"] == "cold" and record["case"] not in DRAWN_FIRST]
    if not cold:
        return
    by_host: dict[str, list[float]] = {}
    for record in cold:
        for _nation, host, seconds in record["requests"]:
            by_host.setdefault(host, []).append(seconds)
    print(f"\nStarting figures measured {datetime.now():%Y-%m-%d} (the cold drawings):")
    print("  each host's seconds a request, the median (requests, lowest, highest):")
    for host, seconds in sorted(by_host.items()):
        print(f'    "{host}": {statistics.median(seconds):.1f},  # {len(seconds)}: {min(seconds):.2f} to {max(seconds):.2f}')
    every = next((record for record in cold if record["case"] == "all"), None)
    if every is not None:
        print("  each nation's requests by host, its default chart (the case all):")
        for nation, hosts in sorted(every["figures"]["asked"].items()):
            print(f'    "{nation}": {json.dumps(dict(sorted(hosts.items())))},')
    charts, starts = [], []
    from ratesplot import wait

    for record in cold:
        each = record["measured"]["chart_each"]
        factor = wait._size_factor(record["pixels"])
        charts.extend(wall / factor for wall in each)
        if record["measured"]["start"] is not None and record["nations"]:
            starts.append(record["measured"]["start"] / len(record["nations"]))
    if charts:
        print(f"  a chart at the default size, whole (its own requests in it): median {statistics.median(charts):.2f} s "
              f"({len(charts)}: {min(charts):.2f} to {max(charts):.2f})")
    if starts:
        print(f"  the first pass's own work for each nation: median {statistics.median(starts):.2f} s "
              f"({len(starts)}: {min(starts):.2f} to {max(starts):.2f})")


def main() -> int:
    if len(sys.argv) >= 2 and sys.argv[1] == "--child":
        _flag, case, kind, copies, record = sys.argv[1:6]
        return child(case, kind, Path(copies), Path(record))
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("cases", nargs="*", help="the cases to draw (default: every one)")
    parser.add_argument("--list", action="store_true", help="list the cases and their command lines")
    parser.add_argument("--report", type=Path, help="report the records in this file, drawing nothing")
    args = parser.parse_args()
    if args.list:
        for name, tokens in CASES.items():
            after = f"  (after {' '.join(DRAWN_FIRST[name]) or 'the default charts'})" if name in DRAWN_FIRST else ""
            print(f"{name:<13} {' '.join(tokens) or '(no options: the default charts)'}{after}")
        return 0
    if args.report is not None:
        records = [json.loads(line) for line in args.report.read_text(encoding="utf-8").splitlines() if line.strip()]
        report(records)
        return 0
    unknown = [name for name in args.cases if name not in CASES]
    if unknown:
        parser.error(f"no such case: {', '.join(unknown)} (--list names them)")
    (ROOT / "out").mkdir(exist_ok=True)
    record = ROOT / "out" / f"wait_audit_{datetime.now():%Y-%m-%d_%H%M}.jsonl"
    run_cases(args.cases or list(CASES), record)
    print(f"\nRecords: {record}\n")
    report([json.loads(line) for line in record.read_text(encoding="utf-8").splitlines() if line.strip()])
    return 0


if __name__ == "__main__":
    sys.exit(main())

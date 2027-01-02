#!/usr/bin/env python3
"""Run every harness in parts side by side, in one bounded pool (54.33; the set took 80 minutes in one line, about 40 so).

A job starts when a slot is free and the job it waits for has ended: main's part of the regression set needs only the
branch's same part (drawn first, so the shared cache holds the branch's answers), so nothing waits for a whole phase.
The run and all it starts keep to some of the machine's threads (``--leave``, how many are left to everything else: 6),
and everything but the window's check runs below normal priority, so the computer stays usable; ``--slots`` is how many
run at once (as many as the threads kept to). Logs, ``summary.txt`` and the charts go to ``OUT/TAG``.

Usage (from the project root of the tree to check, a worktree of the branch, which must not change meanwhile)::

    python tools/run_checks.py TAG MAIN_REV --out G:/Personal/Financial/Stocks/ratesplot/out
    python tools/run_checks.py TAG MAIN_REV --only web_page_2,drawn_1      # some jobs, by their names in summary.txt

``--out`` (default this tree's ``out``) also holds the download cache of the regression set, the window and the page
(``--cache``, a folder of it; each asked for itself until 9.59, and with a source down waited on it at every drawing) and
the command lines' last record (``--cli-before``, a file of it; none: recorded, not compared).
"""

from __future__ import annotations

import argparse
import ctypes
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import regress_charts  # how it counts its verdicts

ROOT = Path(__file__).resolve().parents[1]
SMALL = "pairing units de_parsers uk_parsers wait requests projections last_good baked coverage ecb none_drawn land right_axis metals equities companies private real_fx ratios revenue level_prices listed formats".split()
DRAWN, PAGE, PAGE_CHARTS, WINDOW, REAL, MADE_UP, TRIPS, LABELS, SETTINGS = 4, 6, 4, 8, 8, 6, 3, 4, 3  # parts of each
# Windows open at once: each of the program's holds some 1,100 of Windows' window handles as it opens and up to 5,400 where a
# check reads every tab's controls (12.2; 5,400 from the start in 12.0), and all the programs of a desktop share 20 MB for theirs. From about 32,000 on, no program's new window is shown (2026-12-29: eight parts
# side by side, and five groups failed on windows not on the screen).
WINDOWS_AT_ONCE = 4
# The machine's threads the run leaves alone. Terry, 2027-01-01: "When the tests are running, the CPU is saturated at 100% and
# other sessions can't communicate with Buddug. They interpret it as a connection problem." A lower priority alone didn't
# do: NordVPN, which carries the connection, runs below normal too, the window's check runs at the normal one, and a check can start
# ten processes in its one place. With 4 left the whole machine still stood at 93 %, 2 of them taken by the VPN and a browser.
THREADS_LEFT = 6


def keep_to(threads: int) -> None:
    """Keep this process, and every one it starts from now on, to the machine's first ``threads`` threads."""
    if hasattr(os, "sched_setaffinity"):
        os.sched_setaffinity(0, sorted(os.sched_getaffinity(0))[:threads])
    elif os.name == "nt":
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.GetCurrentProcess.restype = ctypes.c_void_p
        kernel.SetProcessAffinityMask.argtypes = ctypes.c_void_p, ctypes.c_size_t
        if not kernel.SetProcessAffinityMask(kernel.GetCurrentProcess(), (1 << threads) - 1):
            print(f"not kept to {threads} threads: Windows' error {ctypes.get_last_error()}")


def jobs(log: Path, main: str, cli_before: Path | None, cache: Path, against: Path | None) -> list[tuple[str, int, str | None, list[str]]]:
    """(name, slots, the job it waits for (ending in _: every other job so begun), command), the longest chains first."""
    # The two pools first, on a machine still empty (they waited for eight free slots at the end until 10.0), then the
    # drawn values, whose sources can be slow.
    found = [("help", 8, None, ["check_help.py"]), ("log_names", 8, None, ["check_log_names.py"]),
             *((f"drawn_{i}", 1, None, ["check_drawn_values.py", "--cache", f"{log}/drawn_cache", "--part", f"{i}/{DRAWN}"])
               for i in range(1, DRAWN + 1)),
             *((f"gui_{i}", 1, None, ["verify_gui.py", "--place", "+988+-3800", "--cache", str(cache), "--part", f"{i}/{WINDOW}"])
                for i in range(1, WINDOW + 1)),
             ("gui_alone", 1, "gui_", ["verify_gui.py", "--place", "+988+-3800", "--cache", str(cache), "--only", "window", "--group", "wheel,batch35,tab_keys"]),
             *((f"web_page_{i}", 1, None, ["verify_web.py", "--only", "page", "--cache", str(cache), "--part", f"{i}/{PAGE}"]) for i in range(1, PAGE + 1)),
             ("page_window", 4, None, ["verify_page_window.py", "--cache", str(cache)]),  # four Chromes at once, and two servers (batch 59.2)
             # main's tree exported once for its parts below
             *([("tree", 1, None, ["regress_charts.py", f"{log}/export", "--commit", main, "--only", "default", "--cache", str(cache)])]
               if against is None else [])]
    # The labels at the lines' ends and on the regression segments, in parts by their cases: some 15 minutes a part,
    # begun early (they began last until 10.32, the other slots empty for ten minutes).
    found += [(f"{name}_{i}", 1, None, [f"check_{name}.py", "--cache", str(cache), "--part", f"{i}/{LABELS}"])
              for name in ("end_labels", "reg_labels") for i in range(1, LABELS + 1)]
    for i in range(1, MADE_UP + 1):
        found.append((f"synth_{i}", 1, None, ["regress_charts.py", f"{log}/synth_after", "--synthetic", "--cache",
                                              f"{log}/synth_cache_{i}", "--part", f"{i}/{MADE_UP}", *(["--compare", f"{against}/synth_after"] if against else [])]))
    for i in range(1, REAL + 1):
        found.append((f"regress_{i}", 1, None, ["regress_charts.py", f"{log}/after", "--cache", str(cache), "--part", f"{i}/{REAL}",
                                                *(["--compare", f"{against}/after"] if against else [])]))
    for i in range(1, MADE_UP + 1) if against is None else ():
        found.append((f"main_synth_{i}", 1, f"synth_{i}",
                      ["regress_charts.py", f"{log}/main_synth_after", "--commit", main, "--synthetic", "--cache",
                       f"{log}/synth_main_cache_{i}", "--compare", f"{log}/synth_after", "--as-earlier", "--part", f"{i}/{MADE_UP}"]))
    for i in range(1, REAL + 1) if against is None else ():
        found.append((f"main_regress_{i}", 1, f"regress_{i}",
                      ["regress_charts.py", f"{log}/main_after", "--commit", main, "--cache", str(cache), "--compare",
                       f"{log}/after", "--as-earlier", "--part", f"{i}/{REAL}"]))
    found += [(f"web_charts_{i}", 1, None, ["verify_web.py", "--only", "charts", "--cache", str(cache), "--part", f"{i}/{PAGE_CHARTS}"])
              for i in range(1, PAGE_CHARTS + 1)]
    found.append(("cli", 1, None, ["verify_cli.py", f"{log}/cli_after.txt", *(["--compare", str(cli_before)] if cli_before else [])]))
    found += [(f"round_trip_{i}", 1, None, ["check_round_trip.py", "--part", f"{i}/{TRIPS}"]) for i in range(1, TRIPS + 1)]
    found += [(name, 1, None, [f"check_{name}.py"]) for name in SMALL]
    found += [("export", 1, None, ["check_export.py", "--no-files"]), ("saved_files", 1, None, ["check_export.py", "--only-files", "--cache", str(cache)])]
    found.append(("fx_after", 1, None, ["check_fx_after_fred.py"]))
    found.append(("redraw", 1, None, ["check_redraw.py", "--cache", str(cache)]))
    found.append(("multiples", 1, None, ["check_multiples.py", "--cache", str(cache)]))
    found += [(f"settings_{i}", 1, None, ["check_settings.py", "--cache", str(cache), "--part", f"{i}/{SETTINGS}"]) for i in range(1, SETTINGS + 1)]
    found += [("regression", 1, None, ["check_regression.py"]), ("refresh", 1, None, ["check_refresh.py"])]
    return found


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("tag", help="the run's folder under --out")
    parser.add_argument("main_rev", help="the revision the branch's charts are compared with")
    parser.add_argument("--out", type=Path, default=ROOT / "out")
    parser.add_argument("--cache", default="download_cache", help="the regression set's download cache, a folder of --out")
    parser.add_argument("--cli-before", help="an earlier record of verify_cli.py, a file of --out")
    parser.add_argument("--against", help="an earlier run's tag: the charts compared with that run's own, main's not drawn "
                        "(a branch on top of one just checked with the same cache)")
    parser.add_argument("--leave", type=int, default=THREADS_LEFT, help="the machine's threads left to everything else (default %(default)s)")
    parser.add_argument("--slots", type=int, help="how many jobs run at once (default: as many as the threads kept to)")
    parser.add_argument("--only", help="job names, comma-separated (a job waited for is not added)")
    args = parser.parse_args()
    threads = max(2, (os.cpu_count() or 4) - max(0, args.leave))
    keep_to(threads)
    args.slots = args.slots or threads
    out = args.out.resolve()
    log = out / args.tag
    log.mkdir(parents=True, exist_ok=True)
    waiting = jobs(log, args.main_rev, out / args.cli_before if args.cli_before else None, out / args.cache,
                   out / args.against if args.against else None)
    if args.only:
        waiting = [job for job in waiting if job[0] in args.only.split(",")]
    names = {job[0] for job in waiting}
    environment = os.environ | {"PYTHONIOENCODING": "utf-8", "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1",
                                "PYTHON_CPU_COUNT": str(threads)}  # what os.cpu_count() says in a check that starts processes of its own
    running: dict[str, tuple[subprocess.Popen, int, float]] = {}
    ended: dict[str, int] = {}
    summary = (log / "summary.txt").open("a", encoding="utf-8")
    start = time.time()
    while waiting or running:
        for name, (process, _slots, began) in list(running.items()):
            if process.poll() is not None:
                del running[name]
                ended[name] = process.returncode
                line = f"{name} exit={process.returncode} {time.time() - began:.0f}s at {time.time() - start:.0f}s"
                print(line, file=summary, flush=True)
        free = args.slots - sum(slots for _process, slots, _began in running.values())
        for job in list(waiting):
            name, slots, after, command = job
            before = {other for other in names if other != name and (other.startswith(after) if after.endswith("_") else other == after)} if after else set()
            if name.startswith("gui") and sum(other.startswith("gui") for other in running) >= WINDOWS_AT_ONCE:
                continue
            if min(slots, args.slots) <= free and before <= ended.keys():
                waiting.remove(job)
                free -= slots
                flags = getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0) if not name.startswith("gui") else 0  # Windows' alone
                with (log / f"{name}.log").open("wb") as sink:
                    running[name] = (subprocess.Popen([sys.executable, f"tools/{command[0]}", *command[1:]], cwd=ROOT, env=environment,
                                                      stdout=sink, stderr=subprocess.STDOUT, creationflags=flags), slots, time.time())
        time.sleep(0.5)
    print(f"all ended in {time.time() - start:.0f} s; exit codes not 0: {({n: c for n, c in ended.items() if c}) or 'none'}")
    for which in ("main_regress", "main_synth") if args.against is None else ("regress", "synth"):
        found = re.findall(r"chart_\d+\.png:[A-Z]+(?:\(moved)?", "".join(
            path.read_text(encoding="utf-8", errors="replace") for path in log.glob(f"{which}_[0-9].log")))
        print(f"{which}: {regress_charts.summed(found)}")
    if (log / "cli.log").exists():
        print("cli:", *(log / "cli.log").read_text(encoding="utf-8", errors="replace").splitlines()[-1:])
    return 1 if any(ended.values()) else 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Check that the two comparing tools pair what they compare properly, and still catch a change.

``regress_charts.py --compare`` pairs a case's charts by what they hold, and ``verify_cli.py --compare`` the command
lines by the case itself. Both paired by position until 2026-12-27, and called correct builds wrong: every chart after an
added one, and every command line after one put among the others, was held against its neighbour. A comparison that says
"identical" too readily is worse, so each way a chart or a record can change is tried here too. With no network and
nothing of the program drawn, on made-up charts and records in a temporary folder:

* the charts: all the same; one added, first, among the others and last; one altered, by a pixel; one lost; one altered
  beside one added and beside one lost (all of them altered too); two that hold the same; two that changed places; ten and
  more, by their numbers; a new case, one drawn no more, and one the tree's set has no longer;
* what the tool says and its exit code, run as ``run_checks.py`` reads it, and with ``--as-earlier``, ``--only`` and ``--part``;
* a case whose options a version refuses: new, or drawn by its own set's line, where the version is the earlier one; the
  end of the run where it is the one checked;
* the download cache the harnesses share: a request that met a server's error left alone for ten minutes, one a check made up not;
* the command lines: cases put among the others; one changed, one gone, one listed twice, a help text with empty lines.

    python tools/check_pairing.py

Exit status 0 only if every check passes.
"""

from __future__ import annotations

import contextlib
import io
import os
import sys
import tempfile
import time
import types
from pathlib import Path

import numpy as np
import requests
import urllib3
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))

import regress_charts  # noqa: E402
import verify_cli  # noqa: E402

results: list[bool] = []


def check(name: str, got: object, want: object) -> None:
    results.append(got == want)
    print(f"{'ok  ' if got == want else 'FAIL'} {name}" + ("" if got == want else f"  [got {got!r}, wanted {want!r}]"))


def chart(kind: int, altered: int = 0) -> np.ndarray:
    """A made-up chart: a white picture with a curve that is ``kind``'s own; ``altered`` pixels of it another grey."""
    picture = np.full((200, 320, 3), 255, dtype=np.uint8)
    across = np.arange(320)
    height = (100 + 80 * np.sin(across / 320 * 6.28 * (1 + kind % 7) + kind)).astype(int)
    for thick in range(4):
        picture[height + thick, across] = 0
    picture[0, :altered] = 90
    return picture


def folder(run: Path, case: str, charts: list[np.ndarray]) -> None:
    """Write ``charts`` as a run's case, chart_1.png and on."""
    (run / case).mkdir(parents=True)
    for number, picture in enumerate(charts, start=1):
        Image.fromarray(picture).save(run / case / f"chart_{number}.png")


def told(earlier: list[np.ndarray], later: list[np.ndarray]) -> str:
    """What the tool says of a case's charts in two runs, chart_N.png shortened to N."""
    with tempfile.TemporaryDirectory() as temporary:
        for run, charts in (("earlier", earlier), ("later", later)):
            folder(Path(temporary, run), "case", charts)
        found = regress_charts.verdicts(*(regress_charts.charts_in(Path(temporary, run, "case")) for run in ("earlier", "later")))
    return " ".join(found).replace("chart_", "").replace(".png", "")


def compared(*options: str, run: Path, other: Path) -> tuple[int, list[str]]:
    """The exit code and the lines of ``regress_charts.py RUN --compare OTHER --drawn``."""
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        code = regress_charts.main([str(run), "--compare", str(other), "--drawn", *options])
    return code, [" ".join(line.split()) for line in said.getvalue().splitlines()]


CA, US, GOLD, COMPARED = (chart(kind) for kind in range(4))
CA2, US2, GOLD2, COMPARED2 = (chart(kind, altered=200) for kind in range(4))

check("the same charts", told([CA, US], [CA, US]), "1:IDENTICAL 2:IDENTICAL")
check("one added among the others", told([CA, US, COMPARED], [CA, US, GOLD, COMPARED]), "1:IDENTICAL 2:IDENTICAL 3:NEW 4:IDENTICAL(moved, was 3)")
check("one added first", told([CA, US], [GOLD, CA, US]), "1:NEW 2:IDENTICAL(moved, was 1) 3:IDENTICAL(moved, was 2)")
check("one added last", told([CA, US], [CA, US, GOLD]), "1:IDENTICAL 2:IDENTICAL 3:NEW")
check("one altered by a single pixel", told([CA, US], [CA, chart(1, altered=1)]), "1:IDENTICAL 2:DIFFER")
check("one lost from among the others", told([CA, US, COMPARED], [CA, COMPARED]), "1:IDENTICAL 2:IDENTICAL(moved, was 3) 2:LOST")
check("the last one lost", told([CA, US], [CA]), "1:IDENTICAL 2:LOST")
check("one altered beside one added before it", told([CA, COMPARED], [CA, GOLD, COMPARED2]), "1:IDENTICAL 2:NEW 3:DIFFER(moved, was 2)")
check("one altered beside one added after it", told([CA, US], [CA, US2, GOLD]), "1:IDENTICAL 2:DIFFER 3:NEW")
check("all altered and one added", told([CA, US, COMPARED], [CA2, US2, GOLD, COMPARED2]), "1:DIFFER 2:DIFFER 3:NEW 4:DIFFER(moved, was 3)")
check("all altered and one lost", told([CA, US, GOLD, COMPARED], [CA2, GOLD2, COMPARED2]), "1:DIFFER 2:DIFFER(moved, was 3) 3:DIFFER(moved, was 4) 2:LOST")
check("one of two that hold the same lost", told([CA, CA, US], [CA, US]), "1:IDENTICAL 2:IDENTICAL(moved, was 3) 2:LOST")
check("a second that holds the same added", told([CA, US], [CA, US, CA]), "1:IDENTICAL 2:IDENTICAL 3:NEW")
check("two that changed places", told([CA, US], [US, CA]), "1:IDENTICAL(moved, was 2) 2:IDENTICAL(moved, was 1)")
check("one that takes another's place", told([CA, US], [CA, GOLD]), "1:IDENTICAL 2:DIFFER")
many = [chart(kind) for kind in range(12)]
check("one lost of twelve, by their numbers and not their letters", told(many, many[:9] + many[10:]),
      " ".join([*(f"{n}:IDENTICAL" for n in range(1, 10)), "10:IDENTICAL(moved, was 11)", "11:IDENTICAL(moved, was 12)", "10:LOST"]))
check("a chart of another size", told([CA, US], [CA, US, GOLD[:100]]), "1:IDENTICAL 2:IDENTICAL 3:NEW")

with tempfile.TemporaryDirectory() as temporary:
    before, after, damaged = (Path(temporary, name) for name in ("before", "after", "damaged"))
    for run, last in ((before, [CA, COMPARED]), (after, [CA, GOLD, COMPARED]), (damaged, [CA, GOLD, COMPARED2])):
        folder(run, "default", [CA, US])
        folder(run, "c_r", last)
    check("two runs all the same: exit 0", compared(run=before, other=before)[0], 0)
    check("... and said so", compared(run=before, other=before)[1][-1], "[regress] ALL IDENTICAL: 4 IDENTICAL")
    code, lines = compared(run=after, other=before)
    check("a chart added: exit 1, to be looked at", code, 1)
    check("... every earlier chart said to be identical", lines[-1], "[regress] EVERY EARLIER CHART IDENTICAL: 4 IDENTICAL (1 moved), 1 NEW")
    code, lines = compared(run=damaged, other=before)
    check("a chart altered beside it: exit 1", code, 1)
    check("... and said to differ", lines[-1], "[regress] SOME DIFFER: 3 IDENTICAL, 1 DIFFER, 1 NEW")
    check("the earlier run drawn after the later, as main's is: what is new still NEW", compared("--as-earlier", run=before, other=after)[1][-1],
          "[regress] EVERY EARLIER CHART IDENTICAL: 4 IDENTICAL (1 moved), 1 NEW")
    check("one case alone", compared("--only", "default", run=damaged, other=before), (0, [
        f"[regress] comparing 1 case(s) of {damaged}, drawing nothing",
        f"default {' '.join(regress_charts.CASES['default'])} 2 chart(s) chart_1.png:IDENTICAL chart_2.png:IDENTICAL", "[regress] ALL IDENTICAL: 2 IDENTICAL"]))
    folder(after, "u2001", [US])
    lines = compared(run=after, other=before)[1]
    check("a case the earlier run has not", [line.partition(" chart(s) ")[2] for line in lines if line.startswith("u2001 ")], ["NEW CASE chart_1.png:NEW"])
    folder(before, "no_such_case", [CA, US])
    code, lines = compared(run=after, other=before)
    check("a case gone from the set: its charts lost", (code, [line for line in lines if line.startswith("no_such_case")], lines[-1]), (1, [
        "no_such_case (not in this tree's set) 0 chart(s) chart_1.png:LOST chart_2.png:LOST"], "[regress] SOME DIFFER: 4 IDENTICAL (1 moved), 2 LOST, 2 NEW"))
    in_parts = [line for part in ("1/3", "2/3", "3/3") for line in compared("--part", part, run=after, other=before)[1] if " chart(s) " in line]
    check("in three parts: each case once", sorted(in_parts), sorted(line for line in lines if " chart(s) " in line))
    check("two empty runs: nothing compared is no pass", compared("--only", "c2015", run=after, other=before)[0], 1)
    with contextlib.redirect_stderr(io.StringIO()):
        try:
            code = compared(run=after, other=Path(temporary, "misspelt"))[0]
        except SystemExit as exc:
            code = exc.code
    check("a folder that is not there: refused before anything is drawn", code, 2)



def reads(line: list[str]) -> None:
    """A made-up earlier version's parser: it has ``-c`` and ``--comm:gold``, and ends otherwise at ``--crash``."""
    for token in line:
        if token == "--crash":
            sys.exit(1)
        if token not in (regress_charts.PINNED_END, "-c", "--comm:gold"):
            print(f"usage: ratesplot\nratesplot: error: {token}: not known", file=sys.stderr)
            sys.exit(2)


check("an earlier version that takes a case's options draws by them", regress_charts.earlier_line(reads, ["-c"], ["--comm:gold"]), (["-c"], []))
check("... that refuses them, the case new: nothing drawn", regress_charts.earlier_line(reads, ["-c", "--comm:wti"], None),
      (None, ["Refused by the earlier version, whose set has no such case: --comm:wti: not known"]))
check("... that refuses them and has the case: drawn by its own line", regress_charts.earlier_line(reads, ["--comm:gold,wti"], ["--comm:gold"]),
      (["--comm:gold"], ["Refused by the earlier version, drawn by its own set's line, --comm:gold: --comm:gold,wti: not known"]))
try:
    ended: object = regress_charts.earlier_line(reads, ["--crash"], ["-c"])
except SystemExit as exc:
    ended = exc.code
check("... that ends otherwise than by a refusal: passed on", ended, 1)


def drawn(*options: str) -> tuple[object, list[str]]:
    """The exit code and the lines of the tool told to draw a case this tree refuses, then one its set has not: nothing is drawn or asked for."""
    said = io.StringIO()
    with contextlib.redirect_stdout(said), contextlib.redirect_stderr(io.StringIO()):
        try:
            code: object = regress_charts.main(list(options))
        except SystemExit as exc:
            code = exc.code
    return code, [" ".join(line.split()) for line in said.getvalue().splitlines()]


regress_charts.CASES["refused"] = ["--no-such-option"]
with tempfile.TemporaryDirectory() as temporary:
    folder(Path(temporary, "after"), "refused", [CA])
    folder(Path(temporary, "after"), "gone", [US])
    folder(Path(temporary, "main"), "refused", [GOLD, US])  # an earlier drawing's
    tree = str(Path(__file__).resolve().parents[1])
    only = [name for name in regress_charts.CASES if name != "refused"]
    kept = {name: regress_charts.CASES.pop(name) for name in only}
    here = [str(Path(temporary, "main")), "--compare", str(Path(temporary, "after")), "--cache", str(Path(temporary, "cache"))]
    code, lines = drawn(*here, "--root", tree, "--as-earlier")
    check("the earlier version refuses a new case: NEW, its old drawings gone, and the part goes on", (code, [
        line for line in lines if line.startswith(("refused", "Refused", "gone"))], lines[-1]), (1, [
            "refused --no-such-option 0 chart(s) NEW CASE chart_1.png:NEW",
            "Refused by the earlier version, whose set has no such case: unrecognized arguments: --no-such-option",
            "gone (not in this tree's set) 0 chart(s) NEW CASE chart_1.png:NEW"], "[regress] EVERY EARLIER CHART IDENTICAL: 2 NEW"))
    check("... no chart of it left in its folder", regress_charts.charts_in(Path(temporary, "main", "refused")), [])
    check("the version checked refuses it: the run ends, exit 2", drawn(*here)[0], 2)
    check("... another tree's too, where it is not the earlier one", drawn(*here, "--root", tree)[0], 2)
    del regress_charts.CASES["refused"]
    regress_charts.CASES.update(kept)

with tempfile.TemporaryDirectory() as temporary:
    program = types.SimpleNamespace(_cached=None)
    regress_charts.install_disk_cache(program, Path(temporary))
    asked: list[str] = []

    def asks(key: str, status: int, raw: object = None) -> str:
        """What the cache gives for ``key``, its server answering ``status`` (``raw``: the connection's own response, None a made-up one)."""
        def download() -> str:
            asked.append(key)
            if status != 200:
                response = requests.Response()
                response.status_code, response.url, response.raw = status, "https://made.up/" + key, raw
                raise requests.HTTPError(f"{status} for {key}", response=response)
            return "an answer"

        try:
            return program._cached((key,), download)
        except requests.HTTPError as failure:
            return f"{failure}, status {failure.response.status_code}"

    wire = urllib3.HTTPResponse()
    check("a server's error: raised, then raised again without asking", ([asks("down", 503, wire) for _ in range(3)], asked), (["503 for down, status 503"] * 3, ["down"]))
    for note in Path(temporary).glob("*.failed"):
        os.utime(note, (time.time() - regress_charts.FAILED_FOR_SECONDS - 1,) * 2)
    check("... ten minutes later asked again, and its answer kept", ([asks("down", 200), asks("down", 503, wire)], asked), (["an answer", "an answer"], ["down", "down"]))
    asked.clear()
    check("a refusal of the request itself (404): asked each time, as before", ([asks("none", 404, wire) for _ in range(2)], asked), (["404 for none, status 404"] * 2, ["none", "none"]))
    asked.clear()
    check("a server's error a check has made up: asked each time", ([asks("made", 503) for _ in range(2)], asked), (["503 for made, status 503"] * 2, ["made", "made"]))

HELP = ("['--help']", "exit 0\nstdout:\nusage: ratesplot\n\n### a heading in a text\n\nthe end")
FIRST, SECOND, THIRD = ("['-c']", "config show_us=False"), ("['--g']", "config show_gdp=True"), ("['--no-g']", "config (all defaults)")


def lines_told(before: list[tuple[str, str]], after: list[tuple[str, str]]) -> tuple[bool, list[str]]:
    """Whether ``verify_cli`` finds two records' cases unchanged, and the verdicts it prints, the counts last."""
    said = io.StringIO()
    with tempfile.TemporaryDirectory() as temporary, contextlib.redirect_stdout(said):
        paths = [Path(temporary, name) for name in ("before.txt", "after.txt")]
        for path, cases in zip(paths, (before, after)):
            path.write_text("\n\n".join(f"### {case}\n{result}" for case, result in cases) + "\n", encoding="utf-8")
        same = verify_cli.compare(*paths)
    return same, [line.removeprefix("[verify_cli] ") for line in said.getvalue().splitlines() if line.startswith(("DIFFER", "NEW", "GONE", "[verify_cli]"))]


check("command lines all the same", lines_told([FIRST, HELP, SECOND], [FIRST, HELP, SECOND]), (True, ["3 IDENTICAL, 0 DIFFER, 0 NEW, 0 GONE"]))
check("one put among the others", lines_told([FIRST, HELP, SECOND], [FIRST, THIRD, HELP, SECOND]), (True, [f"NEW {THIRD[0]}", "3 IDENTICAL, 0 DIFFER, 1 NEW, 0 GONE"]))
check("one put among them and one changed", lines_told([FIRST, SECOND], [THIRD, FIRST, (SECOND[0], "exit 2")]),
      (False, [f"DIFFER {SECOND[0]}", f"NEW {THIRD[0]}", "1 IDENTICAL, 1 DIFFER, 1 NEW, 0 GONE"]))
check("one gone", lines_told([FIRST, SECOND, THIRD], [FIRST, THIRD]), (False, [f"GONE {SECOND[0]}", "2 IDENTICAL, 0 DIFFER, 0 NEW, 1 GONE"]))
check("as many as before, one gone and one new", lines_told([FIRST, SECOND], [FIRST, THIRD]), (False, [f"NEW {THIRD[0]}", f"GONE {SECOND[0]}", "1 IDENTICAL, 0 DIFFER, 1 NEW, 1 GONE"]))
check("one listed twice, the second changed", lines_told([FIRST, SECOND, FIRST], [FIRST, SECOND, (FIRST[0], "exit 2")]), (False, [f"DIFFER {FIRST[0]}", "2 IDENTICAL, 1 DIFFER, 0 NEW, 0 GONE"]))
check("the last line of a help changed", lines_told([HELP, FIRST], [(HELP[0], HELP[1] + "."), FIRST]), (False, [f"DIFFER {HELP[0]}", "1 IDENTICAL, 1 DIFFER, 0 NEW, 0 GONE"]))

failed = results.count(False)
print(f"\n{len(results) - failed} of {len(results)} checks passed")
sys.exit(1 if failed else 0)

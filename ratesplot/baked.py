"""The live sources' history, baked into the package as data files (batch 19.2).

Terry, 2026-10-21 (decision 45): every live source's history baked into
the package, only the recent part fetched live, for "long-term
stability": a new install, a colleague's copy and the web page after each
Reboot all start with the history in hand, and a source that is down, or
gone, is still drawn to the bake's last date. Re-baked daily (decision 49)
by a separate job whose result is committed; the running program never
writes these files. Begun with the Bank of England's database, 2026-10-21;
then the Bank of Canada's Valet, FRED, the ECB's Data Portal, Eurostat, the
ONS, the Bundesbank and Statistics Canada, 2026-10-22.

The files: ``ratesplot/data/SOURCE/CODE.csv``, one series each, written
only by the bake (``ratesplot.bake``, run by ``tools/bake_archives.py``):
comment lines starting ``#`` (what the series is), then the header
``date,value`` and one row for each date the source gives, oldest first,
dated ``YYYY-MM-DD``, the value as Python writes a float (``repr``: the
shortest text that reads back as the same number; ``write_series`` checks
that it does). A row with no value is a date the source lists without one:
FRED's daily yields have a row for every weekday, empty on a market
holiday, and the program's gap-filling counts those rows (``us_data``), so
the bake keeps them (read as NaN). The other sources' bakes leave such
dates out. Plain text, not compressed: a daily re-bake adds a
few lines, which git stores as a small change, where a compressed file
would be stored whole again every day. Nothing in a file says when it was
baked, so a file changes only when its source has new or revised values;
its last date says how far it reaches.

A drawing asks the source only for the recent part (``with_recent_part``):
from a while before the bake's last value (``config.RECENT_PART_UNREVISED``
or ``RECENT_PART_REVISED``, the source's own), so that late values and
revisions in that span arrive. The baked values and the recent part are
one series, so they meet without a ramp, unlike the joins of different
sources (``joins.chain``): the bake's values before the recent part's
first date, the source's from it on. A source that cannot be asked for part
of a series (the ONS) is asked for the whole, and only its values from that
date on are taken. The Bundesbank's download is always whole too, but the
same database's SDMX web service can be asked from a date, so its recent
part is asked of that; so are Statistics Canada's tables, whose ZIPs are
whole and whose WDS answers each vector from a date.

A chart that ends more than a year before a series' recent part begins
asks for nothing (``chart_ending``): the bake holds every value it draws.
"""

from __future__ import annotations

import contextlib
import io
import os
import threading
from pathlib import Path
from typing import Callable, Iterator, Sequence

import pandas as pd

from .config import CHART_READS_PAST_END, DATE_COLUMN, GITHUB_RAW_HOST
from .http import PUBLISHED_BAKE_LABEL, baked_alone, published_bake, source_name

# The package's data files; a harness may point it elsewhere (tools/synthetic_sources.py).
DATA_FOLDER = Path(__file__).resolve().with_name("data")
_HEADER = "date,value"


def data_file(source: str, code: str) -> Path:
    """``ratesplot/data/SOURCE/CODE.csv``: where series ``code`` of ``source`` is baked."""
    return DATA_FOLDER / source / f"{code}.csv"


def parse_series(text: str, code: str) -> pd.Series:
    """Read a baked file's text: a float series named ``code``, indexed by date; raises if it is not in the bake's form.

    The values are read by Python's ``float``, which gives back exactly the
    float whose ``repr`` the bake wrote: the very float the live download
    gave. pandas' own conversion from text can be a unit in the last place
    off for a value written with 17 digits (``0.30000000000000004`` reads as
    0.3; tools/check_baked.py). A row with no value reads as NaN (a date the
    source lists without one); a value written that is not a number, "nan"
    among them, raises.
    """
    frame = pd.read_csv(io.StringIO(text), comment="#", dtype=str, keep_default_na=False)
    if list(frame.columns) != ["date", "value"]:
        raise ValueError(f"baked {code}: expected the columns date,value, got {list(frame.columns)}")
    dates = pd.DatetimeIndex(pd.to_datetime(frame["date"], format="%Y-%m-%d"), name=DATE_COLUMN)
    written = [text for text in frame["value"] if text != ""]
    values = pd.Series([float(text) if text != "" else float("nan") for text in frame["value"]], index=dates, dtype=float, name=code)
    if values.count() != len(written):
        raise ValueError(f"baked {code}: a value that is not a number")
    if not dates.is_monotonic_increasing or dates.has_duplicates:
        raise ValueError(f"baked {code}: its dates are not in order, each once")
    return values


def format_series(series: pd.Series, comment: str) -> str:
    """The text of a baked file: ``comment`` (one ``#`` line per line), the header, a row per date (an empty value for NaN)."""
    lines = [f"# {line}".rstrip() for line in comment.splitlines()] + [_HEADER]
    lines += [f"{day:%Y-%m-%d}," + ("" if pd.isna(value) else repr(float(value))) for day, value in series.items()]
    return "\n".join(lines) + "\n"


def write_series(path: Path, series: pd.Series, comment: str) -> None:
    """Write ``series`` as a baked file at ``path``, replacing the one there at once (the bake and the harnesses only).

    The text is read back first and must give ``series`` exactly (its dates,
    the dates without a value, and every float), so a file is never written
    that would draw anything else. Written in text mode, as the bake writes
    the data modules: CRLF on Windows, LF elsewhere; git stores LF either way.
    """
    text = format_series(series, comment)
    expected = series.astype(float).rename(series.name)
    back = parse_series(text, str(series.name))
    if not back.index.equals(expected.index) or not back.equals(expected):
        raise ValueError(f"baked {series.name}: its text does not read back as the series downloaded")
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f"{path.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    try:
        temporary.write_text(text, encoding="utf-8")
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


# Each file read, by its path: its stamp (modified time and size) when read, and the series (None: no file). A file is
# read again when its stamp changes (batch 54.20): the web page runs for days between Reboots, and the cloud pulls a
# person's push into its copy meanwhile; not the daily job's commits, whose bakes ``newer_published`` reads.
_files_read: dict[Path, tuple[tuple[int, int] | None, pd.Series | None]] = {}
_files_read_lock = threading.Lock()


def _read(path: Path) -> pd.Series | None:
    """The series baked at ``path``, read again only when the file changes (above); None if there is no file."""
    try:
        status = path.stat()
        stamp: tuple[int, int] | None = (status.st_mtime_ns, status.st_size)
    except FileNotFoundError:
        stamp = None
    with _files_read_lock:
        known = _files_read.get(path)
    if known is not None and known[0] == stamp:
        return known[1]
    if stamp is None:
        series = None
    else:
        try:
            series = parse_series(path.read_text(encoding="utf-8"), path.stem)
        except FileNotFoundError:
            stamp, series = None, None
    with _files_read_lock:
        _files_read[path] = (stamp, series)
    return series


def read_series(source: str, code: str) -> pd.Series | None:
    """Return series ``code`` of ``source`` as baked (a copy, the caller's own), or None if it has not been baked."""
    series = _read(data_file(source, code))
    return None if series is None else series.copy()


def forget_read_files() -> None:
    """Read the files again at their next use (a harness that has just written or moved them)."""
    with _files_read_lock:
        _files_read.clear()


# The last day of the chart the calling thread is preparing (``chart_ending``), None outside one.
_chart = threading.local()


@contextlib.contextmanager
def chart_ending(end: pd.Timestamp) -> Iterator[None]:
    """Within it, the calling thread prepares a chart ending on ``end``: a series whose recent part begins more than a year after ``end`` is its bake alone, with no request.

    Plan 19.2 (b): "A chart ending before that part fetches nothing." The
    recent part brings only values dated from its first day on (revisions,
    new values), and a chart reads a series no further than one of its
    periods past its last day (``config.CHART_READS_PAST_END``, a year: a
    monthly rate dated by the month's last day and drawn across it; a value
    per person on the chart's last day, between two figures of the
    population). So the bake holds every value such a chart draws, and the
    chart is the same, byte for byte. Measured, not assumed (2026-10-23,
    ratesplot_measurements_2026-10-22h): 66 charts of the four nations, each
    measure, the levels, the yield axis's other curves, -l and --reg, each
    drawn again with every baked series altered from a day after its end on
    (each value revised, or every other one withdrawn and one added); 10
    changed, from values dated less than 92 days after the end, none with
    the values altered from 92 days or a year after it on. Nothing is said:
    nothing was asked.

    Set by each nation's ``plotting.prepare_*`` around its fetches; outside
    one (the bake, the checks of the sources) every recent part is asked for.
    One thread's chart does not reach another's: the nations prepared side by
    side (``http.in_parallel``) each set their own.
    """
    previous = getattr(_chart, "end", None)
    _chart.end = end
    try:
        yield
    finally:
        _chart.end = previous


def _before_the_chart_ends(start: pd.Timestamp) -> bool:
    """Whether a recent part beginning on ``start`` may hold anything the chart being prepared draws (always, outside a chart)."""
    end = getattr(_chart, "end", None)
    return end is None or start <= end + CHART_READS_PAST_END


def chart_reaches(day: pd.Timestamp) -> bool:
    """Whether the chart being prepared ends on ``day`` or after it (always, outside a chart)."""
    end = getattr(_chart, "end", None)
    return end is None or end >= day


def _recent_start(baked: pd.Series, recent: pd.DateOffset, stopped: pd.Timestamp | None) -> pd.Timestamp | None:
    """The day a baked series' recent part is asked from (``with_recent_part``); None where it is not asked: the series stopped, or the chart ending a year before that day."""
    if stopped is not None:
        return None
    start = baked.last_valid_index() - recent
    return start if _before_the_chart_ends(start) else None


def recent_start(source: str, code: str, recent: pd.DateOffset, *, stopped: pd.Timestamp | None = None) -> pd.Timestamp | None:
    """The day ``with_recent_part`` would ask series ``code``'s recent part from, by its own rule; None where it would ask none, or would ask for the whole series (not baked).

    For asking several of a source's series in one request before each is
    read (batch 54.8 (a), FRED's: ``us_data.fred_ahead``), each from the day
    its own reading would ask, so that reading finds it kept.
    """
    baked = read_series(source, code)
    if baked is None or baked.count() == 0:
        return None
    return _recent_start(baked, recent, stopped)


# The last answer of ``http.published_bake`` parsed for each series: (its bytes, the series), so that a kept answer is
# not parsed again at each drawing (the longest, 16,000 days, in some 20 ms).
_published_read: dict[tuple[str, str], tuple[bytes, pd.Series]] = {}


def newer_published(source: str, code: str, label: str, baked: pd.Series, group: str = PUBLISHED_BAKE_LABEL, drawn_to: pd.Timestamp | None = None) -> pd.Series:
    """``baked``, or the series as the daily job last baked it, read from the repository on GitHub, where that reaches further (54.20's page part, 9.48).

    For a series whose source is not asked (FRED's on the web page; those no
    drawing may ask, ``newest_bake``), or did
    not answer (the Treasury's daily debt, 54.32); ``group`` is the message
    log's name for the download: the
    page's own files stay as its last Reboot left them, since the cloud does
    not pull the job's commits (found live 2026-12-22: Rebooted at 08:52
    UTC, the job's bake pushed at 08:58, the page still drew DGS10 to the
    bake before at 09:11). The whole file is taken, its history with it, so
    the series drawn is one day's bake, never two joined; one reaching no
    further (a revision alone, which a person merges and the cloud then
    pulls) leaves ``baked``. If GitHub fails, ``baked``, with a warning
    naming GitHub, ``label`` ("FRED DGS10") and the last date drawn
    (``http.baked_alone``; ``drawn_to`` where the caller has later values from
    elsewhere), its last good copy before that, as any source's.
    """
    try:
        body = published_bake(source, code, group)
        known = _published_read.get((source, code))
        if known is None or known[0] != body:
            known = _published_read[(source, code)] = (body, parse_series(body.decode("utf-8"), code))
        published = known[1]
    except Exception as exc:
        baked_alone(f"{source_name(GITHUB_RAW_HOST)} {label}", exc, drawn_to or baked.last_valid_index())
        return baked
    if published.count() and published.last_valid_index() > baked.last_valid_index():
        return published.copy()
    return baked


def newest_bake(source: str, code: str, label: str, group: str, *, newer_after: pd.DateOffset, drawn_to: pd.Timestamp | None = None) -> pd.Series | None:
    """Series ``code`` of a source no drawing asks (the Reserve Bank of India's, China's Ministry of Finance's; Brazil's Treasury's, slow on some days; the Swiss National Bank's, which asks not to be polled), as baked, or as the daily job has baked it since, read from GitHub (``newer_published``); None if it is not baked.

    Without it such a series would stand still in every copy of the program
    between two pulls, and on the page between two Reboots (decision 271).
    GitHub is asked only where it can hold a value the chart draws: not for a
    chart that ends by the bake's last value, and not before ``newer_after`` of
    it, the soonest the job can have baked another. ``drawn_to`` as ``newer_published`` takes it.
    """
    baked = read_series(source, code)
    if baked is None or baked.count() == 0:
        return baked
    last, end = baked.last_valid_index(), getattr(_chart, "end", None)
    if (end is not None and end <= last) or pd.Timestamp.now(tz="UTC").tz_localize(None).normalize() < last + newer_after:
        return baked
    return newer_published(source, code, label, baked, group, drawn_to)


def with_recent_part(
    source: str,
    code: str,
    label: str,
    fetch: Callable[[pd.Timestamp | None], pd.Series],
    recent: pd.DateOffset,
    *,
    passes: tuple[type[Exception], ...] = (),
    stopped: pd.Timestamp | None = None,
    bake_only: bool = False,
) -> pd.Series:
    """Return series ``code``: its baked history, then its recent part asked for live.

    ``fetch(start)`` asks the source for its values from ``start`` on;
    ``fetch(None)`` for every value, which is what a series not yet baked
    gets, as before batch 19.2. The recent part begins ``recent`` before
    the bake's last date, so a bake left behind (a re-bake that stopped, a
    copy not updated) is still followed by every newer value. Values before
    ``start`` in the answer are left out: a source that sends more than it
    was asked for (the ONS's, always whole) changes nothing.

    If the recent part fails, the baked history alone, with a warning naming
    ``label`` and the bake's last date (decision 45): in a drawing, among its
    source's at the drawing's end, one for the source (``http.baked_alone``,
    batch 19.4); ``label`` begins with the source's name (``config.SOURCE_NAMES``),
    "FRED DGS10". The request's last good
    copy (batch 20), where there is one, is drawn before that, by the
    download cache, which names it at the drawing's end. The bake's last date
    is its last with a value (a row without one, FRED's, is not counted).
    A failure of a type in ``passes`` is raised to the caller instead, which
    then says what it draws: the Bundesbank's bot check, which
    ``de_data.fetch_de_yields`` names once for all its series, asking the
    Bundesbank nothing more in that drawing.

    A series whose source has stopped is its bake alone, with no request and
    no warning (batch 19.3, Terry's decision 51, 2026-10-22): ``stopped``,
    the date of its last value, declared by the caller beside the series
    (as decision 44 declares how a rate holds), never read from the dates,
    which cannot tell a stopped series from one published late (FRED's
    annual state and local interest is dated 2025-01-01 and is live). The
    daily job re-bakes it as every other series, so a revision, or the
    series starting again, still reaches the bake (tools/check_baked.py
    checks that each bake ends on its declared date). Not baked, it is
    asked for whole, as any series not yet baked.

    A chart that ends more than a year before the recent part's first day
    (``chart_ending``) gets the bake alone too, with no request and no
    warning (19.2 (b)). A series whose source is not asked at all
    (``bake_only``: FRED's on the web page, batch 54.20) is its bake alone
    too, but the newest the daily job has made (``newer_published``) where
    a recent part would have been asked for.
    """
    baked = read_series(source, code)
    if baked is None or baked.count() == 0:
        return fetch(None)
    start = _recent_start(baked, recent, stopped)
    if start is None:
        return baked
    if bake_only:
        return newer_published(source, code, label, baked)
    last = baked.last_valid_index()
    try:
        live = fetch(start)
    except passes:
        raise
    except Exception as exc:
        baked_alone(label, exc, last)
        return baked
    return pd.concat([baked.loc[baked.index < start], live.loc[live.index >= start]])


def frame_with_recent_part(
    source: str,
    codes: Sequence[str],
    label: str,
    fetch: Callable[[pd.Timestamp | None], pd.DataFrame],
    recent: pd.DateOffset,
) -> pd.DataFrame:
    """Return series ``codes`` of ``source``, which one request gives together (a group), as a frame: their baked history, then their recent part.

    ``with_recent_part`` for a request that answers several series at once
    (the Bank of Canada's benchmark yields, a Eurostat dataset's sectors):
    ``fetch(start)`` asks for the group from ``start`` on, ``fetch(None)``
    for every value, which is what the group gets, as before batch 19.2, if
    any of ``codes`` is not baked.
    The recent part begins ``recent`` before the earliest of the bakes' last
    dates, so each series gets every newer value. The frame's columns are
    ``codes``, in their order, and its rows every date on which any of them
    has a value (a date the group lists with no value in any of them is not
    in the bake). If the recent part fails, or lacks one of ``codes``, the
    baked history alone, with a warning naming ``label`` (as above) and the bake's last
    date. A chart that ends more than a year before the recent part's first
    day gets the baked history alone, with no request and no warning
    (``chart_ending``).
    """
    bakes = [read_series(source, code) for code in codes]
    if any(series is None or series.empty for series in bakes):
        return fetch(None)
    start = min(series.index[-1] for series in bakes) - recent
    # sort_index: concat along columns does not sort the dates one series lacks.
    history = pd.concat(bakes, axis=1).sort_index()
    if not _before_the_chart_ends(start):
        return history
    try:
        live = fetch(start)[list(codes)]
    except Exception as exc:
        baked_alone(label, exc, history.index[-1])
        return history
    return pd.concat([history.loc[history.index < start], live.loc[live.index >= start]])

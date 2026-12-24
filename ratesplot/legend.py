"""Legend auto-placement and figure title/layout finishing.

Matplotlib's ``loc="best"`` considers only nine anchor positions and ignores
lines drawn on a twin axis, so the legend is placed here instead:

1. The figure layout (title, subtitle, margins, x-limits) is finalised first,
   because moving the axes afterwards would invalidate everything below.
2. Every line on every axis of the figure is sampled a few pixels apart and
   rasterised into a coarse occupancy grid covering the axes area
   (``occupancy``). With -l the value labels at the line ends (``endlabels``),
   and with --reg the rate labels of the regression pieces (``regression``),
   fill their cells too.
3. Candidate legend *shapes* are tried in preference order: the default two
   columns at full size, then other column counts, then the same shapes at
   reduced font sizes. Each shape is measured, and every position at which
   it fits inside the axes is scored in O(1) with a summed-area table.
4. The first shape that can be placed without covering any sampled point
   wins. Of its positions that cover nothing, only those at least
   ``_FRAME_MARGIN_PX`` from the axes frame are considered, or if there are
   none those as far from it as any. If some of them keep it at least
   ``_TARGET_MARGIN_PX`` from every line, the one nearest an axes corner is
   used. Otherwise the target is treated as aspirational: the legend goes
   where it is furthest from both the lines and the axes frame, i.e. centred
   in the largest pocket.
5. If no shape fits anywhere without covering a line, a place that covers no
   -l or --reg label and only a little of the lines is taken as it is: the
   legend is see-through (36.3, Terry 2026-11-03: "only some very minor
   obscuring", ``_MINOR_COVER_CELLS``).
6. Failing that, room is made (36.3), as a last resort: if every upper limit
   on the chart is automatic, all the axes are raised by the same share of
   their height, just enough for the shape that needs the least; if not, and
   every lower limit is, they are lowered (``_side_to_move``). The labels are
   placed again and steps 3 to 5 run again. The --reg pieces were fitted
   before this, by the limits as they were, so making room changes none.
7. If no room can be made, or it was not enough, the legend goes where it
   covers the least of the lines' busy stretches (batch 24.1, decision 55):
   of every shape and position, those covering the fewest cells of the -l and
   --reg labels, then the fewest reversals of direction, then the fewest
   visible value changes, then the fewest occupied cells (``_busy_tiers``);
   the first such shape in preference order wins.
8. It is drawn exactly where it was placed (``borderaxespad=0``).

Font sizes and the pixel distances tied to them (clearance target, frame
padding, title spacing) are multiplied by ``PlotConfig.font_scale``, so a small
canvas is laid out as a scaled-down copy of the default one. The occupancy
grid itself (cell size, sampling density) is not scaled: it measures lines,
whose widths are fixed.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Callable, NamedTuple, Sequence

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.artist import Artist
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.legend import Legend
from matplotlib.lines import Line2D
from matplotlib.text import Text
from matplotlib.transforms import Bbox

from .axes import apply_date_xlim, in_italics, move_limits
from .config import AXIS_TITLE_TERMS, CANVAS_DPI, LEGEND_FS, TITLE_FS, PlotConfig
from .endlabels import ValueFormatter, add_end_labels
from .export import mark_subtitle
from .http import stop_if_left_behind
from .occupancy import CELL_PX, OccupancyGrid, Raster, collect_busy_points, collect_display_samples
from .regression import RateLabel, add_rate_labels

# Least gap between the legend and the axes frame (at font scale 1), used
# only where a wider one would cover data.
_EDGE_PADDING_PX = 8.0
# The gap between the legend and the axes frame wherever it covers no data
# (at font scale 1). Terry, 2026-09-29: a legend "snuggled right into one of
# the corners ... with no margin gap, when there is plenty of blank space"
# should be offset "to leave a margin"; "8 px and 11 px isn't enough margin
# for a pleasing look, unless more would obscure data, then it is ok". So it
# comes first: of the positions that cover nothing, only those this far from
# the frame (or as far as any gets) are considered, and the rules below
# choose among them.
_FRAME_MARGIN_PX = 40.0
# Clearance from lines the search aims for. Once a shape can be placed this
# far from every line, corner proximity decides between positions; a smaller
# clearance is accepted only when no position reaches the target, in which
# case the largest achievable clearance wins wherever it is on the chart.
# Given at font scale 1; a scaled-down legend needs proportionally less room.
_TARGET_MARGIN_PX = 200
# Shapes in preference order: column counts first, then reduced font sizes
# (points below LEGEND_FS, before scaling).
_COLUMN_PREFERENCE = (2, 3, 1)
_FONT_SIZE_REDUCTIONS_PT = (0, 2, 4)
# The legend's background (Terry, 2026-11-03: "it would be better if it were
# slightly more transparent"; shown a legend over a curve at 0.95, 0.85, 0.75
# and 0.65, "go with 0.7 ... Will adjust later if it turns out to be too
# transparent"). A line under it shows through, which is why a little of one
# may be covered (_MINOR_COVER_CELLS). It was 0.95.
_LEGEND_FRAME_ALPHA = 0.7

# Where no shape fits free: covering this many occupied cells of the grid
# (CELL_PX square, a line crossing a cell in about 4 px), and no label, is the
# "very minor obscuring" Terry accepts under a see-through legend (2026-11-03),
# and no room is made. Claude's call, by the picture: on 37 charts of every term
# and rate at four sizes (2026-11-04), three could cover so little, 6, 10 and 12
# cells, a spike's tip under the legend's edge, and the next covered 13, 23 and
# 27; the two crowded charts of the regression set needed 179 at least.
_MINOR_COVER_CELLS = 12
# Making room. The limits move a percent of the axes' height at a time, the
# curves keeping at least this share of it, so that a legend too tall for that
# goes over the curves rather than squeezing them flat (Claude's call, 2026-11-04;
# the alternative, no limit). The legend is then this far from the lines (at
# font scale 1), and _FRAME_MARGIN_PX from the frame where it fits. The labels
# placed again can take room the first look gave the legend, so it is looked
# for at most this many times.
_ROOM_STEP = 0.01
_ROOM_CURVES_KEEP = 0.5
_ROOM_CLEARANCE_PX = 24.0
_ROOM_ROUNDS = 3
_TOP = "top"
_BOTTOM = "bottom"

# Title block, at font scale 1. The subtitle's top sits this many title font
# sizes below the title's top (the spacing tuned on the default canvas: 0.027
# of its 15.36 in height), and the axes start a fixed gap below the subtitle.
_TITLE_TOP_Y = 0.995
_SUBTITLE_DROP_TITLE_SIZES = 0.027 * 15.36 * 72.0 / TITLE_FS
_SUBTITLE_FS_REDUCTION_PT = 6
_AXES_GAP_BELOW_SUBTITLE_PX = 10.0
# The room left at the figure's edge when a y axis ended past it
# (``_keep_axes_inside``): tight_layout's own pad (0.4 of a 10 pt font).
_AXIS_MARGIN_PT = 4.0
# A y axis's title with its terms in full may be this share of the axis's height, else they are short (``_spell_out_axis_titles``):
# Terry's "ample room" (54.45), a little space left at each end.
_AXIS_TITLE_MAX_SHARE = 0.95
# The title may use at most this fraction of the figure width before it is
# shrunk further than font_scale alone would make it.
_TITLE_MAX_WIDTH_FRACTION = 0.98
# Each shrink of a title still too wide takes at least this much off its
# size, so the fitting loop always reaches the next smaller pixel size.
_TITLE_MIN_SHRINK = 0.99
# A title naming its nation by its adjective ("Canadian") is drawn with the
# short form ("CDN") instead only where the adjective would take it below
# this fraction of the size font_scale gives it, and the short form is
# drawn larger (_place_title). Terry, 2026-10-22 (decision 50): the
# abbreviation only "when useful to keep the title font size from having to
# shrink by a lot". The 90 % is Claude's call (the alternatives: 95 %,
# abbreviating sooner, or 80 %, later).
_TITLE_ABBREVIATE_BELOW = 0.90


# ---------------------------------------------------------------------------
# Legend shapes
# ---------------------------------------------------------------------------


# What a legend entry says after its name, where its chart's axes need telling apart (54.41).
_NOTE_ATTR = "_ratesplot_legend_note"


def note_entry(handle: Artist, words: str) -> None:
    """Have the legend write ``words`` in brackets after ``handle``'s name: "Aggregate Public Debt (right axis)". Its label stays as it is, for what reads the curves by theirs."""
    setattr(handle, _NOTE_ATTR, f" ({words})")


def entry_text(handle: Artist) -> str:
    """``handle``'s legend entry as written: its label, and its note where it has one (``note_entry``)."""
    return in_italics(handle.get_label() + getattr(handle, _NOTE_ATTR, ""))


def _blank_handle() -> Artist:
    return plt.Line2D([], [], color="none", label="")


def arrange_legend_groups(groups: Sequence[Sequence[Artist]], ncols: int) -> tuple[list[Artist], int]:
    """Pad ``groups`` with blank entries so each group starts at the top of a column.

    Matplotlib fills legend columns top to bottom, so with the yield curves
    and the macro curves as two groups the result is e.g. yields in the left
    column and macro curves in the right one, rather than the macro entries
    continuing wherever the yields happen to end.

    Every group (including the last) is padded to a whole number of columns
    so the entry count is exactly ``rows × columns``; matplotlib then gives
    every column the same height, and trailing blanks cost no extra space.
    Returns the padded handle list and the number of columns actually used,
    which can be fewer than ``ncols`` for small legends.
    """
    groups = [list(group) for group in groups if group]
    total = sum(len(group) for group in groups)
    if total == 0:
        return [], 1
    ncols = max(1, min(ncols, total))
    if len(groups) == 1 or ncols == 1:
        return [handle for group in groups for handle in group], ncols

    # Fewest rows such that each group fits in whole columns within ncols.
    rows = math.ceil(total / ncols)
    while sum(math.ceil(len(group) / rows) for group in groups) > ncols:
        rows += 1

    handles: list[Artist] = []
    for group in groups:
        handles.extend(group)
        handles.extend(_blank_handle() for _ in range(-len(group) % rows))
    return handles, len(handles) // rows


class LegendLook(NamedTuple):
    """The legend's type, in points before the font scale, and how strongly its ground covers what is under it: settings (batch 55)."""

    size: float = LEGEND_FS
    ground: float = _LEGEND_FRAME_ALPHA

    @classmethod
    def of(cls, config: PlotConfig) -> LegendLook:
        """As ``config`` has them."""
        return cls(config.setting("legend-size"), config.setting("legend-strength"))


def _draw_legend(
    ax: Axes, handles: Sequence[Artist], *, ncols: int, fontsize: float, anchor: tuple[float, float], ground: float = _LEGEND_FRAME_ALPHA
) -> Legend:
    """Draw the legend with its upper-left corner at ``anchor`` (``ax``'s axes fraction).

    ``borderaxespad=0``: matplotlib otherwise sets the legend half a font size
    (11 px at 16 pt) right of and below the anchor, off the position the
    occupancy grid chose. Placed in a lower-right corner it then ran 3 px
    over the frame (found 2026-09-29).

    It is drawn on the axes drawn last, the right axis's twin, so that no
    curve is drawn over it: on ``ax`` the right-axis curves, drawn after the
    whole of ``ax``, crossed a legend placed over them (batch 24.1, where
    nothing fits). Where it covers nothing it is the same picture.
    """
    top = sorted(ax.figure.axes, key=lambda axes: axes.get_zorder())[-1]  # as the figure orders its drawing
    return top.legend(
        handles,
        [entry_text(handle) for handle in handles],
        loc="upper left",
        bbox_to_anchor=anchor,
        bbox_transform=ax.transAxes,
        borderaxespad=0.0,
        ncols=ncols,
        fontsize=fontsize,
        framealpha=ground,
    )


@dataclass(frozen=True)
class _Placement:
    """One candidate shape at its best position."""

    handles: list[Artist]
    ncols: int
    fontsize: float
    clearance: int  # distance to the nearest line, in cells (0 where it covers one)
    row: int  # bottom-left cell of the legend
    col: int
    height: int  # legend size in cells
    width: int


@dataclass(frozen=True)
class _Shape:
    """A shape of the legend measured, which fits inside the axes but only over a line."""

    handles: list[Artist]
    ncols: int
    fontsize: float
    height: int  # in cells
    width: int


@dataclass(frozen=True)
class _Search:
    """What trying every shape found: the first that fits free, or those that fit only over a line, and the grid."""

    best: _Placement | None
    crowded: list[_Shape]
    grid: OccupancyGrid


@dataclass(frozen=True)
class _Room:
    """How room can be made for the legend: which limit moves, and what moves it and returns the labels' new extents."""

    side: str  # _TOP or _BOTTOM
    make: Callable[[float], list[Bbox]]  # given the share of the axes' height


def _fits(grid: OccupancyGrid, height: int, width: int, edge_cells: int) -> bool:
    """Whether a ``height × width`` box fits inside the axes at least ``edge_cells`` from the frame."""
    return height + 2 * edge_cells <= grid.rows and width + 2 * edge_cells <= grid.cols


def _interior(sums: np.ndarray, edge_cells: int) -> np.ndarray:
    """The window sums of the positions at least ``edge_cells`` from the axes frame."""
    return sums[edge_cells : sums.shape[0] - edge_cells, edge_cells : sums.shape[1] - edge_cells]


def _best_position(
    grid: OccupancyGrid, height: int, width: int, edge_cells: int, margin_cells: int, target: int
) -> tuple[int, int, int] | None:
    """Return ``(clearance, row, col)`` for the best position of a box that fits, or None if every position covers a line.

    ``clearance`` is the box's distance from the nearest line, in cells,
    capped at the grid padding. ``edge_cells`` is the least gap to the axes
    frame, ``margin_cells`` the gap kept wherever it covers no data
    (``_FRAME_MARGIN_PX``), and ``target`` the clearance goal from lines
    (``_TARGET_MARGIN_PX``), all scaled and converted to cells.
    """
    covered = _interior(grid.window_sums(height, width, margin=0), edge_cells)
    if covered.min() > 0:
        return None

    # Clearance map: a position is at least m cells clear when the box grown
    # by m on every side still covers nothing. Growing is monotone, so the
    # number of margins that stay free is the clearance itself.
    clearance = np.zeros(covered.shape, dtype=np.int64)
    for margin in range(1, grid.pad + 1):
        free = _interior(grid.window_sums(height, width, margin=margin), edge_cells) == 0
        if not free.any():
            break
        clearance += free
    clearance[covered > 0] = -1

    rows, cols = np.indices(covered.shape)
    frame_distance = np.minimum(
        np.minimum(rows, covered.shape[0] - 1 - rows),
        np.minimum(cols, covered.shape[1] - 1 - cols),
    ) + edge_cells
    # The frame margin comes first: of the positions that cover nothing, those
    # at least margin_cells from the frame, or if there are none, those as far
    # from it as any is.
    margin_kept = np.minimum(frame_distance, margin_cells)
    margin_kept[covered > 0] = -1
    allowed = margin_kept == margin_kept.max()

    meets_target = (clearance >= target) & allowed
    if meets_target.any():
        # Plenty of room: among positions with the target clearance take the
        # one nearest an axes corner, where a legend conventionally sits (the
        # margin from its two sides).
        corner_distance = (
            np.minimum(rows, covered.shape[0] - 1 - rows) ** 2
            + np.minimum(cols, covered.shape[1] - 1 - cols) ** 2
        ).astype(float)
        corner_distance[~meets_target] = np.inf
        r, c = np.unravel_index(corner_distance.argmin(), covered.shape)
    else:
        # Cramped: the target is aspirational. Treat the axes frame as a soft
        # obstacle too, so the legend centres itself in whatever pocket exists
        # instead of hugging the frame at one end of it.
        score = np.minimum(clearance, frame_distance).astype(float)
        score[~allowed] = -np.inf
        # Tie-break on line clearance so, within a pocket, the legend still
        # sits as far from the data as the frame allows.
        score += clearance / (10.0 * grid.pad)
        r, c = np.unravel_index(score.argmax(), covered.shape)

    return int(clearance[r, c]), int(r) + edge_cells, int(c) + edge_cells


def _busy_tiers(ax: Axes, grid: OccupancyGrid, obstacles: Sequence[Bbox]) -> list[OccupancyGrid]:
    """What a legend that must cover a line is measured by, most important first (batch 24.1).

    Terry, 2026-10-24 (decision 55): where nothing fits, the legend covers
    the least of the lines' busy stretches, "first the fewest reversals of
    direction under it, and where that doesn't decide the issue, the fewest
    visible value changes" (``occupancy.collect_busy_points``). Before them,
    the cells of ``obstacles``, the -l and --reg labels, which a line's
    counts never see: a legend over a label hides its value outright. After
    them, the occupied cells (``grid``), the rule before 24.1, so that among
    equally busy places the legend covers the least ink. Each is a
    summed-area table, compared in turn (``_least_busy_position``).
    """
    no_points = np.empty((0, 2))

    def counted(points: np.ndarray) -> OccupancyGrid:
        raster = Raster.from_axes(ax, no_points)
        raster.count_points(points)
        return OccupancyGrid.from_raster(raster)

    changes, reversals = collect_busy_points(ax)
    labels = OccupancyGrid.from_raster(Raster.from_axes(ax, no_points, boxes=obstacles))
    return [labels, counted(reversals), counted(changes), grid]


def _least_busy_position(
    tiers: Sequence[OccupancyGrid], height: int, width: int, edge_cells: int, *, most_cells: int | None = None
) -> tuple[tuple[int, ...], int, int] | None:
    """Return ``(counts, row, col)`` for the position of a box covering the least of ``tiers``, compared in turn.

    ``counts`` is what the box covers of each tier there; of positions alike
    in all, the first (lowest, then leftmost) is taken. With ``most_cells``,
    only positions covering none of the first tier and at most that many of
    the last are considered, and None if there is none.
    """
    sums = [_interior(tier.window_sums(height, width, margin=0), edge_cells) for tier in tiers]
    least = np.ones(sums[0].shape, dtype=bool)
    if most_cells is not None:
        least = (sums[0] == 0) & (sums[-1] <= most_cells)
        if not least.any():
            return None
    for tier_sums in sums:
        least &= tier_sums == tier_sums[least].min()
    r, c = np.unravel_index(least.argmax(), least.shape)
    return tuple(int(tier_sums[r, c]) for tier_sums in sums), int(r) + edge_cells, int(c) + edge_cells


def _minor_cover(tiers: Sequence[OccupancyGrid], crowded: Sequence[_Shape], edge_cells: int) -> _Placement | None:
    """The first shape, in preference order, with a place covering no label and only ``_MINOR_COVER_CELLS`` of the lines; the least busy such place."""
    for shape in crowded:
        found = _least_busy_position(tiers, shape.height, shape.width, edge_cells, most_cells=_MINOR_COVER_CELLS)
        if found is not None:
            _counts, row, col = found
            return _Placement(shape.handles, shape.ncols, shape.fontsize, 0, row, col, shape.height, shape.width)
    return None


def _squeezed(y: np.ndarray | float, box: Bbox, share: float, side: str) -> np.ndarray | float:
    """Where a display height ``y`` in the axes ``box`` moves to when the limit on ``side`` moves out by ``share`` of the height.

    Every axis moves by the same share of its height, on its own scale, so on
    the canvas every curve is squeezed alike, towards the frame on the far side.
    """
    if side == _TOP:
        return box.y0 + (y - box.y0) / (1.0 + share)
    return box.y1 - (box.y1 - y) / (1.0 + share)


def _room_share(
    ax: Axes, crowded: Sequence[_Shape], obstacles: Sequence[Bbox], side: str, font_scale: float, most_freed: float
) -> float | None:
    """The least share of the axes' height the limit on ``side`` must move for some shape to fit free; None if none does.

    Measured by squeezing what is drawn, in display coordinates, rather than
    by drawing it again: the lines and the labels (each label's middle
    squeezed, its size kept). The shape that needs the least wins, with
    ``_ROOM_CLEARANCE_PX`` from the lines, and ``_FRAME_MARGIN_PX`` from the
    frame where it fits that far in, else ``_EDGE_PADDING_PX``. The chart drawn
    again may differ a little (ticks wider, labels placed anew). Moving by a
    share frees ``share / (1 + share)`` of the height, at most ``most_freed``.
    """
    box = ax.get_window_extent(ax.figure.canvas.get_renderer())
    samples = collect_display_samples(ax)
    clearance = math.ceil(_ROOM_CLEARANCE_PX * font_scale / CELL_PX)
    edge_cells = math.ceil(_EDGE_PADDING_PX * font_scale / CELL_PX)
    margin_cells = math.ceil(_FRAME_MARGIN_PX * font_scale / CELL_PX)
    for step in range(1, math.floor(most_freed / _ROOM_STEP + 1e-9) + 1):
        freed = step * _ROOM_STEP
        share = freed / (1.0 - freed)
        points = samples.copy()
        points[:, 1] = _squeezed(points[:, 1], box, share, side)
        boxes = []
        for obstacle in obstacles:
            shift = float(_squeezed((obstacle.y0 + obstacle.y1) / 2, box, share, side)) - (obstacle.y0 + obstacle.y1) / 2
            boxes.append(obstacle.translated(0.0, shift))
        grid = OccupancyGrid.from_axes(ax, points, pad=clearance, boxes=boxes)
        for shape in crowded:
            from_frame = margin_cells if _fits(grid, shape.height, shape.width, margin_cells) else edge_cells
            if _interior(grid.window_sums(shape.height, shape.width, margin=clearance), from_frame).min() == 0:
                return share
    return None


def _move_limits(figure: Figure, share: float, side: str) -> None:
    """Move the limit on ``side`` of every axis of ``figure`` out by ``share`` of its height, on its own scale."""
    for axis in figure.axes:
        move_limits(axis, share, top=side == _TOP)


def _side_to_move(config: PlotConfig) -> str | None:
    """Which limits may move to make room: the upper if all are automatic, else the lower if all are, else None (36.3).

    Terry, 2026-11-03: "if the upper-limits of all the axes on this page are
    automatic anyway, adjust the upper limit as required ... Do the same on
    the lower limits, but only if they are all on auto when not all of the
    upper ones are on auto." A limit counts only on an axis that takes it:
    the yield axis's Max and Min where it has its own curves, the right
    axis's Top and Bottom where it has its own. An axis outside them (the
    price index's, the population's) has no limits to set.
    """
    yields, amounts = config.has_left_axis_series, config.has_macro_series
    if not (yields and config.yield_ymax is not None) and not (amounts and config.macro_top is not None):
        return _TOP
    if not (yields and config.yield_ymin is not None) and not (amounts and config.macro_bottom is not None):
        return _BOTTOM
    return None


def _search_shapes(
    ax: Axes, groups: Sequence[Sequence[Artist]], font_scale: float, obstacles: Sequence[Bbox], look: LegendLook = LegendLook()
) -> _Search:
    """Try each shape of the legend in preference order: the first that fits free, and those that fit only over a line."""
    renderer = ax.figure.canvas.get_renderer()
    target = round(_TARGET_MARGIN_PX * font_scale / CELL_PX)
    grid = OccupancyGrid.from_axes(ax, collect_display_samples(ax), pad=target, boxes=obstacles)
    edge_cells = math.ceil(_EDGE_PADDING_PX * font_scale / CELL_PX)
    margin_cells = math.ceil(_FRAME_MARGIN_PX * font_scale / CELL_PX)

    measured: set[tuple[int, float]] = set()
    crowded: list[_Shape] = []
    for reduction in _FONT_SIZE_REDUCTIONS_PT:
        fontsize = (look.size - reduction) * font_scale
        for requested_cols in _COLUMN_PREFERENCE:
            handles, ncols = arrange_legend_groups(groups, requested_cols)
            if (ncols, fontsize) in measured:
                continue  # small legends collapse several requests to the same shape
            measured.add((ncols, fontsize))

            # Measure this shape by drawing it provisionally.
            probe = _draw_legend(ax, handles, ncols=ncols, fontsize=fontsize, anchor=(0.0, 1.0))
            extent = probe.get_window_extent(renderer)
            probe.remove()
            height = math.ceil(extent.height / CELL_PX)
            width = math.ceil(extent.width / CELL_PX)
            if not _fits(grid, height, width, edge_cells):
                continue

            result = _best_position(grid, height, width, edge_cells, margin_cells, target)
            if result is None:
                crowded.append(_Shape(handles, ncols, fontsize, height, width))
                continue
            clearance, row, col = result
            return _Search(_Placement(handles, ncols, fontsize, clearance, row, col, height, width), crowded, grid)
    return _Search(None, crowded, grid)


def auto_place_legend(
    ax: Axes, groups: Sequence[Sequence[Artist]], font_scale: float, obstacles: Sequence[Bbox] = (), room: _Room | None = None,
    look: LegendLook = LegendLook(),
) -> Legend | None:
    """Place the legend where it obscures the plotted lines (and ``obstacles``, display boxes) least. See module docstring.

    ``room``: how to make room for it, where the limits may move (step 6).
    ``look``: its type and its ground.
    """
    if not arrange_legend_groups(groups, _COLUMN_PREFERENCE[0])[0]:
        return None
    figure = ax.figure
    stop_if_left_behind()  # a slow step: a chart left behind ends here (54.39)
    figure.canvas.draw()  # data→display transforms must be final before sampling
    edge_cells = math.ceil(_EDGE_PADDING_PX * font_scale / CELL_PX)
    search = _search_shapes(ax, groups, font_scale, obstacles, look)
    best, grid = search.best, search.grid

    if best is None and search.crowded:
        # No shape fits free: a little of a line under a see-through legend
        # (step 5); failing that, room, as many times as it takes (step 6).
        tiers = _busy_tiers(ax, grid, obstacles)
        best = _minor_cover(tiers, search.crowded, edge_cells)
        curves_have = 1.0  # the share of the height left to the curves so far
        for _round in range(_ROOM_ROUNDS if room is not None else 0):
            if best is not None or not search.crowded:
                break
            share = _room_share(ax, search.crowded, obstacles, room.side, font_scale, 1.0 - _ROOM_CURVES_KEEP / curves_have)
            if share is None:
                break
            obstacles = room.make(share)
            curves_have /= 1.0 + share
            figure.canvas.draw()
            search = _search_shapes(ax, groups, font_scale, obstacles, look)
            best, grid = search.best, search.grid
            if best is None and search.crowded:
                tiers = _busy_tiers(ax, grid, obstacles)
                best = _minor_cover(tiers, search.crowded, edge_cells)

        # Nothing else served: the least busy place any shape can take
        # (decision 55), the earlier shape where two are alike.
        if best is None and search.crowded:
            least: tuple[int, ...] | None = None
            for shape in search.crowded:
                counts, row, col = _least_busy_position(tiers, shape.height, shape.width, edge_cells)
                if least is None or counts < least:
                    least = counts
                    best = _Placement(shape.handles, shape.ncols, shape.fontsize, 0, row, col, shape.height, shape.width)

    if best is None:
        # Nothing fits inside the axes at all; fall back to matplotlib's default corner.
        handles, ncols = arrange_legend_groups(groups, _COLUMN_PREFERENCE[0])
        return _draw_legend(ax, handles, ncols=ncols, fontsize=look.size * font_scale, anchor=(0.02, 0.98), ground=look.ground)

    # Convert the chosen cell to the legend's upper-left corner in axes fraction.
    upper_left_display = (
        grid.x0 + best.col * CELL_PX,
        grid.y0 + (best.row + best.height) * CELL_PX,
    )
    x_axes, y_axes = ax.transAxes.inverted().transform(upper_left_display)
    return _draw_legend(ax, best.handles, ncols=best.ncols, fontsize=best.fontsize, anchor=(float(x_axes), float(y_axes)), ground=look.ground)


# ---------------------------------------------------------------------------
# Title, subtitle, layout
# ---------------------------------------------------------------------------


def quote_time_text(quote_time: pd.Timestamp, last: pd.Timestamp, zone: str | None) -> str:
    """Return the subtitle's words for the quotes' time: " 11:42 BST (intraday, provisional)"; the hover read-out's too.

    The time is given in ``zone``, the chart's market (batch 10.3, Terry
    2026-10-08: London time on the UK's chart, Frankfurt time on Germany's;
    None: as ``quote_time`` is, Toronto's). The quotes are dated by Toronto's
    day, the chart's ``last``. Where it is already the next day in the
    market (between midnight there and midnight in Toronto) the date is
    written too: " (quoted 2026-10-21 01:00 JST; intraday, provisional)".
    Quotes from 17:00 in Toronto are not used (``latest._NEXT_SESSION_HOUR``),
    so for London and Frankfurt, at most six hours ahead, that cannot happen
    today; a nation further east (Tokyo, 13 hours) would meet it.
    """
    local = quote_time.tz_convert(zone) if zone is not None else quote_time
    if local.tz_localize(None).normalize() == last:
        return f" {local:%H:%M %Z} (intraday, provisional)"
    return f" (quoted {local:%Y-%m-%d %H:%M %Z}; intraday, provisional)"


def _shrink_title_to_fit(title_artist: Text) -> None:
    """Shrink the figure title ``title_artist`` until it is at most ``_TITLE_MAX_WIDTH_FRACTION`` of the figure's width.

    Scaling keeps the title's share of the width, but at MIN_FONT_SCALE (or
    with a long composed title on a narrow canvas) it can still overflow;
    shrink it to fit rather than let both ends fall off the figure. Agg
    draws text at whole-pixel font sizes, so the width moves in steps of
    about 5 %, not in proportion to the size: one proportional shrink can
    land on a step that is still too wide (Terry's German title of
    2026-10-12: 13.38 pt measured as wide as 14 pt, 1848 px on an 1830 px
    canvas). So measure again after each shrink, and shrink at least 1 %
    a time, until it fits.
    """
    figure = title_artist.get_figure()
    max_width = _TITLE_MAX_WIDTH_FRACTION * figure.bbox.width
    title_width = title_artist.get_window_extent(figure.canvas.get_renderer()).width
    while title_width > max_width:
        title_artist.set_fontsize(title_artist.get_fontsize() * min(max_width / title_width, _TITLE_MIN_SHRINK))
        title_width = title_artist.get_window_extent(figure.canvas.get_renderer()).width


def _place_title(figure: Figure, title: str, short_title: str | None, full_size: float) -> Text:
    """Put ``title`` at the top of ``figure`` at ``full_size`` points, shrunk to fit; return the title.

    ``short_title`` (the nation by its short form) takes its place only where
    ``title`` would have to shrink below ``_TITLE_ABBREVIATE_BELOW`` of that
    size and the short form is drawn larger: laid out again from the full
    size, then shrunk as far as it still must (batch 22, decision 50).

    "Larger" is by whole pixels. Agg draws text at whole-pixel sizes: a
    title's measured width steps each time its size crosses half a pixel
    (measured 2026-10-22), so a short form that fits at 19.60 pt where the
    adjective fits at 19.48 pt (27.22 and 27.06 px, both drawn at 27 px)
    would change the wording and spare nothing.
    """

    title, short_title = in_italics(title, bold=True), in_italics(short_title, bold=True) if short_title else short_title
    title_artist = figure.suptitle(title, fontsize=full_size, fontweight="bold", y=_TITLE_TOP_Y, va="top")
    _shrink_title_to_fit(title_artist)
    long_size = title_artist.get_fontsize()
    if short_title and short_title != title and long_size < _TITLE_ABBREVIATE_BELOW * full_size:
        title_artist.set_text(short_title)
        title_artist.set_fontsize(full_size)
        _shrink_title_to_fit(title_artist)
        if _whole_pixels(title_artist.get_fontsize(), figure.dpi) <= _whole_pixels(long_size, figure.dpi):
            title_artist.set_text(title)
            title_artist.set_fontsize(long_size)
    return title_artist


def _whole_pixels(size_pt: float, dpi: float) -> int:
    """Return the whole-pixel size Agg draws text of ``size_pt`` points at, on a canvas of ``dpi``.

    Half a pixel goes up (measured: 9 pt at 100 dpi, 12.5 px, is as wide as
    13 px), where Python's round would take 12.5 to 12.
    """
    return int(size_pt * dpi / 72.0 + 0.5)


def _keep_axes_inside(figure: Figure, scale: float) -> None:
    """Narrow the axes when any y axis's title or tick labels end past the figure's edge, on either side.

    ``tight_layout`` fits the axes to the tick labels of the height they had;
    pushing their top down below the subtitle changes the height, and the log
    locator, counting label heights, may then choose a wider label (measured
    2026-11-03: "92.5M" over the population's 90M, the outer axis's label cut
    off; 2026-11-05: "$13.2T" on a left axis mirroring the right, its title 18
    px past the left edge). Only an axis past an edge moves anything, so a chart
    that fits is as it was.
    """
    renderer = figure.canvas.get_renderer()
    boxes = [box for box in (axis.yaxis.get_tightbbox(renderer) for axis in figure.axes) if box is not None]
    if not boxes:
        return
    margin = _AXIS_MARGIN_PT * scale * figure.dpi / 72.0
    width = figure.bbox.width
    pars = figure.subplotpars
    past_left, past_right = figure.bbox.x0 - min(box.x0 for box in boxes), max(box.x1 for box in boxes) - figure.bbox.x1
    if past_left > 0:
        figure.subplots_adjust(left=pars.left + (past_left + margin) / width)
    if past_right > 0:
        figure.subplots_adjust(right=pars.right - (past_right + margin) / width)


def _spell_out_axis_titles(figure: Figure) -> None:
    """Write each y axis's title with its terms in full (``AXIS_TITLE_TERMS``) where it is then no longer than ``_AXIS_TITLE_MAX_SHARE`` of its axis, else short (54.45).

    Measured on the axes as laid out, since only then is their height known. The
    title is centred on its axis and drawn along it, so one that fits moves nothing.
    """
    renderer = figure.canvas.get_renderer()
    for axis in figure.axes:
        label = axis.yaxis.label
        short = full = label.get_text()
        for term, spelled_out in AXIS_TITLE_TERMS.items():
            short, full = short.replace(spelled_out, term), full.replace(term, spelled_out)
        if short == full:
            continue
        label.set_text(full)
        if label.get_window_extent(renderer).height > _AXIS_TITLE_MAX_SHARE * axis.get_window_extent(renderer).height:
            label.set_text(short)


def finish_legend_and_title(
    ax: Axes,
    legend_groups: Sequence[Sequence[Artist]],
    title: str,
    config: PlotConfig,
    data_span: tuple[pd.Timestamp, pd.Timestamp] | None,
    end_labels: Sequence[tuple[Line2D, ValueFormatter]] = (),
    quote_time: pd.Timestamp | None = None,
    rate_labels: Sequence[RateLabel] = (),
    quote_zone: str | None = None,
    short_title: str | None = None,
    place_outer_axis: Callable[[], None] | None = None,
) -> None:
    """Add title and date-range subtitle, fix the layout and x-limits, label line ends, then place the legend.

    ``short_title`` is the title naming the nation by its short form ("CDN
    Benchmark Yields …", ``CountryMetadata.title_for``'s ``short``), drawn
    in place of ``title`` only where ``title`` would shrink below
    ``_TITLE_ABBREVIATE_BELOW`` of its size to fit and the short form is
    drawn larger (batch 22, decision 50; ``_place_title``).

    The subtitle names ``data_span``, the first and last dates of the data
    actually drawn, which may be narrower than the axis (``config.start`` to
    ``config.end``). With nothing drawn it falls back to the axis range.
    When the drawing ends with intraday quotes (--cur), ``quote_time`` is when
    they were taken, and the subtitle says so: "… – 2026-09-28 13:50 EDT
    (intraday, provisional)", the time in ``quote_zone``, the chart's
    market (``quote_time_text``).

    ``end_labels`` (-l) are the curves to label at their ends, each with the
    formatter for its value. The labels widen the date axis to the right, so
    they follow the requested limits; the legend then avoids them.

    ``rate_labels`` (--reg) are the regression pieces already drawn, whose
    rates are written along them once the date axis is final; they avoid
    the -l labels, and the legend avoids them too.

    The legend goes last: its position is chosen against the final axes
    geometry, so nothing may move after it is placed. Where it must make room
    for itself (36.3) the limits move first, then the layout is made again,
    since the tick labels may change, and the labels placed again;
    ``place_outer_axis`` sets an axis outside the right axis past its tick
    labels, again, before the layout.
    """
    first, last = data_span if data_span is not None else (config.start, config.end)
    figure = ax.figure
    scale = config.font_scale
    figure_height = figure.get_figheight()
    title_size = config.setting("title-size")
    title_artist = _place_title(figure, title, short_title, title_size * scale)

    # The subtitle follows the title's actual size, so a shrunken title does
    # not leave a gap above the date range.
    subtitle_fs = (title_size - _SUBTITLE_FS_REDUCTION_PT) * scale
    subtitle_y = _TITLE_TOP_Y - _SUBTITLE_DROP_TITLE_SIZES * title_artist.get_fontsize() / 72.0 / max(figure_height, 0.1)
    subtitle = f"{first:%Y-%m-%d} – {last:%Y-%m-%d}"
    # The quotes are dated by Toronto's day (latest.intraday_yields_after),
    # so they end the chart when that day is its last.
    if quote_time is not None and quote_time.tz_localize(None).normalize() == last:
        subtitle += quote_time_text(quote_time, last, quote_zone)
    subtitle_text = figure.text(
        0.5,
        subtitle_y,
        subtitle,
        ha="center",
        va="top",
        fontsize=subtitle_fs,
        style="italic",
    )
    mark_subtitle(figure, subtitle_text)  # the second row of Export chart's data (batch 11.1)

    def lay_out() -> None:
        stop_if_left_behind()  # as in ``auto_place_legend``
        figure.tight_layout(rect=[0, 0, 1, 0.99], pad=0.4)

        # tight_layout does not know about suptitle/text, so push the axes top down
        # to sit a fixed gap below the subtitle's baseline (points → inches → fraction).
        subtitle_bottom = subtitle_y - subtitle_fs / 72.0 / max(figure_height, 0.1)
        gap_fraction = _AXES_GAP_BELOW_SUBTITLE_PX * scale / (figure_height * CANVAS_DPI)
        figure.subplots_adjust(top=subtitle_bottom - gap_fraction)
        _keep_axes_inside(figure, scale)
        _spell_out_axis_titles(figure)
        apply_date_xlim(ax, config)

    def place_labels() -> list[Bbox]:
        obstacles = add_end_labels(ax, end_labels, config) if end_labels else []
        if rate_labels:
            obstacles += add_rate_labels(ax, rate_labels, config, obstacles)
        return obstacles

    lay_out()
    before_labels = {axis: {*axis.texts, *axis.lines} for axis in figure.axes}
    obstacles = place_labels()

    def make_room(share: float) -> list[Bbox]:
        """Move the limits by ``share``, lay the chart out again and place its labels again; return their extents."""
        for axis, kept in before_labels.items():
            for artist in [*axis.texts, *axis.lines]:
                if artist not in kept:
                    artist.remove()
        _move_limits(figure, share, side)
        if place_outer_axis is not None:
            place_outer_axis()
        lay_out()
        return place_labels()

    side = _side_to_move(config)
    auto_place_legend(ax, legend_groups, scale, obstacles, None if side is None else _Room(side, make_room), LegendLook.of(config))

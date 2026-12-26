"""Render hoop diagrams of sets as SVG documents."""

import colorsys
import dataclasses
import itertools
import logging
import math
import os
import pathlib
import re
import tempfile
import webbrowser
from collections.abc import Hashable, Mapping, Sequence
from collections.abc import Set as AbstractSet
from typing import Any
from xml.sax.saxutils import escape, quoteattr

logger = logging.getLogger(__name__)

COLOR_THEME = (
    "#D00000",
    "#E85D04",
    "#FFBA08",
    "#9FA167",
    "#3F88C5",
    "#215A84",
    "#032B43",
    "#0B4D53",
    "#136F63",
)

CENTER = 0.5
# Text geometry, relative to the font size.
LEGEND_ROW_HEIGHT = 1.5
LEGEND_SWATCH_LENGTH = 1.5
LEGEND_SWATCH_WIDTH = 0.3
LEGEND_GAP = 0.5
LEGEND_PADDING = 1.0
CHARACTER_WIDTH = 0.6
BASELINE_OFFSET = 0.35
LABEL_GAP = 0.6
# Up to this many sectors, the optimal sector order is found by exhaustive search.
EXACT_ORDER_LIMIT = 8
# Number of starting sectors tried by the heuristic for larger diagrams.
HEURISTIC_STARTS = 16
# Canvas size of the diagram shown by Jupyter.
NOTEBOOK_SIZE = (640, 480)
# Characters that are not allowed in XML documents, even when escaped.
INVALID_XML = re.compile(
    "[^\\x09\\x0A\\x0D\\x20-\\uD7FF\\uE000-\\uFFFD\\U00010000-\\U0010FFFF]"
)


@dataclasses.dataclass(frozen=True)
class Style:
    """Appearance of a hoop diagram.

    Lengths are fractions of the side of the square that the diagram is drawn in,
    with the centre of the hoops in its middle. Colors are CSS color strings.
    """

    palette: Sequence[str] = COLOR_THEME
    """Hoop colors. Evenly spaced hues are generated if there are more hoops."""
    inner_radius: float = 0.05
    outer_radius: float = 0.45
    frame_width: float = 0.001
    max_hoop_width: float = 0.02
    """Line width of the hoops, which is reduced if hoops would overlap."""
    highlight_width: float = 0.004
    highlight_dash: float = 0.01
    frame_color: str = "#000000"
    grid_color: str = "#808080"
    highlight_color: str = "#808080"
    highlight_opacity: float = 0.3
    background: str | None = "#FFFFFF"
    """Background color, or None for a transparent background."""
    text_color: str = "#000000"
    font_family: str = "sans-serif"
    font_scale: float = 0.04
    """Font size as a fraction of the shorter side of the canvas."""

    def __post_init__(self) -> None:
        if not 0 < self.inner_radius < self.outer_radius <= CENTER:
            raise ValueError(
                "radii must satisfy 0 < inner_radius < outer_radius <= 0.5"
            )
        if not self.palette:
            raise ValueError("palette must contain at least one color")


def _hoop_colors(n: int, palette: Sequence[str]) -> list[str]:
    """Return n colors: the palette if it is large enough, else evenly spaced hues."""
    if n <= len(palette):
        return list(palette[:n])
    return [
        "#{:02X}{:02X}{:02X}".format(
            *(round(255 * c) for c in colorsys.hls_to_rgb(i / n, 0.45, 0.75))
        )
        for i in range(n)
    ]


def _text(value: object) -> str:
    """Text content for an SVG element, with unrepresentable characters replaced."""
    return escape(INVALID_XML.sub("\ufffd", str(value)))


def _attribute(value: str) -> str:
    """Quoted value for an SVG attribute."""
    return quoteattr(INVALID_XML.sub("\ufffd", value))


def _fmt(value: float) -> str:
    return f"{value:.6g}"


def _circle(radius: float) -> str:
    return f'<circle cx="{CENTER}" cy="{CENTER}" r="{_fmt(radius)}"/>'


def _arc(radius: float, start: float, end: float) -> str:
    """Clockwise arc from angle start to angle end, measured from 12 o'clock."""
    if end - start >= 2 * math.pi - 1e-9:
        return _circle(radius)
    x0, y0 = _point(radius, start)
    x1, y1 = _point(radius, end)
    large = int(end - start > math.pi)
    r = _fmt(radius)
    return f'<path d="M{x0} {y0}A{r} {r} 0 {large} 1 {x1} {y1}"/>'


def _spoke(angle: float, inner: float, outer: float) -> str:
    x0, y0 = _point(inner, angle)
    x1, y1 = _point(outer, angle)
    return f'<path d="M{x0} {y0}L{x1} {y1}"/>'


def _point(radius: float, angle: float) -> tuple[str, str]:
    return (
        _fmt(CENTER + radius * math.sin(angle)),
        _fmt(CENTER - radius * math.cos(angle)),
    )


def _runs(members: list[bool]) -> list[tuple[int, int]]:
    """Group consecutive True entries of a circular sequence into (start, length)."""
    n = len(members)
    if all(members):
        return [(0, n)]
    first_gap = members.index(False)
    runs = []
    length = 0
    for offset in range(1, n + 1):
        i = (first_gap + offset) % n
        if members[i]:
            length += 1
        elif length:
            runs.append(((i - length) % n, length))
            length = 0
    return runs


def _sorted_elements(elements: set[Any]) -> list[Any]:
    """Sort elements deterministically, even if they are not mutually comparable."""
    try:
        return sorted(elements)
    except TypeError:
        return sorted(elements, key=lambda e: (type(e).__name__, repr(e)))


def _distances(sets: Sequence[AbstractSet[Hashable]]) -> list[list[int]]:
    """Pairwise number of elements that are in exactly one of two sets.

    Placing two sectors next to each other breaks exactly that many hoops between
    them, so ordering sectors to minimise line breaks is a travelling salesman
    problem over these distances.
    """
    return [[len(a ^ b) for b in sets] for a in sets]


def _cycle_length(order: Sequence[int], dist: list[list[int]]) -> int:
    return sum(dist[order[i - 1]][order[i]] for i in range(len(order)))


def _nearest_neighbour(
    start: int, candidates: Sequence[int], dist: list[list[int]]
) -> list[int]:
    """Greedy path from start through all candidates, in their given order on ties."""
    path = [start]
    remaining = [c for c in candidates if c != start]
    while remaining:
        nearest = min(remaining, key=lambda c: dist[path[-1]][c])
        remaining.remove(nearest)
        path.append(nearest)
    return path


def _two_opt(order: list[int], dist: list[list[int]]) -> list[int]:
    """Improve a cyclic order by reversing sections until no reversal helps."""
    order = list(order)
    n = len(order)
    improved = n > 3
    while improved:
        improved = False
        for i in range(n - 1):
            for j in range(i + 2, n if i else n - 1):
                a, b = order[i], order[i + 1]
                c, d = order[j], order[(j + 1) % n]
                if dist[a][c] + dist[b][d] < dist[a][b] + dist[c][d]:
                    order[i + 1 : j + 1] = reversed(order[i + 1 : j + 1])
                    improved = True
    return order


def _shortest_cycle(order: list[int], dist: list[list[int]]) -> list[int]:
    """Return a cyclic order with few line breaks that starts with order[0].

    Exact for small diagrams, otherwise nearest neighbour tours refined by 2-opt.
    The given order is returned unchanged unless a strictly better one is found.
    """
    first, rest = order[0], order[1:]
    if len(order) <= EXACT_ORDER_LIMIT:
        candidates = ([first, *p] for p in itertools.permutations(rest))
    else:
        candidates = (
            _two_opt(_nearest_neighbour(start, order, dist), dist)
            for start in order[:HEURISTIC_STARTS]
        )
    best = min(
        itertools.chain([order], candidates), key=lambda c: _cycle_length(c, dist)
    )
    start = best.index(first)
    return best[start:] + best[:start]


class Hoop:
    """Hoop diagram of a list of sets.

    Every set is drawn as a sector, clockwise from 12 o'clock in the order given.
    Every element is drawn as a hoop, which is present in the sectors of the sets
    that contain the element. Hoops are sorted from the inside to the outside,
    unless an explicit order is given with elements.

    Sets can be named by passing a mapping of names to sets, or a list of names
    alongside a list of sets. Named sets are labelled around the diagram.
    """

    def __init__(
        self,
        sets: Mapping[str, AbstractSet[Hashable]] | Sequence[AbstractSet[Hashable]],
        elements: Sequence[Hashable] | None = None,
        names: Sequence[str] | None = None,
        style: Style | None = None,
    ) -> None:
        if isinstance(sets, Mapping):
            if names is not None:
                raise ValueError("names cannot be given together with a mapping")
            names = [str(name) for name in sets]
            sets = list(sets.values())
        self.sets = list(sets)
        self.names = None if names is None else list(names)
        if self.names is not None and (
            len(self.names) != len(self.sets) or len(set(self.names)) != len(self.names)
        ):
            raise ValueError("names must be unique and match the number of sets")
        self.style = Style() if style is None else style
        self.unique_elements: set[Hashable] = set().union(*self.sets)
        if not self.unique_elements:
            raise ValueError("sets must contain at least one non-empty set")
        if elements is None:
            self._initial_elements = _sorted_elements(self.unique_elements)
        else:
            self._initial_elements = list(elements)
            if (
                len(self._initial_elements) != len(self.unique_elements)
                or set(self._initial_elements) != self.unique_elements
            ):
                raise ValueError(
                    "elements must list every element of the sets exactly once"
                )
        self.n = len(self.unique_elements)
        logger.debug("%d unique elements found", self.n)

        # Hoops from the inside to the outside, and sectors clockwise from
        # 12 o'clock as indices into self.sets.
        self.ordered_elements = list(self._initial_elements)
        self.sector_order = list(range(len(self.sets)))

        self.highlighted_element: Hashable | None = None
        self.highlighted_set: AbstractSet[Hashable] | None = None
        self._highlighted_sector: int | None = None

    @property
    def ordered_sets(self) -> list[AbstractSet[Hashable]]:
        """The sets in the order their sectors are drawn, clockwise from 12 o'clock."""
        return [self.sets[i] for i in self.sector_order]

    @property
    def line_segments(self) -> int:
        """Number of separate arcs needed to draw all hoops in the current order."""
        ordered_sets = self.ordered_sets
        return sum(
            len(_runs([element in s for s in ordered_sets]))
            for element in self.ordered_elements
        )

    def _require_element(self, element: Hashable) -> None:
        if element not in self.unique_elements:
            raise ValueError(f"{element!r} is not an element of any set")

    def bring_to_outside(self, element: Hashable) -> None:
        """Move the hoop of element to the outside, shifting the others inwards."""
        self._require_element(element)
        self.ordered_elements.remove(element)
        self.ordered_elements.append(element)

    def make_continuous(self, element: Hashable) -> None:
        """Reorder the sectors so that the hoop of element is a single line.

        The sectors that contain element are brought together, starting from
        12 o'clock. Within that constraint, the sectors are ordered greedily to
        keep the number of line breaks of the other hoops low.
        """
        self._require_element(element)
        dist = _distances(self.sets)
        inside = [i for i in self.sector_order if element in self.sets[i]]
        outside = [i for i in self.sector_order if element not in self.sets[i]]
        order = _nearest_neighbour(inside[0], inside, dist)
        if outside:
            start = min(outside, key=lambda i: dist[order[-1]][i])
            order += _nearest_neighbour(start, outside, dist)
        self.sector_order = order

    def minimize_line_breaks(self) -> None:
        """Reorder the sectors to reduce the number of line segments.

        The sector at 12 o'clock stays in place. The result is optimal for up to
        EXACT_ORDER_LIMIT sectors and heuristic beyond that, since the problem is
        NP-hard. The order is never made worse.
        """
        self.sector_order = _shortest_cycle(self.sector_order, _distances(self.sets))

    def rotate(self, steps: int = 1) -> None:
        """Rotate the diagram clockwise by steps sectors, anticlockwise if negative."""
        steps %= len(self.sector_order)
        if steps:
            self.sector_order = self.sector_order[-steps:] + self.sector_order[:-steps]

    def reset(self) -> None:
        """Restore the original order of hoops and sectors. Highlights are kept."""
        self.ordered_elements = list(self._initial_elements)
        self.sector_order = list(range(len(self.sets)))

    def _render_legend(self, x: float, height: int, font_size: float) -> str:
        """Legend rows in canvas coordinates, in the original order of the elements."""
        colors = _hoop_colors(self.n, self.style.palette)
        row_height = LEGEND_ROW_HEIGHT * font_size
        top = (height - row_height * self.n) / 2
        text_x = x + (LEGEND_SWATCH_LENGTH + LEGEND_GAP) * font_size
        rows = []
        for i, element in enumerate(self._initial_elements):
            y = top + (i + 0.5) * row_height
            weight = (
                ' font-weight="bold"' if element == self.highlighted_element else ""
            )
            rows.append(
                f'<path d="M{_fmt(x)} {_fmt(y)}'
                f'h{_fmt(LEGEND_SWATCH_LENGTH * font_size)}" '
                f"stroke={_attribute(colors[i])}/>"
                f'<text x="{_fmt(text_x)}" '
                f'y="{_fmt(y + BASELINE_OFFSET * font_size)}"{weight}>'
                f"{_text(element)}</text>"
            )
        return (
            f'<g font-size="{_fmt(font_size)}" '
            f'stroke-width="{_fmt(LEGEND_SWATCH_WIDTH * font_size)}">'
            f"{''.join(rows)}</g>"
        )

    def _render_labels(
        self, x: float, y: float, radius: float, font_size: float
    ) -> str:
        """Names of the sets around the circle with the given centre and radius."""
        assert self.names is not None
        sector_step = 2 * math.pi / len(self.sets)
        labels = []
        for position, index in enumerate(self.sector_order):
            angle = (position + 0.5) * sector_step
            side = math.sin(angle)
            anchor = "start" if side > 0.2 else "end" if side < -0.2 else "middle"
            # Labels above the diagram sit on the circle, labels below hang from it.
            baseline = BASELINE_OFFSET * font_size * (1 - math.cos(angle))
            weight = ' font-weight="bold"' if index == self._highlighted_sector else ""
            labels.append(
                f'<text x="{_fmt(x + radius * side)}" '
                f'y="{_fmt(y - radius * math.cos(angle) + baseline)}" '
                f'text-anchor="{anchor}"{weight}>{_text(self.names[index])}</text>'
            )
        return f'<g font-size="{_fmt(font_size)}">{"".join(labels)}</g>'

    def to_svg(self, width: int = 1024, height: int = 1024, legend: bool = True) -> str:
        """Return the diagram as an SVG document."""
        style = self.style
        inner, outer = style.inner_radius, style.outer_radius
        sets = self.ordered_sets
        hoop_step = (outer - inner) / self.n
        sector_step = 2 * math.pi / len(sets)

        def hoop_radius(position: float) -> float:
            return inner + position * hoop_step

        frame = [_circle(inner), _circle(outer)]
        grid = [_circle(hoop_radius(i)) for i in range(1, self.n)]

        bands = []
        outline = []
        if self.highlighted_element is not None:
            hoop = self.ordered_elements.index(self.highlighted_element)
            bands.append(
                f'<g stroke-width="{_fmt(hoop_step)}">'
                f"{_circle(hoop_radius(hoop + 0.5))}</g>"
            )
            outline += [_circle(hoop_radius(hoop)), _circle(hoop_radius(hoop + 1))]
        if self._highlighted_sector is not None:
            start = self.sector_order.index(self._highlighted_sector) * sector_step
            end = start + sector_step
            bands.append(
                f'<g stroke-width="{_fmt(outer - inner)}">'
                f"{_arc((inner + outer) / 2, start, end)}</g>"
            )
            outline += [
                _arc(inner, start, end),
                _arc(outer, start, end),
                _spoke(start, inner, outer),
                _spoke(end, inner, outer),
            ]

        # Keep hoops thin enough that neighbouring hoops never overlap.
        hoop_width = min(style.max_hoop_width, 0.5 * hoop_step)
        hoops = []
        # Colors follow the elements, so they survive reordering of the hoops.
        colors = dict(
            zip(
                self._initial_elements,
                _hoop_colors(self.n, style.palette),
                strict=True,
            )
        )
        for i, element in enumerate(self.ordered_elements):
            arcs = "".join(
                _arc(
                    hoop_radius(i + 0.5),
                    start * sector_step,
                    (start + length) * sector_step,
                )
                for start, length in _runs([element in s for s in sets])
            )
            hoops.append(f"<g stroke={_attribute(colors[element])}>{arcs}</g>")

        spokes = [_spoke(i * sector_step, inner, outer) for i in range(len(sets))]

        font_size = style.font_scale * min(width, height)

        # The legend takes a column on the right that is as wide as its longest
        # label, shrinking the font if the rows would not fit the height.
        legend_svg = ""
        diagram_width: float = width
        if legend:
            legend_font_size = min(font_size, height / (LEGEND_ROW_HEIGHT * self.n + 1))
            longest = max(len(str(e)) for e in self._initial_elements)
            legend_width = legend_font_size * (
                LEGEND_SWATCH_LENGTH
                + LEGEND_GAP
                + CHARACTER_WIDTH * longest
                + LEGEND_PADDING
            )
            diagram_width = max(width - legend_width, 1)
            legend_svg = self._render_legend(diagram_width, height, legend_font_size)

        # Scale uniformly and centre, so the diagram stays circular on
        # non-square canvases. Names of the sets need a margin around the diagram.
        margin_x = margin_y = 0.0
        if self.names is not None:
            longest = max(len(name) for name in self.names)
            margin_x = font_size * (CHARACTER_WIDTH * longest + LABEL_GAP)
            margin_y = font_size * (1 + LABEL_GAP)
        side = max(
            min(
                diagram_width,
                height,
                (diagram_width - 2 * margin_x) / (2 * outer),
                (height - 2 * margin_y) / (2 * outer),
            ),
            1,
        )
        labels_svg = ""
        if self.names is not None:
            labels_svg = self._render_labels(
                diagram_width / 2,
                height / 2,
                side * outer + LABEL_GAP * font_size,
                font_size,
            )

        background = (
            f'<rect width="100%" height="100%" fill={_attribute(style.background)}/>'
            if style.background is not None
            else ""
        )
        frame_color = _attribute(style.frame_color)
        grid_color = _attribute(style.grid_color)
        return "\n".join(
            [
                '<?xml version="1.0" encoding="UTF-8"?>',
                f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" '
                f'height="{height}" viewBox="0 0 {width} {height}">',
                background,
                f'<g transform="translate({_fmt((diagram_width - side) / 2)} '
                f'{_fmt((height - side) / 2)}) scale({_fmt(side)})" fill="none">',
                f'<g stroke={frame_color} stroke-width="{style.frame_width}">'
                f"{''.join(frame)}</g>",
                f'<g stroke={grid_color} stroke-width="{style.frame_width}">'
                f"{''.join(grid)}</g>",
                f"<g stroke={_attribute(style.highlight_color)} "
                f'stroke-opacity="{style.highlight_opacity}">{"".join(bands)}</g>',
                f'<g stroke-width="{_fmt(hoop_width)}">{"".join(hoops)}</g>',
                f'<g stroke={frame_color} stroke-width="{style.frame_width}">'
                f"{''.join(spokes)}</g>",
                f'<g stroke={grid_color} stroke-width="{style.highlight_width}" '
                f'stroke-dasharray="{style.highlight_dash}">{"".join(outline)}</g>',
                "</g>",
                f"<g font-family={_attribute(style.font_family)} "
                f"fill={_attribute(style.text_color)}>{legend_svg}{labels_svg}</g>",
                "</svg>",
                "",
            ]
        )

    def _repr_svg_(self) -> str:
        """Show the diagram as the output of a Jupyter cell."""
        return self.to_svg(*NOTEBOOK_SIZE)

    def highlight_element(self, highlighted_element: Hashable) -> None:
        """Highlight the hoop of an element, replacing any other highlighted element.

        A highlighted set stays highlighted.
        """
        self._require_element(highlighted_element)
        self.highlighted_element = highlighted_element

    def highlight_set(
        self,
        highlighted_set: AbstractSet[Hashable] | str | None = None,
        *,
        index: int | None = None,
    ) -> None:
        """Highlight the sector of a set, replacing any other highlighted set.

        The set is given by its value, by its name, or by its position in the
        list of sets that the diagram was created with. Use the name or the
        position to tell equal sets apart, otherwise the first one is taken.
        A highlighted element stays highlighted.
        """
        if (highlighted_set is None) == (index is None):
            raise ValueError("give either a set, a name or an index")
        if index is not None:
            if not 0 <= index < len(self.sets):
                raise ValueError(f"there is no set with index {index}")
        elif isinstance(highlighted_set, str):
            if self.names is None or highlighted_set not in self.names:
                raise ValueError(f"there is no set named {highlighted_set!r}")
            index = self.names.index(highlighted_set)
        else:
            if highlighted_set not in self.sets:
                raise ValueError(f"{highlighted_set!r} is not one of the sets")
            index = self.sets.index(highlighted_set)
        self.highlighted_set = self.sets[index]
        self._highlighted_sector = index

    def clear_highlight(self) -> None:
        """Remove the highlight from the element and the set."""
        self.highlighted_element = None
        self.highlighted_set = None
        self._highlighted_sector = None

    def show(self, width: int = 1024, height: int = 1024, legend: bool = True) -> None:
        """Open a preview of the diagram in the default viewer for SVG files."""
        with tempfile.NamedTemporaryFile(
            "w", suffix=".svg", delete=False, encoding="utf-8"
        ) as file:
            file.write(self.to_svg(width=width, height=height, legend=legend))
        webbrowser.open(pathlib.Path(file.name).as_uri())

    def save(
        self,
        path: str | os.PathLike[str],
        width: int = 1024,
        height: int = 1024,
        legend: bool = True,
    ) -> None:
        """Write the diagram to path, as PNG if it ends in .png and as SVG otherwise.

        PNG export needs the optional dependency CairoSVG, which is installed
        with pip install "hoop-diagram[png]".
        """
        svg = self.to_svg(width=width, height=height, legend=legend)
        if pathlib.Path(path).suffix.lower() == ".png":
            try:
                import cairosvg
            except ImportError as error:
                raise ImportError(
                    "PNG export needs CairoSVG: pip install 'hoop-diagram[png]'"
                ) from error
            cairosvg.svg2png(bytestring=svg.encode("utf-8"), write_to=os.fspath(path))
        else:
            with open(path, "w", encoding="utf-8") as file:
                file.write(svg)

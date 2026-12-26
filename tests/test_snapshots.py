"""Compare rendered diagrams with reference diagrams in tests/snapshots.

After an intended change of the rendering, review the new diagrams and update
the references with pytest --update-snapshots.
"""

import math
import pathlib
import re
from collections.abc import Callable

import pytest

from hoop_diagram import Hoop, Style

SNAPSHOTS = pathlib.Path(__file__).parent / "snapshots"
NUMBER = re.compile(r"-?\d+(?:\.\d+)?(?:e-?\d+)?")
INTERESTS = {
    "Alice": {"cars", "dogs"},
    "Bob": {"hifi"},
    "Charlotte": {"cars", "esport", "hifi"},
    "Dan": {"dogs", "poker"},
    "Eve": {"cars", "food"},
    "Frank": {"dogs"},
    "Grace": {"food", "hifi", "poker"},
}


def plain() -> str:
    return Hoop([{1, 2}, {3, 4}, {1, 3, 5}, {1, 5}]).to_svg(300, 256)


def without_legend() -> str:
    return Hoop([{1, 2}, {3, 4}, {1, 3, 5}, {1, 5}]).to_svg(256, 256, legend=False)


def highlighted() -> str:
    diagram = Hoop([{1, 2}, {3, 4}, {1, 3, 5}, {1, 5}])
    diagram.highlight_element(5)
    diagram.highlight_set({1, 2})
    return diagram.to_svg(300, 256)


def named() -> str:
    return Hoop(INTERESTS).to_svg(440, 320)


def reordered() -> str:
    diagram = Hoop(INTERESTS)
    diagram.minimize_line_breaks()
    diagram.bring_to_outside("cars")
    diagram.rotate(2)
    diagram.highlight_set("Grace")
    return diagram.to_svg(440, 320)


def continuous() -> str:
    diagram = Hoop(INTERESTS)
    diagram.make_continuous("dogs")
    return diagram.to_svg(440, 320)


def styled() -> str:
    style = Style(
        palette=["#1B9E77", "#D95F02", "#7570B3"],
        background=None,
        grid_color="#C9C2B0",
        inner_radius=0.12,
        outer_radius=0.4,
        max_hoop_width=0.03,
        font_family="serif",
        font_scale=0.05,
    )
    return Hoop(INTERESTS, style=style).to_svg(440, 320)


def wide_with_many_hoops() -> str:
    sets = [set(range(40)), set(range(0, 40, 2)), {1}]
    return Hoop(sets).to_svg(600, 300)


def single_set() -> str:
    diagram = Hoop({"only": {"a", "b"}})
    diagram.highlight_set("only")
    return diagram.to_svg(300, 300)


CASES: list[Callable[[], str]] = [
    plain,
    without_legend,
    highlighted,
    named,
    reordered,
    continuous,
    styled,
    wide_with_many_hoops,
    single_set,
]


def same_picture(actual: str, expected: str) -> bool:
    """Compare two SVG documents, tolerating rounding of coordinates."""
    if NUMBER.sub("#", actual) != NUMBER.sub("#", expected):
        return False
    return all(
        math.isclose(float(a), float(e), rel_tol=1e-4, abs_tol=1e-4)
        for a, e in zip(NUMBER.findall(actual), NUMBER.findall(expected), strict=True)
    )


@pytest.mark.parametrize("case", CASES, ids=lambda case: case.__name__)
def test_snapshot(case: Callable[[], str], request: pytest.FixtureRequest) -> None:
    path = SNAPSHOTS / f"{case.__name__}.svg"
    actual = case()
    if request.config.getoption("--update-snapshots"):
        SNAPSHOTS.mkdir(exist_ok=True)
        path.write_text(actual, encoding="utf-8", newline="\n")
    assert path.exists(), "no reference, create it with pytest --update-snapshots"
    expected = path.read_text(encoding="utf-8")
    assert same_picture(actual, expected), (
        f"the rendering differs from {path.name}; if that is intended, "
        "review it and run pytest --update-snapshots"
    )


def test_comparison_detects_changes() -> None:
    reference = plain()
    assert same_picture(reference, reference)
    assert same_picture(reference, reference.replace("0.45", "0.450001"))
    assert not same_picture(reference, reference.replace("0.45", "0.46"))
    assert not same_picture(reference, reference.replace("#D00000", "#D00001"))
    assert not same_picture(reference, reference.replace("<circle", "<ellipse", 1))

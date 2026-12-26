import itertools
import pathlib
import random
import subprocess
import sys
import urllib.parse
import xml.etree.ElementTree as ET

import pytest

import hoop_diagram
from hoop_diagram import Hoop, Style
from hoop_diagram.visualize import (
    EXACT_ORDER_LIMIT,
    _cycle_length,
    _distances,
    _runs,
    _shortest_cycle,
)

SETS = [{1, 2}, {3, 4}, {1, 3, 5}, {1, 5}]
SVG = "{http://www.w3.org/2000/svg}"


def render(diagram, **kwargs):
    return ET.fromstring(diagram.to_svg(**kwargs))


def test_readme_usage():
    assert hoop_diagram.visualize.Hoop is Hoop


def test_import_ignores_command_line():
    code = "import sys; sys.argv = ['x', '-f', 'kernel.json']; import hoop_diagram"
    subprocess.run([sys.executable, "-c", code], check=True)


@pytest.mark.parametrize("sets", [[], [set()], [set(), set()]])
def test_empty_input_is_rejected(sets):
    with pytest.raises(ValueError):
        Hoop(sets)


def test_runs():
    assert _runs([True, True]) == [(0, 2)]
    assert _runs([False, False]) == []
    assert _runs([True, False, True, True]) == [(2, 3)]
    assert _runs([False, True, False, True]) == [(1, 1), (3, 1)]


def test_hoop_order_is_sorted_and_deterministic():
    assert Hoop([{"b", "c"}, {"a"}]).ordered_elements == ["a", "b", "c"]
    assert Hoop([{1, "a"}, {2}]).ordered_elements == [1, 2, "a"]


def test_explicit_hoop_order():
    assert Hoop(SETS, elements=[5, 4, 3, 2, 1]).ordered_elements == [5, 4, 3, 2, 1]
    for elements in ([1, 2, 3, 4], [1, 2, 3, 4, 5, 6], [1, 1, 2, 3, 4, 5]):
        with pytest.raises(ValueError):
            Hoop(SETS, elements=elements)


def test_set_order_is_preserved_by_default():
    assert Hoop(SETS).ordered_sets == SETS


def test_bring_to_outside():
    diagram = Hoop(SETS)
    diagram.bring_to_outside(2)
    assert diagram.ordered_elements == [1, 3, 4, 5, 2]
    with pytest.raises(ValueError):
        diagram.bring_to_outside(6)


def test_colors_follow_elements():
    diagram = Hoop(SETS)
    before = diagram.to_svg()
    diagram.bring_to_outside(1)
    after = diagram.to_svg()
    assert before != after

    def legend(svg):
        group = ET.fromstring(svg)[-1][0]
        paths, texts = group.findall(f"{SVG}path"), group.findall(f"{SVG}text")
        return [(p.get("stroke"), t.text) for p, t in zip(paths, texts, strict=True)]

    assert legend(before) == legend(after)
    assert [label for _, label in legend(after)] == ["1", "2", "3", "4", "5"]


def test_rotate():
    diagram = Hoop(SETS)
    diagram.rotate()
    assert diagram.sector_order == [3, 0, 1, 2]
    diagram.rotate(-2)
    assert diagram.sector_order == [1, 2, 3, 0]
    diagram.rotate(5)
    assert diagram.sector_order == [0, 1, 2, 3]


def test_make_continuous():
    sets = [{1, 2}, {3}, {1, 3}, {2}, {1}]
    diagram = Hoop(sets)
    diagram.make_continuous(1)
    members = [1 in s for s in diagram.ordered_sets]
    assert members == [True, True, True, False, False]
    assert sorted(diagram.sector_order) == list(range(len(sets)))
    with pytest.raises(ValueError):
        diagram.make_continuous(4)


def test_reset():
    diagram = Hoop(SETS)
    original = diagram.to_svg()
    diagram.bring_to_outside(1)
    diagram.make_continuous(5)
    diagram.rotate(3)
    diagram.minimize_line_breaks()
    diagram.reset()
    assert diagram.to_svg() == original


def test_line_segments():
    assert Hoop(SETS).line_segments == 5
    assert Hoop([{1}, {2}, {1}, {2}]).line_segments == 4
    assert Hoop([{1}, {1}]).line_segments == 1


def test_minimize_line_breaks_is_optimal_for_small_diagrams():
    diagram = Hoop([{1}, {2}, {1}, {2}])
    diagram.minimize_line_breaks()
    assert diagram.line_segments == 2
    assert diagram.sector_order[0] == 0

    rng = random.Random(0)
    for _ in range(20):
        sets = [
            set(rng.sample(range(6), rng.randint(1, 4)))
            for _ in range(rng.randint(2, 6))
        ]
        diagram = Hoop(sets)
        diagram.minimize_line_breaks()
        best = len(sets) * 6
        for order in itertools.permutations(range(len(sets))):
            candidate = Hoop(sets)
            candidate.sector_order = list(order)
            best = min(best, candidate.line_segments)
        assert diagram.line_segments == best
        assert diagram.sector_order[0] == 0


def test_minimize_line_breaks_heuristic_never_worsens():
    rng = random.Random(1)
    for _ in range(10):
        sets = [
            set(rng.sample(range(12), rng.randint(1, 6)))
            for _ in range(EXACT_ORDER_LIMIT + 12)
        ]
        diagram = Hoop(sets)
        before = diagram.line_segments
        diagram.minimize_line_breaks()
        assert diagram.line_segments < before
        assert sorted(diagram.sector_order) == list(range(len(sets)))
        assert diagram.sector_order[0] == 0


def test_heuristic_keeps_an_optimal_order():
    sets = [{i, i + 1} for i in range(EXACT_ORDER_LIMIT + 4)]
    order = list(range(len(sets)))
    dist = _distances(sets)
    result = _shortest_cycle(order, dist)
    assert _cycle_length(result, dist) <= _cycle_length(order, dist)


def test_legend():
    diagram = Hoop([{"a<b", "c"}, {"c"}])
    labels = [text.text for text in render(diagram).iter(f"{SVG}text")]
    assert labels == ["a<b", "c"]
    assert not list(render(diagram, legend=False).iter(f"{SVG}text"))


def test_highlight_follows_reordering():
    diagram = Hoop(SETS)
    diagram.highlight_set({3, 4})
    unrotated = diagram.to_svg()
    diagram.rotate()
    assert diagram.to_svg() != unrotated
    diagram.rotate(-1)
    assert diagram.to_svg() == unrotated


def test_many_elements_and_non_square_canvas():
    diagram = Hoop([set(range(40)), set(range(0, 40, 2))])
    root = render(diagram, width=600, height=300)
    assert root.get("width") == "600" and root.get("height") == "300"


def test_save(tmp_path):
    path = tmp_path / "diagram.svg"
    diagram = Hoop(SETS)
    diagram.save(path)
    assert path.read_text(encoding="utf-8") == diagram.to_svg()


def test_show_opens_the_rendered_diagram(monkeypatch):
    opened = []
    monkeypatch.setattr("webbrowser.open", opened.append)
    diagram = Hoop(SETS)
    diagram.show(width=300, height=200, legend=False)
    (url,) = opened
    path = pathlib.Path(urllib.parse.urlparse(url).path)
    try:
        assert path.suffix == ".svg"
        assert path.read_text(encoding="utf-8") == diagram.to_svg(
            width=300, height=200, legend=False
        )
    finally:
        path.unlink()


def test_version():
    assert hoop_diagram.__version__


def test_repr_svg():
    root = ET.fromstring(Hoop(SETS)._repr_svg_())
    assert root.tag == f"{SVG}svg"


def test_invalid_highlights_are_rejected():
    diagram = Hoop(SETS)
    for call in (
        lambda: diagram.highlight_element(6),
        lambda: diagram.highlight_set({6}),
        lambda: diagram.highlight_set("a"),
        lambda: diagram.highlight_set(index=4),
        lambda: diagram.highlight_set(),
        lambda: diagram.highlight_set({1, 2}, index=0),
    ):
        with pytest.raises(ValueError):
            call()
    assert diagram.highlighted_element is None and diagram.highlighted_set is None


def test_element_and_set_highlights_combine_and_clear():
    diagram = Hoop(SETS)
    plain = diagram.to_svg()
    diagram.highlight_element(5)
    only_element = diagram.to_svg()
    diagram.highlight_set({1, 2})
    assert diagram.highlighted_element == 5 and diagram.highlighted_set == {1, 2}
    both = diagram.to_svg()
    assert len({plain, only_element, both}) == 3
    diagram.clear_highlight()
    assert diagram.to_svg() == plain


def test_duplicate_sets_are_highlighted_by_index_or_name():
    diagram = Hoop([{1}, {2}, {1}], names=["a", "b", "c"])
    diagram.highlight_set({1})
    first = diagram.to_svg()
    diagram.highlight_set(index=2)
    last = diagram.to_svg()
    assert first != last
    diagram.highlight_set("c")
    assert diagram.to_svg() == last
    assert diagram.highlighted_set == {1}


def test_named_sets_are_labelled():
    diagram = Hoop({"a&b": {1, 2}, "c": {2}})
    assert diagram.names == ["a&b", "c"]
    assert diagram.sets == [{1, 2}, {2}]
    texts = [text.text for text in render(diagram, legend=False).iter(f"{SVG}text")]
    assert texts == ["a&b", "c"]
    diagram.rotate()
    texts = [text.text for text in render(diagram, legend=False).iter(f"{SVG}text")]
    assert texts == ["c", "a&b"]
    assert Hoop([{1, 2}, {2}], names=["a&b", "c"]).names == ["a&b", "c"]


@pytest.mark.parametrize("names", [["a"], ["a", "a"], ["a", "b", "c"]])
def test_invalid_names_are_rejected(names):
    with pytest.raises(ValueError):
        Hoop([{1}, {2}], names=names)
    with pytest.raises(ValueError):
        Hoop({"a": {1}}, names=["a"])


def test_style():
    default = Hoop(SETS).to_svg()
    assert Hoop(SETS, style=Style()).to_svg() == default
    styled = Hoop(
        SETS,
        style=Style(palette=["#111111", "#222222"], background=None, grid_color="red"),
    ).to_svg()
    assert "<rect" not in styled
    assert 'stroke="red"' in styled
    assert "#111111" not in styled  # too few colors for five hoops
    assert "#111111" in Hoop([{1}], style=Style(palette=["#111111"])).to_svg()
    for invalid in (
        {"inner_radius": 0.5},
        {"outer_radius": 0.6},
        {"inner_radius": 0},
        {"palette": []},
    ):
        with pytest.raises(ValueError):
            Style(**invalid)


def test_save_png(tmp_path):
    pytest.importorskip("cairosvg")
    path = tmp_path / "diagram.PNG"
    Hoop({"a": {1, 2}, "b": {2}}).save(path, width=200, height=150)
    assert path.read_bytes().startswith(b"\x89PNG")

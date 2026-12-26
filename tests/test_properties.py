"""Properties that hold for every diagram, checked on generated input."""

import itertools
import xml.etree.ElementTree as ET

from hypothesis import given, settings
from hypothesis import strategies as st

from hoop_diagram import Hoop
from hoop_diagram.visualize import (
    _cycle_length,
    _distances,
    _nearest_neighbour,
    _runs,
    _two_opt,
)

settings.register_profile("default", deadline=None)
settings.load_profile("default")

elements = st.integers(min_value=0, max_value=7)
non_empty_sets = st.sets(elements, min_size=1)
few_sets = st.lists(non_empty_sets, min_size=1, max_size=6)
many_sets = st.lists(non_empty_sets, min_size=1, max_size=24)
operations = st.lists(
    st.one_of(
        st.tuples(st.just("bring_to_outside"), elements),
        st.tuples(st.just("make_continuous"), elements),
        st.tuples(st.just("rotate"), st.integers(min_value=-30, max_value=30)),
        st.tuples(st.just("minimize_line_breaks"), st.none()),
        st.tuples(st.just("reset"), st.none()),
    ),
    max_size=8,
)


def apply(diagram: Hoop, operation: tuple[str, int | None]) -> None:
    name, argument = operation
    if name in ("bring_to_outside", "make_continuous"):
        if argument not in diagram.unique_elements:
            return
        getattr(diagram, name)(argument)
    elif name == "rotate":
        assert argument is not None
        diagram.rotate(argument)
    else:
        getattr(diagram, name)()


@given(st.lists(st.booleans(), min_size=1, max_size=20))
def test_runs_cover_exactly_the_members(members: list[bool]) -> None:
    runs = _runs(members)
    covered = [False] * len(members)
    for start, length in runs:
        assert length > 0
        for offset in range(length):
            index = (start + offset) % len(members)
            assert not covered[index]
            covered[index] = True
    assert covered == members
    # Runs are maximal: the positions around a run are not members.
    if not all(members):
        for start, length in runs:
            assert not members[start - 1]
            assert not members[(start + length) % len(members)]


@given(many_sets, operations)
def test_operations_keep_the_diagram_consistent(
    sets: list[set[int]], steps: list[tuple[str, int | None]]
) -> None:
    diagram = Hoop(sets)
    for step in steps:
        apply(diagram, step)
        assert sorted(diagram.sector_order) == list(range(len(sets)))
        assert set(diagram.ordered_elements) == diagram.unique_elements
        assert len(diagram.ordered_elements) == diagram.n
        ET.fromstring(diagram.to_svg())


@given(many_sets, operations)
def test_reset_restores_the_original_diagram(
    sets: list[set[int]], steps: list[tuple[str, int | None]]
) -> None:
    diagram = Hoop(sets)
    original = diagram.to_svg()
    for step in steps:
        apply(diagram, step)
    diagram.reset()
    assert diagram.to_svg() == original


@given(many_sets, st.integers(min_value=-30, max_value=30), st.data())
def test_line_segments_do_not_depend_on_rotation_or_hoop_order(
    sets: list[set[int]], steps: int, data: st.DataObject
) -> None:
    diagram = Hoop(sets)
    segments = diagram.line_segments
    order = list(diagram.sector_order)
    diagram.rotate(steps)
    diagram.bring_to_outside(data.draw(st.sampled_from(sorted(set().union(*sets)))))
    assert diagram.line_segments == segments
    diagram.rotate(-steps)
    assert diagram.sector_order == order


@given(many_sets, st.data())
def test_make_continuous_draws_the_hoop_as_one_line(
    sets: list[set[int]], data: st.DataObject
) -> None:
    element = data.draw(st.sampled_from(sorted(set().union(*sets))))
    diagram = Hoop(sets)
    diagram.make_continuous(element)
    members = [element in s for s in diagram.ordered_sets]
    assert len(_runs(members)) == 1
    assert members[0]


@given(many_sets, operations)
def test_minimize_line_breaks_never_worsens(
    sets: list[set[int]], steps: list[tuple[str, int | None]]
) -> None:
    diagram = Hoop(sets)
    for step in steps:
        apply(diagram, step)
    segments = diagram.line_segments
    first = diagram.sector_order[0]
    diagram.minimize_line_breaks()
    assert diagram.line_segments <= segments
    assert diagram.sector_order[0] == first
    again = diagram.line_segments
    diagram.minimize_line_breaks()
    assert diagram.line_segments == again


@given(few_sets)
def test_minimize_line_breaks_is_optimal_for_few_sets(sets: list[set[int]]) -> None:
    diagram = Hoop(sets)
    diagram.minimize_line_breaks()
    best = diagram.line_segments
    for order in itertools.permutations(range(len(sets))):
        diagram.sector_order = list(order)
        assert diagram.line_segments >= best


@given(many_sets)
def test_two_opt_returns_a_permutation_that_is_not_longer(
    sets: list[set[int]],
) -> None:
    dist = _distances(sets)
    order = list(range(len(sets)))
    tour = _nearest_neighbour(0, order, dist)
    assert sorted(tour) == order
    improved = _two_opt(tour, dist)
    assert sorted(improved) == order
    assert _cycle_length(improved, dist) <= _cycle_length(tour, dist)


@given(
    st.dictionaries(st.text(max_size=8), st.sets(st.text(max_size=8), min_size=1)),
)
def test_any_text_gives_a_valid_document(sets: dict[str, set[str]]) -> None:
    if not sets:
        return
    diagram = Hoop(sets)
    root = ET.fromstring(diagram.to_svg())
    texts = sum(1 for _ in root.iter("{http://www.w3.org/2000/svg}text"))
    assert texts == len(sets) + diagram.n

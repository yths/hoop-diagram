"""Regenerate the diagrams shown in README.md."""

import pathlib

import hoop_diagram

ASSETS = pathlib.Path(__file__).resolve().parent.parent / "assets"
SMALL = (300, 256)
LARGE = (440, 320)

diagram = hoop_diagram.Hoop(sets=[{1, 2}, {3, 4}, {1, 3, 5}, {1, 5}])
diagram.save(ASSETS / "standard.svg", *SMALL)
diagram.highlight_element(5)
diagram.save(ASSETS / "highlighted_element.svg", *SMALL)
diagram.clear_highlight()
diagram.highlight_set({1, 2})
diagram.save(ASSETS / "highlighted_set.svg", *SMALL)
diagram.highlight_element(5)
diagram.save(ASSETS / "highlighted_both.svg", *SMALL)

interests = {
    "Alice": {"cars", "dogs"},
    "Bob": {"hifi"},
    "Charlotte": {"cars", "esport", "hifi"},
    "Dan": {"dogs", "poker"},
    "Eve": {"cars", "food"},
    "Frank": {"dogs"},
    "Grace": {"food", "hifi", "poker"},
}
diagram = hoop_diagram.Hoop(interests)
diagram.save(ASSETS / "named.svg", *LARGE)
diagram.bring_to_outside("cars")
diagram.save(ASSETS / "outside.svg", *LARGE)
diagram.reset()
diagram.make_continuous("dogs")
diagram.save(ASSETS / "continuous.svg", *LARGE)
diagram.reset()
diagram.rotate()
diagram.save(ASSETS / "rotated.svg", *LARGE)
diagram.reset()
diagram.minimize_line_breaks()
diagram.save(ASSETS / "minimized.svg", *LARGE)

style = hoop_diagram.Style(
    palette=["#1B9E77", "#D95F02", "#7570B3", "#E7298A", "#66A61E", "#E6AB02"],
    background="#F7F4EC",
    grid_color="#C9C2B0",
    inner_radius=0.12,
    max_hoop_width=0.03,
    font_family="serif",
)
hoop_diagram.Hoop(interests, style=style).save(ASSETS / "styled.svg", *LARGE)

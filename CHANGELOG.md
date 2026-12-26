# Changelog
All notable changes to this project are documented in this file. The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [0.1.0] - Unreleased
### Added
* legend that maps hoop colors to elements, can be omitted with `legend=False`
* `bring_to_outside`, `make_continuous`, `rotate`, `minimize_line_breaks` and `reset` to reorder a diagram
* `line_segments`, `ordered_sets` and `sector_order` to inspect the current order
* explicit hoop order with `Hoop(sets, elements=[...])`
* named sets, given as a mapping or with `names=[...]`, are labelled around the diagram
* `highlight_set` accepts a name or `index=` to tell equal sets apart
* `clear_highlight`
* `Style` to configure colors and geometry
* `to_svg` returns the diagram as a string, diagrams are displayed in Jupyter notebooks
* PNG export with the optional dependency CairoSVG, `pip install "hoop-diagram[png]"`
* `hoop_diagram.Hoop`, `hoop_diagram.Style` and `hoop_diagram.__version__`
* type hints and `py.typed` marker
* tests, linting, type checking and continuous integration

### Changed
* hoops are sorted by element instead of an order that changed between runs
* colors stay with their element when hoops are reordered
* diagrams with more than nine elements get generated colors
* hoops get thinner with many elements, so that they do not overlap
* the diagram stays circular on non-square canvases
* `show` opens the SVG in the default viewer instead of an image window
* adjacent sectors of a hoop are drawn as a single arc
* Python 3.10 or later is supported, previously 3.14 or later
* empty input raises `ValueError`
* highlighting an unknown element or set raises `ValueError` instead of being ignored
* an element and a set can be highlighted at the same time

### Removed
* dependencies on pycairo and Pillow, the SVG is written directly
* `Hoop.surface`
* command line parsing and logging configuration on import

### Fixed
* `hoop_diagram.visualize` is available after `import hoop_diagram`
* importing no longer fails in Jupyter or pytest

## [0.0.7] and earlier
* releases before this changelog was started

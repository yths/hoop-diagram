# Hoop Diagram
Visualize set intersections as a circular diagram.

![Hoop diagram of the interests of seven people](https://raw.githubusercontent.com/yths/hoop-diagram/main/assets/named.svg)

A hoop diagram shows which elements a collection of sets has in common:
* every **set** is a **sector** of the circle, drawn clockwise from 12 o'clock
* every **element** is a **hoop**, a colored ring around the centre
* a hoop is drawn in a sector if the element is a member of that set

In the diagram above, Charlotte is interested in cars, esport and hifi, and dogs are an interest of Alice, Dan and Frank.

## Features
* draws any list of Python sets, preserves the provided set order
* legend that maps hoop colors to elements
* named sets are labelled around the diagram
* highlight an element, a set, or both
* reorder the diagram: bring a hoop to the outside, make a hoop continuous, rotate, minimize line breaks
* export to resolution independent SVG, or to PNG
* preview of the diagram, and inline display in Jupyter notebooks
* configurable colors and geometry
* no dependencies, fully typed
* released under the permissive MIT License

## Installation
```
pip install hoop-diagram
```
Python 3.10 or later is required. PNG export needs an optional dependency:
```
pip install "hoop-diagram[png]"
```

## Quickstart
```python
import hoop_diagram

diagram = hoop_diagram.Hoop(sets=[{1, 2}, {3, 4}, {1, 3, 5}, {1, 5}])
diagram.show()  # open a preview
diagram.save("diagram.svg")  # write a file
```
![Hoop diagram of four sets](https://raw.githubusercontent.com/yths/hoop-diagram/main/assets/standard.svg)

The first set `{1, 2}` is the sector from 12 to 3 o'clock, which contains the hoops of the elements 1 and 2. Elements can be any hashable Python objects, such as numbers or strings.

## Usage
### Named sets
Pass a mapping of names to sets, or a list of names alongside the sets, to label the sectors:
```python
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

# equivalent
diagram = hoop_diagram.Hoop(list(interests.values()), names=list(interests))
```
This is the diagram at the top of this page. Names must be unique.

### Order of hoops
Hoops are sorted by element from the inside to the outside. Pass `elements` to choose the order yourself, it must list every element exactly once:
```python
diagram = hoop_diagram.Hoop(sets=[{1, 2}, {2, 3}], elements=[3, 1, 2])
```
Colors are assigned in this order, and the legend lists the elements in this order.

### Highlighting
An element and a set can be highlighted, separately or at the same time. The highlighted entry is also set in bold in the legend or in the labels.
```python
diagram = hoop_diagram.Hoop(sets=[{1, 2}, {3, 4}, {1, 3, 5}, {1, 5}])
```
| `diagram.highlight_element(5)` | `diagram.highlight_set({1, 2})` | both |
|---|---|---|
| ![Highlighted element](https://raw.githubusercontent.com/yths/hoop-diagram/main/assets/highlighted_element.svg) | ![Highlighted set](https://raw.githubusercontent.com/yths/hoop-diagram/main/assets/highlighted_set.svg) | ![Highlighted element and set](https://raw.githubusercontent.com/yths/hoop-diagram/main/assets/highlighted_both.svg) |

A set is selected by its value, by its name, or by its position in the list of sets. Use the name or the position if the same set occurs more than once:
```python
diagram.highlight_set({1, 2})  # by value, the first match
diagram.highlight_set("Alice")  # by name, for named sets
diagram.highlight_set(index=0)  # by position
diagram.clear_highlight()  # remove all highlights
```
Highlighting an element or a set that is not part of the diagram raises a `ValueError`.

### Reordering
The order of hoops and sectors can be changed after the diagram was created. The examples start from the diagram of named sets above.

| | |
|---|---|
| `diagram.bring_to_outside("cars")` moves the hoop of an element to the outside. | `diagram.make_continuous("dogs")` brings the sets that contain an element together, starting at 12 o'clock, so that its hoop is a single line. |
| ![Hoop of cars on the outside](https://raw.githubusercontent.com/yths/hoop-diagram/main/assets/outside.svg) | ![Hoop of dogs as a single line](https://raw.githubusercontent.com/yths/hoop-diagram/main/assets/continuous.svg) |
| `diagram.rotate()` rotates clockwise by one sector, `diagram.rotate(-1)` anticlockwise, `diagram.rotate(3)` by three sectors. | `diagram.minimize_line_breaks()` reorders the sets so that the hoops are interrupted as rarely as possible. The set at 12 o'clock stays in place. |
| ![Diagram rotated by one sector](https://raw.githubusercontent.com/yths/hoop-diagram/main/assets/rotated.svg) | ![Diagram with minimized line breaks](https://raw.githubusercontent.com/yths/hoop-diagram/main/assets/minimized.svg) |

The operations can be combined, and `diagram.reset()` restores the original order. Highlights are kept when the order changes.

`minimize_line_breaks()` finds the best order for up to eight sets and a good order for larger diagrams. It never makes a diagram worse. The current state can be inspected:
```python
diagram = hoop_diagram.Hoop(interests)
diagram.line_segments  # 13, the number of separate arcs in the diagram
diagram.minimize_line_breaks()
diagram.line_segments  # 7
diagram.ordered_elements  # elements from the innermost to the outermost hoop
diagram.ordered_sets  # sets clockwise from 12 o'clock
diagram.sector_order  # the same as positions in the original list of sets
```

### Output
```python
diagram.show()  # preview in the default viewer for SVG files
diagram.save("diagram.svg")  # SVG file
diagram.save("diagram.png")  # PNG file, needs hoop-diagram[png]
svg = diagram.to_svg(width=640, height=480)  # SVG document as a string
```
All four accept `width` and `height` in pixels, 1024 by 1024 by default, and `legend=False` to omit the legend. The diagram stays circular and is centred if the canvas is not square. In a Jupyter notebook, a diagram is displayed when it is the result of a cell.

### Styling
Colors and geometry are configured with a `Style`:
```python
style = hoop_diagram.Style(
    palette=["#1B9E77", "#D95F02", "#7570B3", "#E7298A", "#66A61E", "#E6AB02"],
    background="#F7F4EC",
    grid_color="#C9C2B0",
    inner_radius=0.12,
    max_hoop_width=0.03,
    font_family="serif",
)
diagram = hoop_diagram.Hoop(interests, style=style)
```
![Diagram with a custom style](https://raw.githubusercontent.com/yths/hoop-diagram/main/assets/styled.svg)

| Option | Default | Description |
|---|---|---|
| `palette` | nine colors | colors of the hoops, hues are generated if there are more hoops than colors |
| `inner_radius` | `0.05` | radius of the inner circle |
| `outer_radius` | `0.45` | radius of the outer circle, at most `0.5` |
| `frame_width` | `0.001` | line width of circles and spokes |
| `max_hoop_width` | `0.02` | line width of the hoops, reduced automatically if hoops would overlap |
| `highlight_width` | `0.004` | line width of the dashed outline of a highlight |
| `highlight_dash` | `0.01` | dash length of the outline of a highlight |
| `frame_color` | `"#000000"` | color of the inner circle, the outer circle and the spokes |
| `grid_color` | `"#808080"` | color of the circles between the hoops and of the outline of a highlight |
| `highlight_color` | `"#808080"` | fill color of a highlight |
| `highlight_opacity` | `0.3` | opacity of the fill of a highlight |
| `background` | `"#FFFFFF"` | background color, `None` for a transparent background |
| `text_color` | `"#000000"` | color of legend and labels |
| `font_family` | `"sans-serif"` | font of legend and labels |
| `font_scale` | `0.04` | font size as a fraction of the shorter side of the canvas |

Lengths are fractions of the side of the square that the diagram is drawn in. Colors are CSS color strings.

## Reference
| | |
|---|---|
| `Hoop(sets, elements=None, names=None, style=None)` | create a diagram from a list of sets or a mapping of names to sets |
| `highlight_element(element)` | highlight the hoop of an element |
| `highlight_set(set_or_name)`, `highlight_set(index=i)` | highlight the sector of a set |
| `clear_highlight()` | remove all highlights |
| `bring_to_outside(element)` | move the hoop of an element to the outside |
| `make_continuous(element)` | bring the sets that contain an element together |
| `rotate(steps=1)` | rotate clockwise by a number of sectors |
| `minimize_line_breaks()` | reorder the sets to reduce the number of line segments |
| `reset()` | restore the original order of hoops and sectors |
| `line_segments`, `ordered_elements`, `ordered_sets`, `sector_order` | inspect the current order |
| `to_svg(width, height, legend)` | return the diagram as an SVG string |
| `save(path, width, height, legend)` | write an SVG or PNG file |
| `show(width, height, legend)` | open a preview |

A diagram needs at least one non-empty set, otherwise a `ValueError` is raised.

## References
* [Peter Rodgers, Peter Chapman, Andrew Blake, Martin Nöllenburg, Markus Wallinger, & Alexander Dobler. (2024). Hoop Diagrams: A Set Visualization Method.](https://arxiv.org/abs/2406.13260)

## License
Released under the [MIT License](https://github.com/yths/hoop-diagram/blob/main/LICENSE.md). Changes are recorded in the [changelog](https://github.com/yths/hoop-diagram/blob/main/CHANGELOG.md).

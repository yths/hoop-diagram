"""Visualize set intersections as hoop diagrams."""

import importlib.metadata

from . import visualize
from .visualize import Hoop, Style

try:
    __version__ = importlib.metadata.version("hoop-diagram")
except importlib.metadata.PackageNotFoundError:  # pragma: no cover
    # The package is used from a source tree without being installed.
    __version__ = "0+unknown"

__all__ = ["Hoop", "Style", "__version__", "visualize"]

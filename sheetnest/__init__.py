"""True-shape nesting of sheet parts on a grid of bits."""

from .dxf import parts_from_dxf, to_dxf
from .raster import Mask, first_fit, place, rasterise, rotate, seg_box_dist2
from .search import Nest, Part, Placement, nest, shoelace
from .verify import smallest_gap

__all__ = ["parts_from_dxf", "to_dxf", "Mask", "first_fit", "place", "rasterise", "rotate", "seg_box_dist2", "Nest", "Part",
           "Placement", "nest", "shoelace", "smallest_gap"]

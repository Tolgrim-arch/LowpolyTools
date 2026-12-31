"""LowpolyTools: build functional low-poly characters (flat-shaded, few triangles) for AI agents."""
from .mesh import Mesh
from .glb import write_glb
from .preview import render, sheet

__all__ = ["Mesh", "write_glb", "render", "sheet"]
__version__ = "0.1.0"

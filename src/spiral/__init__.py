"""Adaptive spiral recurrent primitive (Track G, docs/current/88-spiral-primitive-design.md).

Optional PyTorch package. The BrainOS kernel is stdlib-only and never imports this.
"""
from .cell import SpiralCell, SpiralState, cayley_dense, cayley_woodbury

__all__ = ["SpiralCell", "SpiralState", "cayley_dense", "cayley_woodbury"]

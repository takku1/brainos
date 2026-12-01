"""Adaptive spiral recurrent primitive (Track G, docs/current/88-spiral-primitive-design.md).

Framework layer only: the cell and its rotation solvers. Training, datasets and benchmarks are the
application in demo/spiral_bench. Optional PyTorch dependency; the BrainOS kernel never imports this.
"""
from .cell import SpiralCell, SpiralState, cayley_dense, cayley_woodbury

__all__ = ["SpiralCell", "SpiralState", "cayley_dense", "cayley_woodbury"]

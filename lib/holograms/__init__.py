'''Holograms of patterns of traps, and the engine that computes them.

The engine (``Optics``, ``Geometry``, the backends and ``reference``)
needs no Qt.  ``CGH``, ``QCGHTree`` and ``QHologramWorker`` do, and are
imported when they are asked for.
'''
from typing import TYPE_CHECKING

from QHOT.lib.lazy import lazy
from .backends import Backend, NumpyBackend
from .optics import Geometry, Optics

if TYPE_CHECKING:
    from .qcgh import QCGH
    from .qcghtree import QCGHTree
    from .qhologramworker import QHologramWorker

__all__ = ('Backend QCGH Geometry NumpyBackend Optics QCGHTree '
           'QHologramWorker').split()

__getattr__, __dir__ = lazy(__name__, dict(
    QCGH='qcgh', QCGHTree='qcghtree', QHologramWorker='qhologramworker'))

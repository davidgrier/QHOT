'''Types used throughout the QHOT pipeline.'''
from typing import Any, Protocol

import numpy as np
from numpy.typing import NDArray


__all__ = ('Field Hologram Shape Position Displacement '
           'PatternSource').split()


# 2D complex array produced by the CGH pipeline.
# dtype is np.complex64 by default; subclasses may use np.complex128.
Field = np.ndarray

# Quantized phase hologram (uint8) ready for display on the SLM.
Hologram = NDArray[np.uint8]

# Hologram and SLM dimensions: (height, width) in pixels.
Shape = tuple[int, int]

# Three-dimensional trap position [pixels]: (x, y, z).
Position = NDArray[np.float64]

# Three-dimensional displacement vector [pixels]: (dx, dy, dz).
Displacement = NDArray[np.float64]


class PatternSource(Protocol):

    '''Something that has a pattern of traps, and says when it changes.

    A :class:`~QHOT.lib.traps.QTrapOverlay.QTrapOverlay` is one.  A
    :class:`~QHOT.lib.holograms.QCGH.QCGH` follows it.
    '''

    #: Emitted, with no arguments, when the pattern changes.  It is a Qt
    #: signal, which the class has as a descriptor and an instance as a bound
    #: signal, and no annotation says both.
    patternChanged: Any

    def pattern(self) -> tuple:
        '''Return the traps as they are now, a tuple of ``TrapSpec``.'''
        ...

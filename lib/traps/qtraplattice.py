'''A group that makes its own traps, at places on a square lattice.'''
from qtpy import QtCore

from QHOT.lib.traps.qtrapgroup import QTrapGroup


class QTrapLattice(QTrapGroup):

    '''Group of traps that its parameters place on a square lattice.

    The base class of arrays, letters and text.  A subclass sets its own
    parameters, implements ``_populate()`` to make the traps from them, and
    calls it at the end of ``__init__``.  The setter of a parameter that
    changes which traps there are calls ``_repopulate()``.

    Changing ``separation`` does not make the traps again: it moves them, so
    that they keep their amplitudes and phases, and the pattern its
    rotation.

    Parameters
    ----------
    separation : float
        Distance between neighboring places of the lattice [pixels], at
        least 1.  Default: 40.
    *args, **kwargs
        Forwarded to ``QTrapGroup``.

    Attributes
    ----------
    separation : float
        Distance between neighboring places of the lattice [pixels].

    Signals
    -------
    reshaping : ()
        Emitted immediately before the existing traps are cleared.
    reshaped : ()
        Emitted after the new traps have been added.
    '''

    #: Emitted when the group begins to make its traps again.
    reshaping = QtCore.Signal()
    #: Emitted when the group has made its traps again.
    reshaped = QtCore.Signal()

    def __init__(self, *args, separation: float = 40., **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self._separation = max(1., float(separation))

    @property
    def separation(self) -> float:
        '''Distance between neighboring places of the lattice [pixels].'''
        return self._separation

    @separation.setter
    def separation(self, separation: float) -> None:
        separation = max(1., float(separation))
        self.scale(separation / self._separation)

    def _scaleSilently(self, factor: float, cx: float, cy: float) -> None:
        '''Scale the pattern, with its spacing.'''
        super()._scaleSilently(factor, cx, cy)
        self._separation *= factor

    def _populate(self) -> None:
        '''Make the traps that the parameters describe, around the center
        of the group.'''
        raise NotImplementedError

    def _repopulate(self) -> None:
        '''Signal, clear direct children, repopulate, and signal again.'''
        self.reshaping.emit()
        for child in list(self):
            child.setParent(None)
        self._populate()
        self.reshaped.emit()

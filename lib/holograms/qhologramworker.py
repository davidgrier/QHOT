'''Computes holograms in a thread of its own.'''
from __future__ import annotations

import logging
from collections.abc import Iterable

from qtpy import QtCore

from QHOT.lib.traps import TrapSpec
from .backends import Backend
from .optics import Optics


logger = logging.getLogger(__name__)

__all__ = ['QHologramWorker']


class QHologramWorker(QtCore.QObject):

    '''Computes holograms in the thread that it lives in.

    The worker is given a pattern of traps and the optics, both plain
    values that nothing else changes, and returns the hologram.  It owns
    its backend and touches nothing that the interface owns, so it needs
    no locks.

    Parameters
    ----------
    backend : Backend
        What computes the holograms.
    parent : QtCore.QObject or None
        Qt parent object.

    Signals
    -------
    done : Signal(object, object)
        The hologram, an array of ``uint8``, and what the optimizer found
        for its traps, for :meth:`Backend.recall
        <QHOT.lib.holograms.backends.Backend.recall>`.
    failed : Signal(str)
        The reason that a hologram could not be computed.
    '''

    #: Emitted with the hologram and what the optimizer found for its traps.
    done = QtCore.Signal(object, object)
    #: Emitted with the reason that a hologram could not be computed.
    failed = QtCore.Signal(str)

    def __init__(self,
                 backend: Backend,
                 parent: QtCore.QObject | None = None) -> None:
        super().__init__(parent)
        self.backend = backend
        self._memory: dict = {}     # where the last iterations ended

    @QtCore.Slot(object, object, int)
    def compute(self,
                pattern: Iterable[TrapSpec],
                optics: Optics,
                iterations: int) -> None:
        '''Compute the hologram of a pattern and emit ``done``.

        The iterations go on from those of the last hologram.  Emits
        ``failed`` with the reason if the computation raises an exception.
        '''
        try:
            hologram = self.backend.hologram(pattern,
                                             optics,
                                             iterations,
                                             self._memory)
        except Exception as ex:
            logger.exception('hologram computation failed')
            self.failed.emit(str(ex))
            return
        # a copy, because the next hologram changes the memory
        found = dict(self._memory) if iterations > 0 else {}
        self.done.emit(hologram, found)

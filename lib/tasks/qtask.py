from __future__ import annotations

import logging
from collections.abc import Sequence
from enum import Enum, auto
from typing import TYPE_CHECKING, ClassVar

from qtpy import QtCore

from pyqtgraph import ImageItem
from QVideo.dvr import QDVRWidget
from QHOT.lib.qsavefile import QSaveFile
from QHOT.lib.qscreensource import QScreenSource
from QHOT.lib.traps.qtrapoverlay import QTrapOverlay
from QHOT.lib.holograms.qcgh import QCGH

if TYPE_CHECKING:
    from QHOT.lib.tasks.qtaskmanager import QTaskManager


logger = logging.getLogger(__name__)

__all__ = ['QTask']


class QTask(QtCore.QObject):

    '''Base class for QHOT experimental tasks.

    Subclasses declare a ``parameters`` class variable listing
    pyqtgraph ``Parameter`` specs for their configurable fields.
    ``toDict()`` and ``fromDict()`` use this declaration together
    with the class registry to serialize and reconstruct tasks.

    A task is a frame-synchronized operation on the trapping system.
    The task manager connects each registered task to
    ``QHOTScreen.newFrame`` so that ``process()`` is called once per
    display frame.

    Subclasses override one or more lifecycle hooks:

    ``initialize()``
        Called once on the first active frame (after any delay).
        Use it to set up trajectories, acquire resources, or perform
        a one-shot action.  The previous blocking task (if any) is
        available via ``self.previous``.
    ``process(frame)``
        Called once per frame while the task is running.  ``frame``
        is a zero-based counter.  Call ``self.finish()`` to end the
        task early.  Never called when ``duration == 0``.
    ``complete()``
        Called once after the last ``process()`` call, or immediately
        after ``initialize()`` when ``duration == 0``.  Use it to
        release resources or store results for the next task.

    Attributes
    ----------
    overlay : QTrapOverlay
        The trap overlay.
    cgh : CGH
        The hologram computation engine.
    dvr : QDVRWidget
        The video recorder.
    save : QSaveFile
        The file helper.
    image : ImageItem
        The live video image.
    screen : QScreenSource
        What the video screen shows, to be recorded.
    previous : QTask or None
        The blocking task that completed immediately before this one,
        set by the manager when the task is activated.

    The resources that a task works with are given to it by the
    :class:`~QHOT.lib.tasks.qtaskmanager.QTaskManager` that takes it,
    and do not exist before: a task works only as a part of the program.
    ``previous`` and ``manager`` are set by the manager as well.

    Parameters
    ----------
    delay : int
        Number of rendered frames to skip before ``initialize()``
        is called.  Default: 0.
    duration : int or None
        Maximum number of frames passed to ``process()`` before the
        task auto-completes.  ``0`` means complete immediately after
        ``initialize()`` without calling ``process()``.  ``None``
        (default) means run until ``finish()`` or ``abort()`` is
        called.

    Signals
    -------
    started
        Emitted immediately after ``initialize()`` returns, unless the
        hook has ended the task.
    finished
        Emitted after ``complete()`` returns successfully.
    failed : str
        Emitted with a human-readable reason when the task cannot
        complete (exception in a hook, or ``abort()`` called).
    '''

    class State(Enum):
        '''Lifecycle state of a QTask.'''
        PENDING = auto()  #: not yet started
        RUNNING = auto()  #: actively receiving frames
        COMPLETED = auto()  #: finished successfully
        FAILED = auto()  #: ended by error or abort

    #: Emitted immediately after ``initialize()`` returns.
    started = QtCore.Signal()
    #: Emitted after ``complete()`` returns successfully.
    finished = QtCore.Signal()
    #: Emitted with an error description when the task cannot complete.
    failed = QtCore.Signal(str)

    #: Registry mapping class name → class, populated by
    #: ``__init_subclass__``.
    _registry: ClassVar[dict[str, type[QTask]]] = {}

    #: pyqtgraph Parameter specs for task-specific configurable fields.
    #: Override in subclasses.  Each entry is a dict accepted by
    #: ``Parameter.create``, e.g.
    #: ``dict(name='filename', type='str', value='')``.  The type
    #: ``'filename'`` shows ``placeholder`` while the name is empty, and
    #: ``check`` is a function that raises ``ValueError`` for a value that
    #: the user may not enter.
    parameters: ClassVar[Sequence[dict]] = ()

    overlay: QTrapOverlay
    cgh: QCGH
    dvr: QDVRWidget
    save: QSaveFile
    image: ImageItem
    screen: QScreenSource
    manager: QTaskManager

    def __init_subclass__(cls, **kwargs: object) -> None:
        super().__init_subclass__(**kwargs)
        QTask._registry[cls.__name__] = cls

    def __init__(self,
                 *,
                 delay: int = 0,
                 duration: int | None = None,
                 parent: QtCore.QObject | None = None) -> None:
        super().__init__(parent)
        self.delay = int(delay)
        self.duration = (int(duration)
                         if duration is not None else None)
        self._state = self.State.PENDING
        self._frame = 0
        self._skip = 0
        self.previous: QTask | None = None

    # ------------------------------------------------------------------
    # Public read-only state

    @property
    def state(self) -> QTask.State:
        '''Current lifecycle state.'''
        return self._state

    # ------------------------------------------------------------------
    # Lifecycle hooks — override in subclasses

    def initialize(self) -> None:
        '''Called once on the first active frame.

        Override to set up trajectories, acquire resources, or
        perform a one-shot action.  Access the previously completed
        blocking task via ``self.previous``.
        '''

    def process(self, frame: int) -> None:
        '''Called once per frame while the task is running.

        Parameters
        ----------
        frame : int
            Zero-based count of ``process()`` calls for this task.
        '''

    def complete(self) -> None:
        '''Called once after the last ``process()`` call.

        Override to release resources or store results that the
        next task can read via its ``self.previous`` attribute.
        '''

    def check(self) -> None:
        '''Raise if the task could not do what its parameters ask.

        Called when the user starts the queue, before any task runs, so
        that a mistake is found while somebody is there to mend it.
        Override it to check what is known then: a file name that cannot be
        used, but not whether there is something to move.
        '''

    # ------------------------------------------------------------------
    # Public control

    def finish(self) -> None:
        '''End the task normally from within ``process()``.

        Calls ``complete()`` and transitions to ``COMPLETED``.
        Has no effect if the task is not currently ``RUNNING``.
        '''
        if self._state is self.State.RUNNING:
            self._finish()

    def abort(self, reason: str = 'aborted') -> None:
        '''Cancel the task immediately.

        Transitions to ``FAILED`` and emits ``failed``.  Has no
        effect if the task has already completed or failed.

        Parameters
        ----------
        reason : str
            Human-readable explanation passed to the ``failed``
            signal.
        '''
        if self._state in (self.State.PENDING, self.State.RUNNING):
            logger.info(f'{type(self).__name__} aborted: {reason}')
            self._state = self.State.FAILED
            self.failed.emit(reason)

    def reset(self) -> None:
        '''Return the task to ``PENDING`` state for re-execution.

        Resets the frame counter and clears ``previous``.  Has no
        effect on a task that is currently ``RUNNING``.
        '''
        if self._state is not self.State.RUNNING:
            self._state = self.State.PENDING
            self._frame = 0
            self._skip = 0
            self.previous = None

    # ------------------------------------------------------------------
    # Serialization

    def toDict(self) -> dict:
        '''Serialize the task to a plain dict.

        Returns
        -------
        dict
            Contains ``'type'`` (class name), ``'delay'``, and the
            current value of each declared parameter attribute.  Pass
            the result to ``QTask.fromDict()`` to reconstruct an
            equivalent task.
        '''
        d: dict = {'type': type(self).__name__, 'delay': self.delay}
        d.update({p['name']: getattr(self, p['name'])
                  for p in type(self).parameters})
        return d

    @staticmethod
    def registry() -> dict[str, type[QTask]]:
        '''Return the task types of the program, by class name.

        A task registers itself when its module is imported
        (``__init_subclass__``), and the program's tasks are the modules
        of ``QHOT.tasks``, which imports this one, so it is imported here
        and not at the top: this is the one place that the generic
        machinery asks for the concrete tasks.
        '''
        import QHOT.tasks  # noqa: F401 -- fills QTask._registry
        return QTask._registry

    @classmethod
    def fromDict(cls, d: dict) -> QTask:
        '''Reconstruct a task from a serialized dict.

        Parameters
        ----------
        d : dict
            A dict previously produced by ``toDict()``.

        Returns
        -------
        QTask
            A new instance of the appropriate subclass.

        Raises
        ------
        ValueError
            If there is no ``'type'`` key, or it does not match any
            registered class.
        '''
        d = dict(d)
        if 'type' not in d:
            raise ValueError("a task needs a 'type', such as type = 'Delay'")
        typename = d.pop('type')
        klass = cls.registry().get(typename)
        if klass is None:
            raise ValueError(f'unknown task type: {typename!r}')
        return klass(**d)

    # ------------------------------------------------------------------
    # Internal machinery — called by QTaskManager

    def _start(self, previous: QTask | None = None) -> None:
        '''Transition to RUNNING.

        Parameters
        ----------
        previous : QTask or None
            The blocking task that completed just before this one,
            or ``None`` if this is first in the queue.
        '''
        self.previous = previous
        self._state = self.State.RUNNING

    @QtCore.Slot()
    def _step(self) -> None:
        '''Advance the task by one frame.  Called by QTaskManager.'''
        if self._state is not self.State.RUNNING:
            return
        if self._skip < self.delay:
            self._skip += 1
            return
        if self._frame == 0:
            try:
                self.initialize()
            except Exception as exc:
                self._fail(str(exc))
                return
            if self._state is not self.State.RUNNING:   # ended by the hook
                return
            self.started.emit()
            if self.duration == 0:
                self._finish()
                return
        try:
            self.process(self._frame)
        except Exception as exc:
            self._fail(str(exc))
            return
        if self._state is not self.State.RUNNING:       # ended by the hook
            return
        self._frame += 1
        if self.duration is not None and self._frame >= self.duration:
            self._finish()

    # ------------------------------------------------------------------
    # Private helpers

    def _finish(self) -> None:
        try:
            self.complete()
        except Exception as exc:
            self._fail(str(exc))
            return
        self._state = self.State.COMPLETED
        self.finished.emit()

    def _fail(self, reason: str) -> None:
        logger.exception(f'{type(self).__name__} failed: {reason}')
        self._state = self.State.FAILED
        self.failed.emit(reason)

'''Schedules the tasks of QHOT and advances them frame by frame.'''
from __future__ import annotations

import contextlib
import logging
from collections import deque
from typing import cast

from qtpy import QtCore

from pyqtgraph import ImageItem
from QVideo.dvr import QDVRWidget
from QHOT.lib.qsavefile import QSaveFile
from QHOT.lib.qscreensource import QScreenSource
from QHOT.lib.traps.qtrapoverlay import QTrapOverlay
from QHOT.lib.holograms.qcgh import QCGH
from QHOT.lib.tasks.qtask import QTask


logger = logging.getLogger(__name__)


class QTaskManager(QtCore.QObject):

    '''Schedules and dispatches QHOT tasks.

    Advances each registered task by one step each time :meth:`step` is
    called, which is once per video frame when it is connected to
    ``QHOTScreen.newFrame``.  Blocking tasks are queued
    sequentially: the next task starts only after the current one
    finishes.  Non-blocking tasks start immediately and run in
    parallel with the blocking queue.

    The full ordered list of registered blocking tasks is retained in
    ``scheduled`` even after tasks complete, so the same sequence can
    be inspected and re-run.  Call ``clear()`` to discard it, or
    ``restart()`` to run it again from fresh instances.

    When a blocking task finishes, the completed task object is
    passed to the next task's ``initialize()`` via ``task.previous``,
    allowing results to flow down the queue without a shared
    dictionary.

    If a blocking task fails, the remaining pending tasks are cleared
    and logged.  Background tasks fail independently without
    affecting the queue.

    The manager owns the resources that tasks work with (the trap
    overlay, the CGH, the recorder, the file helper, the live image and the
    screen)
    and gives them to each task as it takes the task (:meth:`register`,
    :meth:`load`, :meth:`inject`).
    All of them are required: the manager is one part of a program that
    has them all.

    Parameters
    ----------
    overlay : QTrapOverlay
        The trap overlay, stored as ``self.overlay``.
    cgh : CGH
        The hologram computation engine, stored as ``self.cgh``.
    dvr : QDVRWidget
        The video recorder, stored as ``self.dvr``.
    save : QSaveFile
        The file helper, stored as ``self.save``.
    image : ImageItem
        The live video image, stored as ``self.image``.
    screen : QScreenSource
        What the screen shows, stored as ``self.screen``.
    parent : QObject or None
        Qt parent object.

    Attributes
    ----------
    RESOURCES : tuple[str, ...]
        The names of the resources that the manager gives to its tasks.
    '''

    #: Emitted whenever the active task, queue, background list, or
    #: pause state changes.  Connect widgets to this signal and call
    #: their refresh method to stay up to date.
    changed = QtCore.Signal()
    #: Emitted, after ``changed``, with what to tell the user when a task
    #: fails by itself (not when the user stops it).
    failed = QtCore.Signal(str)

    #: The resources that the manager gives to its tasks.
    RESOURCES = ('overlay', 'cgh', 'dvr', 'save', 'image', 'screen')

    def __init__(self,
                 *,
                 overlay: QTrapOverlay,
                 cgh: QCGH,
                 dvr: QDVRWidget,
                 save: QSaveFile,
                 image: ImageItem,
                 screen: QScreenSource,
                 parent: QtCore.QObject | None = None) -> None:
        super().__init__(parent)
        self.overlay = overlay
        self.cgh = cgh
        self.dvr = dvr
        self.save = save
        self.image = image
        self.screen = screen
        self._schedule: list[QTask] = []
        self._queue: deque[QTask] = deque()
        self._background: list[QTask] = []
        self._current: QTask | None = None
        self._currentStepped = False
        self._paused = False
        self._stepping = False

    # ------------------------------------------------------------------
    # Public read-only properties

    @property
    def paused(self) -> bool:
        '''True when frame dispatch is suspended for all tasks.'''
        return self._paused

    @property
    def active(self) -> QTask | None:
        '''The blocking task that has received at least one frame, or ``None``.

        A task that has been activated but not yet stepped (e.g. because
        the manager is paused) is not considered active; it appears in
        ``queued`` instead.
        '''
        return self._current if self._currentStepped else None

    @property
    def activeRaw(self) -> QTask | None:
        '''The activated blocking task whether or not it has been stepped.

        Prefer ``active`` for display and ``queued`` for the full list of
        not-yet-completed tasks.
        '''
        return self._current

    @property
    def queueSize(self) -> int:
        '''Number of blocking tasks waiting (excludes active task).'''
        return len(self._queue)

    @property
    def queued(self) -> list[QTask]:
        '''All blocking tasks not yet receiving frames.

        Includes the activated-but-not-yet-stepped task (if any) at
        position 0, followed by the remaining pending tasks.  This is
        the canonical list for saving.
        '''
        head = ([] if self._currentStepped or self._current is None
                else [self._current])
        return head + list(self._queue)

    @property
    def scheduled(self) -> list[QTask]:
        '''All registered blocking tasks in registration order.

        Includes tasks in every state (pending, running, completed,
        failed).  This list persists until ``clear()`` is called,
        allowing completed runs to be inspected and restarted.
        '''
        return list(self._schedule)

    @property
    def background(self) -> list[QTask]:
        '''Snapshot of the currently running background tasks.'''
        return list(self._background)

    # ------------------------------------------------------------------
    # Public control

    def register(self,
                 task: QTask,
                 *,
                 blocking: bool = True) -> QTask:
        '''Register a task with the manager.

        Blocking tasks are run one at a time in the order they are
        registered.  The first blocking task starts immediately; each
        subsequent task waits for the previous one to finish.

        Non-blocking tasks start immediately and run in parallel with
        the blocking queue until they complete or are stopped.

        Parameters
        ----------
        task : QTask
            The task to register.
        blocking : bool
            ``True`` (default) to add to the sequential blocking
            queue.  ``False`` to start immediately as a background
            task.

        Returns
        -------
        QTask
            The registered task, for inspection or chaining.
        '''
        self._attach(task)
        if blocking:
            task.finished.connect(self._onBlockingFinished)
            task.failed.connect(self._onBlockingFailed)
            self._schedule.append(task)
            self._queue.append(task)
            if self._current is None:
                self._activateNext()
            else:
                self.changed.emit()
        else:
            task.finished.connect(self._onBackgroundFinished)
            task.failed.connect(self._onBackgroundFailed)
            self._background.append(task)
            task._start()
            self.changed.emit()
        return task

    def problem(self) -> tuple[QTask, str] | None:
        '''Look for a task in the queue that could not do its work.

        Returns
        -------
        tuple[QTask, str] or None
            The first task whose :meth:`~QHOT.lib.tasks.qtask.QTask.check`
            fails, and why; ``None`` if there is none.
        '''
        for task in self.queued:
            try:
                task.check()
            except (OSError, ValueError) as error:
                return task, str(error)
        return None

    def pause(self, state: bool = True) -> None:
        '''Suspend or resume frame dispatch for all tasks.

        Parameters
        ----------
        state : bool
            ``True`` to pause (default), ``False`` to resume.
        '''
        if state != self._paused:
            self._paused = state
            self.changed.emit()

    def toList(self) -> list[dict]:
        '''Return the tasks that wait to run, as a list that ``load`` reads.

        The active task and the background tasks are not included.

        Returns
        -------
        list[dict]
            The ``QTask.toDict()`` of each queued task, in order.
        '''
        return [task.toDict() for task in self.queued]

    def enqueue(self, tasks: list[QTask]) -> None:
        '''Add the tasks that the user has chosen to the queue.

        A manager that is idle is paused, so that the user can look at
        what has been added before it runs.

        Parameters
        ----------
        tasks : list[QTask]
            The tasks to register, in order.
        '''
        idle = self._current is None and not self._background
        for task in tasks:
            self.register(task)
        if idle:
            self.pause(True)

    def load(self, task_dicts: list[dict]) -> None:
        '''Deserialize a list of task dicts and enqueue the tasks.

        Each task is given the resources of the manager as it is taken.

        Parameters
        ----------
        task_dicts : list[dict]
            Dicts previously produced by ``QTask.toDict()``, such as
            :meth:`toList` returns.
        '''
        self.enqueue([QTask.fromDict(d) for d in task_dicts])

    def stop(self) -> None:
        '''Rewind the schedule to the beginning and pause.

        Aborts any running tasks, resets every scheduled task to
        ``PENDING``, and leaves the manager paused at the first task —
        ready to run again when ``pause(False)`` is called.
        The ``scheduled`` list is preserved.  Call ``clear()`` to
        discard it entirely.
        '''
        self._stop('manager stopped')

    @QtCore.Slot(str)
    def fail(self, reason: str) -> None:
        '''Stop a run that cannot go on, and say why.

        Something that the tasks need has gone: the camera was lost, or
        a recording stopped by itself.  The run is stopped as by
        :meth:`stop`, with *reason* given to the tasks that it aborts, so
        that an unattended queue does not carry on without it.  Nothing
        happens when no task is running.

        Parameters
        ----------
        reason : str
            What went wrong, as the source reports it.
        '''
        if self._current is None and not self._background:
            return
        logger.error(f'Stopping the queue: {reason}')
        self._stop(reason)

    def clear(self) -> None:
        '''Stop all tasks and discard the entire schedule.

        After this call the manager is completely idle with no
        registered blocking tasks.
        '''
        self._abortActiveAndBackground('manager stopped')
        self._schedule.clear()
        self._queue.clear()
        self._current = None
        self._currentStepped = False
        self._paused = False
        self.changed.emit()

    def restart(self) -> None:
        '''Re-run the current schedule from fresh task instances.

        Serializes the current ``scheduled`` list, clears the manager,
        then reloads the specs so that every task starts from
        ``PENDING`` with its saved parameters.  Has no effect if the
        schedule is empty.
        '''
        specs = [t.toDict() for t in self._schedule]
        if not specs:
            return
        self.clear()
        self.load(specs)

    def remove(self, task: QTask) -> None:
        '''Remove a task from the schedule and pending queue.

        Has no effect if *task* is not in the schedule, or if it is
        the currently active (running) task.

        Parameters
        ----------
        task : QTask
            The task to remove.
        '''
        if task is self._current:
            logger.warning('remove: cannot remove the active task')
            return
        if task not in self._schedule:
            return
        self._schedule.remove(task)
        with contextlib.suppress(ValueError):   # not pending: it is done
            self._queue.remove(task)
        self.changed.emit()

    def reorder(self, tasks: list[QTask]) -> None:
        '''Reorder the persistent schedule and pending queue.

        Accepts a permutation of the current ``scheduled`` list and
        updates the manager so that pending tasks run in the new order.
        Already-running and completed tasks are left in place; only the
        relative order of ``PENDING`` tasks changes.

        Has no effect if *tasks* does not contain exactly the same task
        objects as ``scheduled`` (checked by identity, not equality).

        Parameters
        ----------
        tasks : list[QTask]
            All scheduled tasks in the desired new order.
        '''
        if {id(t) for t in tasks} != {id(t) for t in self._schedule}:
            logger.warning('reorder: task set mismatch; ignoring')
            return
        self._schedule[:] = tasks
        pending = [t for t in tasks
                   if t.state is QTask.State.PENDING
                   and t is not self._current]
        self._queue.clear()
        self._queue.extend(pending)
        self.changed.emit()

    def inject(self, tasks: list[QTask]) -> None:
        '''Prepend tasks to the blocking queue without adding to the schedule.

        Used by ``Repeat`` to insert fresh copies of a sub-sequence at
        the front of the queue.  The manager's resources are injected
        into each task and signal connections are wired up, but the
        tasks are **not** added to ``_schedule``, so they do not persist
        across ``stop()`` / ``restart()`` calls.

        Parameters
        ----------
        tasks : list[QTask]
            Tasks to insert, in execution order.
        '''
        for task in tasks:
            self._attach(task)
            task.finished.connect(self._onBlockingFinished)
            task.failed.connect(self._onBlockingFailed)
        self._queue.extendleft(reversed(tasks))

    # ------------------------------------------------------------------
    # Private slots

    def _attach(self, task: QTask) -> None:
        '''Give a task the manager and the resources that it works with.'''
        for name in self.RESOURCES:
            setattr(task, name, getattr(self, name))
        task.manager = self

    @QtCore.Slot()
    def step(self) -> None:
        '''Advance the tasks by one frame.

        Connect this to the signal that says that a frame has been shown,
        such as ``QHOTScreen.newFrame``.  Nothing happens while the
        manager is paused, or if a step is still going on: starting a
        recording runs the event loop, which delivers the next frame, and
        that frame would start the same task again.
        '''
        if self._paused or self._stepping:
            return
        self._stepping = True
        try:
            if self._current is not None:
                if not self._currentStepped:
                    self._currentStepped = True
                    self.changed.emit()   # from the queue to the active task
                self._current._step()
            for task in list(self._background):
                task._step()
        finally:
            self._stepping = False

    @QtCore.Slot()
    def _onBlockingFinished(self) -> None:
        task = cast(QTask, self.sender())
        if self._current is task:
            logger.debug(f'Blocking task {type(task).__name__} finished')
            self._activateNext(previous=task)

    @QtCore.Slot(str)
    def _onBlockingFailed(self, reason: str) -> None:
        task = self.sender()
        self._queue.clear()
        failed = self._current is task
        if failed:
            logger.error(f'Blocking task {type(task).__name__} '
                         f'failed ({reason}); clearing pending tasks')
            self._current = None
            self._currentStepped = False
        self.changed.emit()
        if failed:
            self.failed.emit(f'{type(task).__name__} failed: {reason}')

    @QtCore.Slot()
    def _onBackgroundFinished(self) -> None:
        task = cast(QTask, self.sender())
        logger.debug(f'Background task {type(task).__name__} finished')
        if task in self._background:
            self._background.remove(task)
        self.changed.emit()

    @QtCore.Slot(str)
    def _onBackgroundFailed(self, reason: str) -> None:
        task = cast(QTask, self.sender())
        failed = task in self._background
        if failed:
            logger.error(f'Background task {type(task).__name__} '
                         f'failed: {reason}')
            self._background.remove(task)
        self.changed.emit()
        if failed:
            self.failed.emit(f'{type(task).__name__} failed: {reason}')

    # ------------------------------------------------------------------
    # Private helpers

    def _stop(self, reason: str) -> None:
        '''Abort the running tasks for *reason*, and rewind the schedule.'''
        self._abortActiveAndBackground(reason)
        self._resetToStart()
        self.changed.emit()

    def _abortActiveAndBackground(self, reason: str) -> None:
        '''Abort the active and all background tasks.

        The manager lets go of the tasks first, so that the slots that
        hear of a failure (synchronously, inside ``abort()``) do not take
        this for a task that failed by itself.
        '''
        current, self._current = self._current, None
        background, self._background = self._background, []
        self._queue.clear()
        self._currentStepped = False
        if current is not None:
            current.abort(reason)
        for task in background:
            task.abort(reason)

    def _resetToStart(self) -> None:
        '''Reset every scheduled task to PENDING and activate the first.

        Repopulates ``_queue`` from ``_schedule``, pops and starts the
        first task, and sets ``_paused = True`` so execution waits for
        an explicit resume.
        '''
        for task in self._schedule:
            task.reset()
            self._queue.append(task)
        if self._queue:
            self._current = self._queue.popleft()
            self._currentStepped = False
            self._current._start()
        self._paused = True

    def _activateNext(self,
                      previous: QTask | None = None) -> None:
        '''Start the next blocking task, handing it the one that finished.

        When none is left, a schedule that ran to its end is reset and
        paused, ready to run again.
        '''
        if self._queue:
            self._current = self._queue.popleft()
            self._currentStepped = False
            self._current._start(previous)
            logger.debug(f'Activating {type(self._current).__name__}')
        else:
            self._current = None
            self._currentStepped = False
            if self._schedule:
                # All tasks completed — reset to start for next run
                self._resetToStart()
                logger.debug('Schedule complete; reset and paused')
        self.changed.emit()

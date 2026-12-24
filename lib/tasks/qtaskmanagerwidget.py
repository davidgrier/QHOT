from __future__ import annotations

import logging
from typing import Any, cast

from qtpy import QtCore, QtGui, QtWidgets

from QHOT.lib.tasks.qtask import QTask
from QHOT.lib.tasks.qtaskmanager import QTaskManager
from QHOT.lib.tasks.qtasktree import QTaskTree


logger = logging.getLogger(__name__)

__all__ = ['QTaskManagerWidget']

_ROLE = QtCore.Qt.ItemDataRole.UserRole


def _taskAt(widget: QtWidgets.QListWidget, row: int) -> QTask:
    '''Return the task of the item at *row*: every item of a queue has one.'''
    return cast(QtWidgets.QListWidgetItem, widget.item(row)).data(_ROLE)


def _dropPoint(event: QtGui.QDropEvent) -> QtCore.QPoint:
    '''Return where *event* happened: Qt6 has ``position()``, Qt5 ``pos()``.'''
    if hasattr(event, 'position'):
        return event.position().toPoint()
    return cast(Any, event).pos()


class _DraggableQueueList(QtWidgets.QListWidget):
    '''QListWidget that allows PENDING tasks to be reordered by dragging.

    Drops above the first PENDING item are rejected so that completed
    and running tasks stay anchored at the top of the list.
    '''

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.setDragDropMode(
            QtWidgets.QAbstractItemView.DragDropMode.InternalMove)
        self.setDefaultDropAction(QtCore.Qt.DropAction.MoveAction)

    def dropEvent(self, event: QtGui.QDropEvent) -> None:
        index = self.indexAt(_dropPoint(event))
        if not index.isValid():
            insert_row = self.count()
        elif (self.dropIndicatorPosition() ==
              QtWidgets.QAbstractItemView.DropIndicatorPosition.BelowItem):
            insert_row = index.row() + 1
        else:  # AboveItem or OnItem
            insert_row = index.row()
        if not self._canDropAt(insert_row):
            event.ignore()
            return
        super().dropEvent(event)

    def _canDropAt(self, insert_row: int) -> bool:
        '''Return True if *insert_row* is within the PENDING section.

        Drops above the first PENDING item are rejected so that completed
        and running tasks stay anchored at the top of the list.  Extracted
        as a pure-Python method so it can be tested without Qt event objects.
        '''
        first_pending = next(
            (i for i in range(self.count())
             if _taskAt(self, i).state is QTask.State.PENDING),
            self.count())
        return insert_row >= first_pending


class QTaskManagerWidget(QtWidgets.QWidget):

    '''Widget for monitoring and controlling a QTaskManager.

    Displays all scheduled blocking tasks in a single queue list.
    The active task is shown in bold; completed tasks are grayed;
    failed tasks are shown in red.  Background tasks appear in a
    separate list.  Clicking any task item shows its editable
    parameters in a ParameterTree below; changes are written back to
    the task immediately.  Provides Pause/Resume, Stop, and Clear
    controls.  Emits ``status`` with a human-readable description of
    the manager state on every refresh.

    The widget requires no arguments at construction time.  Connect
    it to a manager via the ``manager`` property after construction::

        widget = QTaskManagerWidget()
        widget.manager = some_manager

    Parameters
    ----------
    *args, **kwargs
        Forwarded to ``QWidget``.

    Attributes
    ----------
    manager : QTaskManager or None
        The connected task manager.  Setting this property connects
        the widget to ``manager.changed`` and refreshes the display.

    Signals
    -------
    status(str)
        Emitted on every state change with a short description
        suitable for display in a status bar.
    '''

    #: Emitted on every state change with a short description for a status
    #: bar.
    status = QtCore.Signal(str)

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self._manager: QTaskManager | None = None
        self._selectedTask = None
        self._taskTree: QTaskTree | None = None
        self._setupUi()

    def _setupUi(self) -> None:
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(6)

        # Blocking queue (all scheduled tasks; active shown bold)
        queueGroup = QtWidgets.QGroupBox('Queue')
        queueLayout = QtWidgets.QVBoxLayout(queueGroup)
        self._queueList = _DraggableQueueList()
        self._queueList.setSelectionMode(
            QtWidgets.QAbstractItemView.SelectionMode.SingleSelection)
        self._queueList.setMaximumHeight(120)
        self._queueList.setContextMenuPolicy(
            QtCore.Qt.ContextMenuPolicy.CustomContextMenu)
        queueLayout.addWidget(self._queueList)
        layout.addWidget(queueGroup)

        # Background tasks
        bgGroup = QtWidgets.QGroupBox('Background')
        bgLayout = QtWidgets.QVBoxLayout(bgGroup)
        self._bgList = QtWidgets.QListWidget()
        self._bgList.setSelectionMode(
            QtWidgets.QAbstractItemView.SelectionMode.SingleSelection)
        self._bgList.setMaximumHeight(80)
        bgLayout.addWidget(self._bgList)
        layout.addWidget(bgGroup)

        # Parameter tree (populated on task selection)
        paramsGroup = QtWidgets.QGroupBox('Parameters')
        self._paramsLayout = QtWidgets.QVBoxLayout(paramsGroup)
        layout.addWidget(paramsGroup)

        # Controls
        controlLayout = QtWidgets.QHBoxLayout()
        self._playButton = QtWidgets.QPushButton('Play')
        self._playButton.setEnabled(False)
        self._stopButton = QtWidgets.QPushButton('Stop')
        self._stopButton.setEnabled(False)
        self._clearButton = QtWidgets.QPushButton('Clear')
        self._clearButton.setEnabled(False)
        controlLayout.addWidget(self._playButton)
        controlLayout.addWidget(self._stopButton)
        controlLayout.addWidget(self._clearButton)
        controlLayout.addStretch()
        layout.addLayout(controlLayout)

        self._playButton.clicked.connect(self._onPlayClicked)
        self._stopButton.clicked.connect(self._onStopClicked)
        self._clearButton.clicked.connect(self._onClearClicked)
        self._queueList.itemClicked.connect(self._onTaskItemClicked)
        self._bgList.itemClicked.connect(self._onTaskItemClicked)
        model = cast(QtCore.QAbstractItemModel, self._queueList.model())
        model.rowsMoved.connect(self._onRowsMoved)
        self._queueList.customContextMenuRequested.connect(
            self._onQueueContextMenu)
        for key in (QtCore.Qt.Key.Key_Delete, QtCore.Qt.Key.Key_Backspace):
            QtGui.QShortcut(QtGui.QKeySequence(key), self._queueList
                            ).activated.connect(self._onDeletePressed)

    # ------------------------------------------------------------------
    # manager property

    @property
    def manager(self) -> QTaskManager | None:
        '''The connected task manager, or ``None``.'''
        return self._manager

    @manager.setter
    def manager(self, manager: QTaskManager | None) -> None:
        if manager is self._manager:
            return
        if self._manager is not None:
            self._manager.changed.disconnect(self._refresh)
        self._manager = manager
        if manager is not None:
            manager.changed.connect(self._refresh)
        self._refresh()

    # ------------------------------------------------------------------
    # Private helpers

    @staticmethod
    def _taskItem(task: QTask) -> QtWidgets.QListWidgetItem:
        '''Create a list item styled according to the task's state.'''
        item = QtWidgets.QListWidgetItem(type(task).__name__)
        item.setData(_ROLE, task)
        # Strip drag flag; only PENDING items get it back below
        item.setFlags(
            item.flags() & ~QtCore.Qt.ItemFlag.ItemIsDragEnabled)
        state = task.state
        if state is QTask.State.RUNNING:
            font = item.font()
            font.setBold(True)
            item.setFont(font)
            item.setBackground(QtGui.QBrush(
                QtGui.QColor('#e8d5f5')))  # light tint of NYU violet #57068c
        elif state is QTask.State.COMPLETED:
            item.setForeground(QtGui.QBrush(
                QtGui.QColor(128, 128, 128)))
        elif state is QTask.State.FAILED:
            item.setForeground(QtGui.QBrush(
                QtGui.QColor(192, 0, 0)))
        else:  # PENDING — allow the user to drag this item
            item.setFlags(
                item.flags() | QtCore.Qt.ItemFlag.ItemIsDragEnabled)
        return item

    def _reselectTask(self) -> None:
        '''Re-highlight the previously selected task after a refresh.

        If the task is no longer present, removes the parameter tree.
        '''
        if self._selectedTask is None:
            return
        for lst in (self._queueList, self._bgList):
            for i in range(lst.count()):
                if _taskAt(lst, i) is self._selectedTask:
                    lst.setCurrentItem(lst.item(i))
                    return
        # Task is gone — remove tree
        self._selectedTask = None
        self._removeTaskTree()

    # ------------------------------------------------------------------
    # Slots

    @QtCore.Slot()
    def _onPlayClicked(self) -> None:
        '''Run the queue, if its tasks can do their work, or pause it.'''
        manager = self._manager
        if manager is None:
            return
        problem = manager.problem() if manager.paused else None
        if problem is None:
            manager.pause(not manager.paused)
        else:
            self._showProblem(*problem)

    def _showProblem(self, task: QTask, reason: str) -> None:
        '''Show the task that keeps the queue from running, and say why.'''
        for row in range(self._queueList.count()):
            if _taskAt(self._queueList, row) is task:
                item = cast(QtWidgets.QListWidgetItem,
                            self._queueList.item(row))
                self._queueList.setCurrentItem(item)
                self._onTaskItemClicked(item)
        QtWidgets.QMessageBox.warning(
            self,
            'The queue cannot run',
            f'{type(task).__name__}: {reason}')

    @QtCore.Slot(str)
    def _onRefused(self, reason: str) -> None:
        '''Say why a value that the user entered was not taken.'''
        QtWidgets.QMessageBox.warning(self, 'Not a valid parameter', reason)

    @QtCore.Slot()
    def _onStopClicked(self) -> None:
        if self._manager is not None:
            self._manager.stop()

    @QtCore.Slot()
    def _onClearClicked(self) -> None:
        if self._manager is not None:
            self._manager.clear()

    def _removeTaskTree(self) -> None:
        '''Detach and discard the current QTaskTree, if any.'''
        if self._taskTree is not None:
            self._taskTree.setParent(None)
            self._taskTree = None

    @QtCore.Slot(QtWidgets.QListWidgetItem)
    def _onTaskItemClicked(self, item: QtWidgets.QListWidgetItem) -> None:
        '''Show the clicked task's parameters in a fresh QTaskTree.'''
        task = item.data(_ROLE)
        self._selectedTask = task
        self._removeTaskTree()
        if task is not None and type(task).parameters:
            self._taskTree = QTaskTree(task)
            self._taskTree.setMinimumHeight(80)
            self._taskTree.refused.connect(self._onRefused)
            self._paramsLayout.addWidget(self._taskTree)

    @QtCore.Slot(QtCore.QPoint)
    def _onQueueContextMenu(self, pos: QtCore.QPoint) -> None:
        '''Show a context menu for the queue item at *pos*.'''
        if self._manager is None:
            return
        item = self._queueList.itemAt(pos)
        if item is None:
            return
        task = item.data(_ROLE)
        menu = QtWidgets.QMenu(self)
        remove_action = cast(QtGui.QAction, menu.addAction('Remove'))
        remove_action.setEnabled(task is not self._manager.activeRaw)
        chosen = menu.exec(self._queueList.mapToGlobal(pos))
        if chosen is remove_action:
            self._manager.remove(task)

    @QtCore.Slot()
    def _onDeletePressed(self) -> None:
        '''Remove the currently selected queue item (Delete / Backspace).'''
        if self._manager is None:
            return
        items = self._queueList.selectedItems()
        if not items:
            return
        task = items[0].data(_ROLE)
        self._manager.remove(task)

    @QtCore.Slot(QtCore.QModelIndex, int, int, QtCore.QModelIndex, int)
    def _onRowsMoved(self,
                     parent: QtCore.QModelIndex,
                     start: int,
                     end: int,
                     destination: QtCore.QModelIndex,
                     row: int) -> None:
        '''Forward a drag-reorder to the task manager.'''
        if self._manager is None:
            return
        tasks = [_taskAt(self._queueList, i)
                 for i in range(self._queueList.count())]
        self._manager.reorder(tasks)

    @QtCore.Slot()
    def _refresh(self) -> None:
        '''Repopulate all display elements from the manager state.'''
        manager = self._manager
        has_schedule = manager is not None and bool(manager.scheduled)
        # after a failure there is nothing to play until Stop rewinds
        self._playButton.setEnabled(manager is not None and bool(
            manager.activeRaw or manager.background))
        self._stopButton.setEnabled(has_schedule)
        self._clearButton.setEnabled(manager is not None)

        if manager is None:
            self.status.emit('Task manager: not connected')
            self._queueList.clear()
            self._bgList.clear()
            self._selectedTask = None
            self._removeTaskTree()
            return

        # Status signal and play-button label
        if manager.paused:
            self.status.emit('Task manager: Paused')
            self._playButton.setText('Play')
        elif (manager.active is not None
              or manager.background):
            self.status.emit('Task manager: Running')
            self._playButton.setText('Pause')
        elif manager.queued:
            self.status.emit('Task manager: Ready')
            self._playButton.setText('Play')
        else:
            self.status.emit('Task manager: Idle')
            self._playButton.setText('Play')

        # Blocking queue: all scheduled tasks with state-based styling
        self._queueList.clear()
        for task in manager.scheduled:
            self._queueList.addItem(self._taskItem(task))

        # Background tasks
        self._bgList.clear()
        for task in manager.background:
            self._bgList.addItem(self._taskItem(task))

        self._reselectTask()

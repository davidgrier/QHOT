from qtpy import QtCore, QtWidgets
from pyqtgraph.parametertree import (
    Parameter,
    ParameterTree,
    registerParameterType,
)
from pyqtgraph.parametertree.parameterTypes import StrParameterItem


from QHOT.lib.tasks.qtask import QTask


__all__ = ['QTaskTree']


class FileNameItem(StrParameterItem):

    '''The name of a file, which says what an empty name means.'''

    def makeWidget(self) -> QtWidgets.QLineEdit:
        '''Return the editor, which shows the placeholder while empty.'''
        widget = super().makeWidget()
        widget.setPlaceholderText(self.param.opts.get('placeholder', ''))
        return widget

    def updateDisplayLabel(self, value=None) -> None:
        '''Show the name, or the placeholder, grayed, if it is empty.'''
        super().updateDisplayLabel(value)
        empty = not self.displayLabel.text()
        if empty:
            self.displayLabel.setText(self.param.opts.get('placeholder', ''))
        self.displayLabel.setEnabled(not empty)


class QFileNameParameter(Parameter):

    '''A parameter that is the name of a file, or empty.'''

    itemClass = FileNameItem  # pyright: ignore[reportAssignmentType]


registerParameterType('filename', QFileNameParameter, override=True)


class QTaskTree(ParameterTree):

    '''ParameterTree widget for editing a QTask's parameters.

    Builds a ``Parameter`` group from the task's ``parameters`` spec,
    initializes values from the current task instance attributes, and
    writes every user edit back to the task via ``setattr``.

    Intended to be created on demand when the user selects a task in
    ``QTaskManagerWidget`` and destroyed when the task is deselected or
    removed from the queue.

    Parameters
    ----------
    task : QTask
        The task whose parameters are displayed and edited.
    *args, **kwargs
        Forwarded to ``ParameterTree``.

    Attributes
    ----------
    task : QTask
        The task being displayed (read-only).

    Signals
    -------
    refused : Signal(str)
        Emitted with the reason when a value that the user entered cannot
        be used.  The task keeps the value that it had, and the tree shows
        it again.
    '''

    #: Emitted with the reason when a value cannot be used.
    refused = QtCore.Signal(str)

    def __init__(self, task: QTask, *args, **kwargs) -> None:
        kwargs.setdefault('showHeader', False)
        super().__init__(*args, **kwargs)
        self._task = task
        self._ignoreSync = False
        self._params = self._buildParams()
        self.setParameters(self._params, showTop=True)
        self._params.sigTreeStateChanged.connect(self._sync)

    @property
    def task(self) -> QTask:
        '''The task being displayed.'''
        return self._task

    def _buildParams(self) -> Parameter:
        '''Build a Parameter group initialized from task instance attrs.'''
        specs = []
        for spec in type(self._task).parameters:
            s = dict(spec)
            s['value'] = getattr(self._task, s['name'], s.get('value'))
            s.setdefault('default', s['value'])
            specs.append(s)
        return Parameter.create(
            name=type(self._task).__name__, type='group', children=specs)

    @QtCore.Slot(object, object)
    def _sync(self, _param, changes) -> None:
        '''Write parameter changes back to the task instance.'''
        if self._ignoreSync:
            return
        for param, change, value in changes:
            if change == 'value':
                self._set(param, value)

    def _set(self, param: Parameter, value: object) -> None:
        '''Give the task a value, or refuse it and show the old one.'''
        name = param.name()
        check = param.opts.get('check')
        if check is not None:
            try:
                check(value)
            except ValueError as error:
                self._ignoreSync = True
                try:
                    param.setValue(getattr(self._task, name))
                finally:
                    self._ignoreSync = False
                self.refused.emit(f'{name}: {error}')
                return
        setattr(self._task, name, value)

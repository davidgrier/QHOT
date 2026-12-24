'''The panel that shows the properties of the traps and edits them.'''
import contextlib
import functools
import logging
from collections.abc import Mapping
from typing import cast

from qtpy import QtCore, QtGui, QtWidgets

from QHOT.lib.traps.qtrap import QTrap
from QHOT.lib.traps.qtrapgroup import QTrapGroup


logger = logging.getLogger(__name__)

#: The columns of the panel that have a heading, by property.
COLUMNS = {'x': 'x', 'y': 'y', 'z': 'z', 'amplitude': 'A', 'phase': 'ϕ'}


class QTrapPropertyEdit(QtWidgets.QLineEdit):

    '''Single-property editor for one numeric trap attribute.

    Displays a right-aligned, fixed-width line edit with a double
    validator.  Emits ``propertyChanged(name, value)`` when the user
    commits a new value with Return or focus-loss.  Numbers are shown and
    read as the locale of the user writes them (``12.5`` or ``12,5``),
    without separators between the thousands.

    Parameters
    ----------
    name : str
        Name of the trap property this editor controls.
    value : float
        Initial value to display.
    decimals : int
        Number of decimal places for display and validation. Default: 2.
    '''

    #: Emitted with (name, value) when a trap property is edited.
    propertyChanged = QtCore.Signal(str, float)

    _field_width: int | None = None

    @classmethod
    def fieldWidth(cls) -> int:
        '''Return the pixel width needed to display a typical value.

        The width of the text of a typical value, ``12345.6``, and what the
        style puts around the text of a line edit: its frame, and the
        margin inside it.  Without them the digits at the left of the field
        are clipped.  Computed from the application font and style, and
        cached per concrete class (not shared across subclasses).
        '''
        width = cls.__dict__.get('_field_width')
        if width is None:
            edit = QtWidgets.QLineEdit()
            style = cast(QtWidgets.QStyle, edit.style())
            option = QtWidgets.QStyleOptionFrame()
            option.initFrom(edit)
            option.lineWidth = style.pixelMetric(
                QtWidgets.QStyle.PixelMetric.PM_DefaultFrameWidth,
                option,
                edit)
            metrics = edit.fontMetrics()
            margin = 4      # inside the frame, as QLineEdit makes it
            text = QtCore.QSize(
                metrics.horizontalAdvance('12345.6') + margin,
                metrics.height())
            width = style.sizeFromContents(
                QtWidgets.QStyle.ContentsType.CT_LineEdit,
                option,
                text,
                edit).width()
            cls._field_width = width
        return width

    def __init__(self,
                 name: str,
                 value: float,
                 *args,
                 decimals: int = 2,
                 **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.name = name
        self.decimals = decimals
        self._value: float = 0.
        self._setupUi()
        self._connectSignals()
        self.value = value

    def _setupUi(self) -> None:
        '''Configure alignment, width, length, and numeric validator.'''
        self.setAlignment(QtCore.Qt.AlignmentFlag.AlignRight)
        self.setFixedWidth(self.fieldWidth())
        # sign (1) + up to 5 integer digits + optional '.' + decimal places
        max_len = 1 + 5 + (1 + self.decimals if self.decimals > 0 else 0)
        self.setMaxLength(max_len)
        v = QtGui.QDoubleValidator()
        locale = self.locale()
        option = QtCore.QLocale.NumberOption
        locale.setNumberOptions(option.OmitGroupSeparator
                                | option.RejectGroupSeparator)
        self.setLocale(locale)
        v.setLocale(locale)
        v.setDecimals(self.decimals)
        v.setNotation(QtGui.QDoubleValidator.Notation.StandardNotation)
        self.setValidator(v)

    def _connectSignals(self) -> None:
        '''Commit value on Return or focus-loss.'''
        self.editingFinished.connect(self.updateValue)

    def format(self, value: float) -> str:
        '''Format a float with the configured decimal places.'''
        return self.locale().toString(float(value), 'f', self.decimals)

    @QtCore.Slot()
    def updateValue(self) -> None:
        '''Read the current text, update the stored value, and emit signal.

        No-op if the text is what the field shows for the stored value: a
        field is left, by a click or the Tab key, whether or not it was
        edited, and what it shows is rounded.
        '''
        if self.text() == self.format(self._value):
            return
        new_value, _ = self.locale().toDouble(self.text())
        if new_value == self._value:
            return
        self.value = new_value
        logger.debug(f'Changing {self.name}: {self.value}')
        self.propertyChanged.emit(self.name, self.value)

    @property
    def value(self) -> float:
        '''Current numeric value displayed in the editor.'''
        return self._value

    @value.setter
    def value(self, value: float) -> None:
        self.setText(self.format(value))
        self._value = value


class QTrapPropertyWidget(QtWidgets.QWidget):

    '''Row of property editors for a single trap.

    Creates one ``QTrapPropertyEdit`` per registered property.  An edit
    is not made here but announced, as ``edited(trap, name, value)``, so
    that whoever owns the traps can make it undoable.  Updates
    automatically when the trap emits ``changed``.  Call ``cleanup()``
    before deletion to disconnect from the trap's signals.

    Parameters
    ----------
    trap : QTrap
        The trap whose properties will be displayed and edited.
    '''

    #: Emitted with (trap, name, value) when the user edits a property.
    edited = QtCore.Signal(object, str, float)

    def __init__(self, trap: QTrap, *args, indent: int = 0, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self._trap = trap
        self._phase = trap.phase        # its own, when it was last shown
        #: The rows of the members, if the trap is a group.
        self.members: list[QTrapPropertyWidget] = []
        self._setupUi(trap, indent=indent)

    def _setupUi(self, trap: QTrap, indent: int = 0) -> None:
        '''Build the row of editors from registered properties.

        The properties that a trap has of its own follow the columns.  A
        group has no amplitude and no phase, so its own would be under the
        headings of those: they are beneath, under their names.
        '''
        layout = QtWidgets.QVBoxLayout()
        layout.setSpacing(0)
        layout.setContentsMargins(indent, 0, 0, 0)
        self.wid: dict[str, QTrapPropertyEdit] = {
            name: self._editor(trap, name) for name in trap.properties}
        own = [name for name in self.wid if name not in COLUMNS]
        beneath = own if not COLUMNS.keys() <= self.wid.keys() else []
        row = QtWidgets.QHBoxLayout()
        row.setSpacing(0)
        row.setAlignment(QtCore.Qt.AlignmentFlag.AlignLeft)
        for name, wid in self.wid.items():
            if name not in beneath:
                row.addWidget(wid)
        layout.addLayout(row)
        if beneath:
            grid = QtWidgets.QGridLayout()
            grid.setSpacing(0)
            grid.setColumnStretch(len(beneath), 1)
            center = QtCore.Qt.AlignmentFlag.AlignCenter    # any width
            for column, name in enumerate(beneath):
                grid.addWidget(QtWidgets.QLabel(name), 0, column, center)
                grid.addWidget(self.wid[name], 1, column, center)
            layout.addLayout(grid)
        self._updateSlot = functools.partial(self.updateValues, trap)
        trap.changed.connect(self._updateSlot)
        self.setLayout(layout)

    def _editor(self, trap: QTrap, name: str) -> QTrapPropertyEdit:
        '''Return the editor of a property.'''
        spec = trap.properties[name]
        wid = QTrapPropertyEdit(name,
                                getattr(trap, name),
                                decimals=spec['decimals'])
        wid.propertyChanged.connect(self._announce)
        wid.setStatusTip(trap.__class__.__name__ + ': ' + name)
        if spec['tooltip']:
            wid.setToolTip(name)
        return wid

    @QtCore.Slot(str, float)
    def _announce(self, name: str, value: float) -> None:
        '''Say that the user has edited a property of the trap.'''
        self.edited.emit(self._trap, name, value)

    def updateValues(self, trap: QTrap) -> None:
        '''Refresh all editors from the trap's current property values.

        The phase is left alone unless the trap's own has changed, because
        the field may show the one in the hologram (:meth:`showPhase`).
        '''
        for name in trap.properties:
            if name != 'phase' or trap.phase != self._phase:
                self.wid[name].value = getattr(trap, name)
        self._phase = trap.phase

    def showPhase(self, phase: float) -> None:
        '''Show a phase that is not the trap's own, unless the user is
        typing one.'''
        if not self.wid['phase'].isModified():
            self.wid['phase'].value = phase

    def updateMembers(self) -> None:
        '''Refresh the rows of the members of a group.

        Moving a group moves its members without a ``changed`` of their
        own, so the row of the group says what the rows of the members
        should show.
        '''
        for widget in self.members:
            widget.updateValues(widget._trap)

    def cleanup(self) -> None:
        '''Disconnect from ``changed`` signal before deleting trap.'''
        for slot in (self._updateSlot, self.updateMembers):
            with contextlib.suppress(TypeError, RuntimeError):
                self._trap.changed.disconnect(slot)


class QTrapWidget(QtWidgets.QFrame):

    '''Scrollable panel showing property editors for all active traps.

    Maintains a ``QTrapPropertyWidget`` row for each registered trap.
    Traps are added via ``registerTrap`` and removed via
    ``unregisterTrap``.  The panel does not change the traps: it emits
    ``edited`` when the user edits a property, and whoever owns the traps
    makes the change (``QTrapOverlay.editTrap``, which can be undone).
    '''

    #: Emitted with (trap, name, value) when the user edits a property.
    edited = QtCore.Signal(object, str, float)

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self._trapWidgets: dict[QTrap, QTrapPropertyWidget] = {}
        self._setupUi()

    def _setupUi(self) -> None:
        '''Build the scrollable frame with a column header row.'''
        self.setFrameShape(QtWidgets.QFrame.Shape.Box)
        inner = QtWidgets.QWidget()
        self._innerLayout = QtWidgets.QVBoxLayout()
        self._innerLayout.setSpacing(0)
        self._innerLayout.setContentsMargins(0, 0, 0, 0)
        self._innerLayout.setAlignment(QtCore.Qt.AlignmentFlag.AlignTop)
        inner.setLayout(self._innerLayout)
        scroll = QtWidgets.QScrollArea()
        policy = QtCore.Qt.ScrollBarPolicy
        scroll.setVerticalScrollBarPolicy(policy.ScrollBarAlwaysOn)
        scroll.setHorizontalScrollBarPolicy(policy.ScrollBarAsNeeded)
        scroll.setWidgetResizable(True)
        scroll.setWidget(inner)
        layout = QtWidgets.QVBoxLayout(self)
        layout.addWidget(scroll)
        self.setLayout(layout)
        self._innerLayout.addWidget(self._labelLine())

    def _labelLine(self) -> QtWidgets.QWidget:
        '''Build the column header row.'''
        widget = QtWidgets.QWidget()
        layout = QtWidgets.QHBoxLayout()
        layout.setAlignment(QtCore.Qt.AlignmentFlag.AlignLeft)
        layout.setSpacing(0)
        layout.setContentsMargins(0, 0, 0, 0)
        for name in COLUMNS.values():
            label = QtWidgets.QLabel(name)
            label.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
            label.setFixedWidth(QTrapPropertyEdit.fieldWidth())
            layout.addWidget(label)
        widget.setLayout(layout)
        return widget

    @QtCore.Slot(QTrap)
    def registerTrap(self, trap: QTrap) -> None:
        '''Add a property editor row for ``trap``.

        If ``trap`` is a ``QTrapGroup``, also adds an indented row for
        each leaf trap beneath the group header row.
        '''
        if trap in self._trapWidgets:
            logger.warning(f'Trap already registered: {trap}')
            return
        trapWidget = QTrapPropertyWidget(trap)
        trapWidget.edited.connect(self.edited)
        self._trapWidgets[trap] = trapWidget
        self._innerLayout.addWidget(trapWidget)
        if isinstance(trap, QTrapGroup):
            for leaf in trap.leaves():
                if leaf in self._trapWidgets:
                    logger.warning(f'Leaf already registered: {leaf}')
                    continue
                leafWidget = QTrapPropertyWidget(leaf, indent=20)
                leafWidget.edited.connect(self.edited)
                self._trapWidgets[leaf] = leafWidget
                self._innerLayout.addWidget(leafWidget)
            trapWidget.members = [self._trapWidgets[leaf]
                                  for leaf in trap.leaves()]
            trap.changed.connect(trapWidget.updateMembers)

    @QtCore.Slot(QTrap)
    def unregisterTrap(self, trap: QTrap) -> None:
        '''Remove and destroy the property editor row for ``trap``.

        If ``trap`` is a ``QTrapGroup``, also removes the indented leaf
        rows that were added by ``registerTrap``.
        '''
        if isinstance(trap, QTrapGroup):
            for leaf in trap.leaves():
                widget = self._trapWidgets.pop(leaf, None)
                if widget is not None:
                    widget.cleanup()
                    self._innerLayout.removeWidget(widget)
                    widget.deleteLater()
        try:
            widget = self._trapWidgets.pop(trap)
            widget.cleanup()
            self._innerLayout.removeWidget(widget)
            widget.deleteLater()
        except KeyError:
            logger.warning(f'Trap not registered: {trap}')

    def showPhases(self, phases: Mapping[QTrap, float]) -> None:
        '''Show these phases in place of those of the traps.

        This changes what the fields show, and not the traps.  The row of a
        trap shows the trap's own phase again when that changes.

        Parameters
        ----------
        phases : mapping of QTrap to float
            The phases [radians].  A trap that has no row is ignored.
        '''
        for trap, phase in phases.items():
            if trap in self._trapWidgets:
                self._trapWidgets[trap].showPhase(phase)

    def count(self) -> int:
        '''Return the number of rows currently in the layout.'''
        return self._innerLayout.count()

    @classmethod
    def example(cls) -> None:  # pragma: no cover
        '''Display a QTrapWidget demo with several traps.'''
        import pyqtgraph as pg

        pg.mkQApp('QTrapWidget Example')
        table = cls()
        table.edited.connect(
            lambda trap, name, value: trap.setTrapProperty(name, value))
        trapa = QTrap(phase=0.)
        trapb = QTrap(phase=0.)
        trapc = QTrap(phase=0.)
        table.registerTrap(trapa)
        table.registerTrap(trapb)
        table.show()
        trapa.r = (100, 100, 10)
        trapc.r = (50, 50, 5)
        table.unregisterTrap(trapb)
        trapb.deleteLater()
        table.registerTrap(trapc)
        pg.exec()


if __name__ == '__main__':  # pragma: no cover
    QTrapWidget.example()

'''The undoable operations on the traps of the overlay.'''
from __future__ import annotations

from typing import TYPE_CHECKING, Any

from qtpy import QtGui, QtWidgets

# Qt 6: QUndoCommand and QUndoStack live in QtGui.  Qt 5: in QtWidgets.
# qtpy is a chain of bindings that the checker cannot choose between, so it
# is told Qt 6.
if TYPE_CHECKING:
    from PyQt6.QtGui import QUndoCommand, QUndoStack
elif hasattr(QtGui, 'QUndoStack'):
    QUndoCommand = QtGui.QUndoCommand
    QUndoStack = QtGui.QUndoStack
else:
    QUndoCommand = QtWidgets.QUndoCommand
    QUndoStack = QtWidgets.QUndoStack

from QHOT.lib.traps.qtrap import QTrap
from QHOT.lib.traps.qtrapgroup import QTrapGroup
from QHOT.lib.traps.grouping import Structure, restructure, structure

if TYPE_CHECKING:
    from QHOT.lib.traps.qtrapoverlay import QTrapOverlay


__all__ = ('QUndoCommand QUndoStack '
           'AddTrapCommand RemoveTrapCommand '
           'MoveCommand RegroupCommand RotateCommand WheelCommand '
           'LockCommand PropertyCommand').split()

_WHEEL_ID = 0x0001_C0DE  # must fit in Qt's int32 range


class AddTrapCommand(QUndoCommand):

    '''Undoable command to add a QTweezer at a given position.

    Parameters
    ----------
    overlay : QTrapOverlay
        The overlay that owns the trap.
    x : float
        x-coordinate of the new trap [pixels].
    y : float
        y-coordinate of the new trap [pixels].
    parent : QUndoCommand or None
        Optional parent command.
    '''

    def __init__(self,
                 overlay: QTrapOverlay,
                 x: float,
                 y: float,
                 parent: QUndoCommand | None = None) -> None:
        super().__init__('Add trap', parent)
        # Not at the top: QHOT.traps imports this package, which imports
        # this module.
        from QHOT.traps.qtweezer import QTweezer
        self._overlay = overlay
        self._trap = QTweezer(r=(x, y, 0.))

    def redo(self) -> None:
        '''Add the trap to the overlay.'''
        self._overlay.addTrap(self._trap)

    def undo(self) -> None:
        '''Remove the trap from the overlay.'''
        self._overlay.removeTrap(self._trap)


class RemoveTrapCommand(QUndoCommand):

    '''Undoable command to remove a top-level trap or group.

    Parameters
    ----------
    overlay : QTrapOverlay
        The overlay that owns the trap.
    group : QTrap
        The top-level trap or group to remove.
    parent : QUndoCommand or None
        Optional parent command.
    '''

    def __init__(self,
                 overlay: QTrapOverlay,
                 group: QTrap,
                 parent: QUndoCommand | None = None) -> None:
        super().__init__('Remove trap', parent)
        self._overlay = overlay
        self._group = group

    def redo(self) -> None:
        '''Remove the trap from the overlay.'''
        self._overlay.removeTrap(self._group)

    def undo(self) -> None:
        '''Add the trap back to the overlay.'''
        self._overlay.addTrap(self._group)


class MoveCommand(QUndoCommand):

    '''Undoable command to move a trap group to a new position.

    The command is pre-executed: the group is already at its
    destination when the command is pushed.  The first call to
    ``redo()`` is a no-op.

    Parameters
    ----------
    group : QTrap
        The trap or group that was moved.
    origin : numpy array
        Position before the move (copy of ``group._r``).
    parent : QUndoCommand or None
        Optional parent command.
    '''

    def __init__(self,
                 group: QTrap,
                 origin,
                 parent: QUndoCommand | None = None) -> None:
        super().__init__('Move trap', parent)
        self._group = group
        self._origin = origin.copy()
        self._destination = group._r.copy()
        self._first = True

    def redo(self) -> None:
        '''Restore the group to its destination (no-op on first call).'''
        if self._first:
            self._first = False
            return
        self._group.r = self._destination

    def undo(self) -> None:
        '''Restore the group to its origin.'''
        self._group.r = self._origin


class RegroupCommand(QUndoCommand):

    '''Undoable command to gather traps into a group, or to break one.

    The command is pre-executed: the traps are already regrouped when the
    command is pushed.  The first call to ``redo()`` is a no-op.

    The same groups come back, not copies, so that the commands before
    and after this one on the stack still find the traps that they act on.

    Parameters
    ----------
    overlay : QTrapOverlay
        The overlay that owns the traps.
    text : str
        What was done, as the Edit menu says it.
    before : list[Structure]
        How the traps were grouped, as returned by
        :func:`~QHOT.lib.traps.grouping.structure`.
    parent : QUndoCommand or None
        Optional parent command.
    '''

    def __init__(self,
                 overlay: QTrapOverlay,
                 text: str,
                 before: list[Structure],
                 parent: QUndoCommand | None = None) -> None:
        super().__init__(text, parent)
        self._overlay = overlay
        after = structure(overlay)
        # only what changed: other traps may come and go in the meantime
        self._before = [item for item in before if item not in after]
        self._after = [item for item in after if item not in before]
        self._first = True

    def redo(self) -> None:
        '''Regroup the traps again (no-op on first call).'''
        if self._first:
            self._first = False
            return
        restructure(self._overlay, self._before, self._after)

    def undo(self) -> None:
        '''Group the traps as they were.'''
        restructure(self._overlay, self._after, self._before)


class RotateCommand(QUndoCommand):

    '''Undoable command to rotate a trap group.

    The command is pre-executed: the group is already at its
    post-rotation positions when the command is pushed.  The first
    call to ``redo()`` is a no-op.

    Parameters
    ----------
    group : QTrapGroup
        The group that was rotated.
    snapshot_before : dict
        Position snapshot taken before the rotation gesture began,
        as returned by ``QTrapGroup.snapshot()``.
    parent : QUndoCommand or None
        Optional parent command.
    '''

    def __init__(self,
                 group: QTrapGroup,
                 snapshot_before: dict,
                 parent: QUndoCommand | None = None) -> None:
        super().__init__('Rotate group', parent)
        self._group = group
        self._before = snapshot_before
        self._after = group.snapshot()
        self._first = True

    def redo(self) -> None:
        '''Restore the group to its post-rotation positions
        (no-op on first call).'''
        if self._first:
            self._first = False
            return
        self._group.rotate(0., self._after)

    def undo(self) -> None:
        '''Restore the group to its pre-rotation positions.'''
        self._group.rotate(0., self._before)


class WheelCommand(QUndoCommand):

    '''Undoable command to scroll a trap group along z.

    Consecutive wheel commands on the same group are merged so that
    a single undo reverses the entire scroll sequence.

    The command is pre-executed: the z-offset has already been applied
    when the command is pushed.  The first call to ``redo()`` is a
    no-op.

    Parameters
    ----------
    group : QTrap
        The trap or group that was scrolled.
    dz : float
        z increment that was applied (positive = away from objective).
    parent : QUndoCommand or None
        Optional parent command.
    '''

    def __init__(self,
                 group: QTrap,
                 dz: float,
                 parent: QUndoCommand | None = None) -> None:
        super().__init__('Scroll trap z', parent)
        self._group = group
        self._dz = dz
        self._first = True

    def id(self) -> int:
        '''Return a stable integer ID to enable merging.'''
        return _WHEEL_ID

    def mergeWith(self, other: QUndoCommand) -> bool:
        '''Merge a subsequent scroll on the same group into this command.

        Parameters
        ----------
        other : QUndoCommand
            The command to merge.

        Returns
        -------
        bool
            ``True`` if ``other`` was merged, ``False`` otherwise.
        '''
        if not isinstance(other, WheelCommand):
            return False
        if other._group is not self._group:
            return False
        self._dz += other._dz
        return True

    def redo(self) -> None:
        '''Scroll z forward by ``dz`` (no-op on first call).'''
        if self._first:
            self._first = False
            return
        new_r = self._group._r.copy()
        new_r[2] += self._dz
        self._group.r = new_r

    def undo(self) -> None:
        '''Scroll z back by ``dz``.'''
        new_r = self._group._r.copy()
        new_r[2] -= self._dz
        self._group.r = new_r


class LockCommand(QUndoCommand):

    '''Undoable command to toggle the locked state of a trap or group.

    Locking prevents a trap from being moved, scrolled, or rotated via
    mouse gestures.  The same command toggles back (undo = redo = toggle).

    Parameters
    ----------
    overlay : QTrapOverlay
        The overlay that owns the trap.
    group : QTrap
        The top-level trap or group whose locked state will be toggled.
    parent : QUndoCommand or None
        Optional parent command.
    '''

    def __init__(self,
                 overlay: QTrapOverlay,
                 group: QTrap,
                 parent: QUndoCommand | None = None) -> None:
        text = 'Unlock trap' if group.locked else 'Lock trap'
        super().__init__(text, parent)
        self._overlay = overlay
        self._group = group

    def redo(self) -> None:
        '''Toggle the locked state.'''
        self._toggle()

    def undo(self) -> None:
        '''Toggle the locked state back.'''
        self._toggle()

    def _toggle(self) -> None:
        self._group.locked = not self._group.locked
        self._overlay.rest(self._group)


class PropertyCommand(QUndoCommand):

    '''Undoable command to set a registered property of a trap.

    This is what an edit in the trap panel is.  The command is not
    pre-executed: pushing it sets the property.

    An array that is reshaped (``nx``, ``separation``) makes its traps
    again, and may lose its mask.  The command keeps both: undo puts back
    the mask and the same traps, with the places, amplitudes and phases
    that they had, and the commands before this one still find them.

    Parameters
    ----------
    trap : QTrap
        The trap or group that is edited.
    name : str
        Name of the registered property.
    value : float
        The new value.
    parent : QUndoCommand or None
        Optional parent command.
    '''

    def __init__(self,
                 trap: QTrap,
                 name: str,
                 value: float,
                 parent: QUndoCommand | None = None) -> None:
        super().__init__(f'Edit {name}', parent)
        self._trap = trap
        self._name = name
        self._before = getattr(trap, name)
        self._after = value
        self._mask = getattr(trap, 'mask', None)
        self._members = list(trap)
        self._remade: list[QTrap] | None = None     # by the first redo
        self._center = trap.r

    def redo(self) -> None:
        '''Set the property to the new value.'''
        self._trap.setTrapProperty(self._name, self._after)
        if self._remade is None:
            self._remade = list(self._trap)
        self._putBack(self._remade)

    def undo(self) -> None:
        '''Set the property back, and the mask and traps of an array.'''
        self._trap.setTrapProperty(self._name, self._before)
        trap: Any = self._trap      # an array has a mask, a trap has not
        if self._mask is not None and trap.mask is not self._mask:
            trap.mask = self._mask
        self._putBack(self._members)

    def _putBack(self, members: list[QTrap]) -> None:
        '''Give an array these traps, unless it has them.

        They were taken out when the array was at ``_center``, and go
        where it is now: a task may have moved it since.
        '''
        trap: Any = self._trap
        if list(trap) != members:
            trap.reshaping.emit()
            for member in list(trap):
                trap.removeTrap(member)
            for member in members:
                member.r = member.r + trap.r - self._center
            trap.addTrap(members)
            trap.reshaped.emit()
        self._center = trap.r

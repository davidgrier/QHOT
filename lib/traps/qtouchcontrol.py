'''Traps that are moved with the fingers, on the page of a web screen.'''
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from itertools import count
from typing import Any

import numpy as np
from qtpy import QtCore

from QHOT.lib.traps.commands import (MoveCommand, RegroupCommand,
                                     RemoveTrapCommand)
from QHOT.lib.traps.grouping import break_group, group_within, structure
from QHOT.lib.traps.qtrap import QTrap
from QHOT.lib.traps.qtrapoverlay import QTrapOverlay


__all__ = ['QTouchControl']


@dataclass
class Hold:

    '''A trap or group that a finger moves.

    Attributes
    ----------
    group : QTrap
        The top-level trap or group.
    origin : numpy.ndarray
        Where it was when the finger took it.
    grip : numpy.ndarray
        From the center of the group to the finger [pixels].
    target : numpy.ndarray
        Where the finger wants it.
    finger : int or None
        The finger, or ``None`` when it has let go and the group is still on
        its way.
    '''

    group: QTrap
    origin: np.ndarray
    grip: np.ndarray
    target: np.ndarray
    finger: int | None


class QTouchControl(QtCore.QObject):

    '''Lets a tablet add, move, group and remove the traps of an overlay.

    The traps are the marks of a web screen, and the touches that come back
    from the page move them.  A trap does not jump to the finger: it follows
    in short steps, no faster than ``speed``, because a trap that is moved
    faster than the fluid lets the particle follow loses it, and because
    the network delivers the touches in bursts.  When the finger lifts, the
    trap goes on to where it was let go.  Fingers can move several traps at
    once.

    A finger that begins beside the traps draws a box, which groups the traps
    in it, and one that rests on a trap of a group takes it out, as the
    gestures of the mouse do.

    The finger can put traps only in the image, and cannot move, group or
    remove one that is locked.  The mouse comes first: a finger loses the trap
    that the operator takes.  Whatever a finger does goes on the undo stack.

    Parameters
    ----------
    web : QWebScreen
        The web screen, with ``touch``.
    overlay : QTrapOverlay
        The traps.
    size : callable
        Returns the width and height of the image [pixels].
    parent : QObject, optional
        Its owner.

    Attributes
    ----------
    speed : float
        The fastest that a finger moves a trap [pixels per second].
        Default: 500, which keeps up with a hand.
    '''

    #: Time between steps of the traps that move [ms]: a hologram for each.
    INTERVAL = 15
    #: Time between looks at the marks [ms]; only changes are sent.
    MARKS = 40

    def __init__(self,
                 web: Any,
                 overlay: QTrapOverlay,
                 size: Callable[[], tuple[float, float]],
                 parent: QtCore.QObject | None = None) -> None:
        super().__init__(parent)
        self.speed = 500.
        self._web = web
        self._overlay = overlay
        self._size = size
        self._holds: list[Hold] = []
        self._corners: dict[int, np.ndarray] = {}   # of boxes, by finger
        self._ids: dict[QTrap, int] = {}        # what the page calls a trap
        self._count = count(1)
        self._clock = QtCore.QElapsedTimer()
        self._steps = QtCore.QTimer(self)
        self._steps.setInterval(self.INTERVAL)
        self._steps.setTimerType(QtCore.Qt.TimerType.PreciseTimer)
        self._steps.timeout.connect(self._step)
        self._looks = QtCore.QTimer(self)
        self._looks.setInterval(self.MARKS)
        self._looks.timeout.connect(self._sendMarks)
        web.touched.connect(self._onTouch)
        overlay.trapRemoved.connect(self._forget)

    def start(self) -> None:
        '''Show the traps on the page, and keep them up to date.'''
        self._looks.start()

    def stop(self) -> None:
        '''Leave the traps where they are.'''
        self._looks.stop()
        self._release()

    # ------------------------------------------------------------------
    # The marks

    def marks(self) -> list[dict]:
        '''Return a mark for each trap, for ``QWebScreen.setMarks``.'''
        overlay = self._overlay
        spots = overlay.points()
        ids: dict[QTrap, int] = {}
        marks = []
        for trap, spot in zip(overlay.leaves(), spots, strict=True):
            group = overlay.groupOf(trap)
            for item in (trap, group):
                ids[item] = self._ids.get(item) or next(self._count)
                self._ids[item] = ids[item]
            marks.append(dict(id=ids[trap],
                              x=round(trap.x, 2),
                              y=round(trap.y, 2),
                              r=round(0.75 * spot.size(), 1),
                              color=spot.brush().color().name(),
                              group=ids[group],
                              fixed=group.locked))
        self._ids = ids                 # without the traps that have gone
        return marks

    @QtCore.Slot()
    def _sendMarks(self) -> None:
        self._web.setMarks(self.marks())

    def _trapOf(self, mark: int | None) -> QTrap | None:
        '''The trap that a mark stands for, if it can be moved.'''
        for trap in self._overlay.leaves():
            if mark is not None and self._ids.get(trap) == mark:
                return None if self._overlay.groupOf(trap).locked else trap
        return None

    def _groupOf(self, mark: int | None) -> QTrap | None:
        '''The trap or group that a mark belongs to, if it can be moved.'''
        trap = self._trapOf(mark)
        return None if trap is None else self._overlay.groupOf(trap)

    # ------------------------------------------------------------------
    # The fingers

    @QtCore.Slot(object)
    def _onTouch(self, touch: Any) -> None:
        '''Do what a finger asks for.'''
        width, height = self._size()
        finger = np.array([min(max(touch.x, 0.), width),
                           min(max(touch.y, 0.), height)])
        if touch.kind == 'cancel':
            self._release()
        elif touch.kind == 'start' and touch.mark is None:
            self._corners[touch.finger] = finger
        elif touch.kind == 'end' and touch.mark is None:
            self._gather(self._corners.pop(touch.finger, finger), finger)
        elif touch.kind == 'hold':
            self._takeOut(touch.mark)
        elif touch.kind == 'start':
            self._grab(touch.finger, touch.mark, finger)
        elif touch.kind == 'double':
            self._toggle(touch.mark, finger)
        for hold in self._holds:
            if hold.finger == touch.finger and touch.kind in ('move', 'end'):
                hold.target = finger - hold.grip
                if touch.kind == 'end':
                    hold.finger = None

    def _grab(self, finger: int, mark: int | None, at: np.ndarray) -> None:
        '''Take the trap of a mark, unless the mouse or a finger has it.'''
        group = self._groupOf(mark)
        if group is None or self._mouseHas(group):
            return
        for hold in list(self._holds):
            if hold.group is group:
                if hold.finger is not None:
                    return
                self._finish(hold)      # taken again before it arrived
        r = group.r
        self._holds.append(Hold(group, r, at - r[:2], r[:2].copy(), finger))
        self._overlay.setGroupBrush(group, self._overlay.State.ACTIVE)
        if not self._steps.isActive():
            self._clock.start()
            self._steps.start()

    def _toggle(self, mark: int | None, at: np.ndarray) -> None:
        '''Remove the trap that is tapped twice, or add one there.'''
        if mark is None:
            self._overlay.addTweezer(float(at[0]), float(at[1]))
        elif (group := self._groupOf(mark)) is not None:
            self._overlay.undoStack.push(
                RemoveTrapCommand(self._overlay, group))

    def _gather(self, corner: np.ndarray, opposite: np.ndarray) -> None:
        '''Group the traps in a box, except those that are locked.'''
        box = QtCore.QRectF(QtCore.QPointF(*corner),
                            QtCore.QPointF(*opposite)).normalized()
        for hold in list(self._holds):
            if hold.group.isWithin(box):
                self._finish(hold)
        before = structure(self._overlay)
        if group_within(self._overlay, box, locked=False):
            self._overlay.undoStack.push(
                RegroupCommand(self._overlay, 'Group traps', before))

    def _takeOut(self, mark: int | None) -> None:
        '''Take the trap of a mark, or its subgroup, out of its group.'''
        trap = self._trapOf(mark)
        if trap is None or self._mouseHas(self._overlay.groupOf(trap)):
            return
        for hold in list(self._holds):
            if hold.group is self._overlay.groupOf(trap):
                self._finish(hold)
        before = structure(self._overlay)
        if break_group(self._overlay, trap):
            self._overlay.undoStack.push(
                RegroupCommand(self._overlay, 'Break group', before))

    def _mouseHas(self, group: QTrap) -> bool:
        gestures = self._overlay.gestures
        rotation = gestures.rotation
        return (gestures.dragged is group
                or (rotation is not None and rotation.group is group))

    # ------------------------------------------------------------------
    # The traps follow

    @QtCore.Slot()
    def _step(self) -> None:
        '''Bring each trap nearer to where its finger wants it.'''
        # a late step is not a long one: it would be a jump
        elapsed = min(self._clock.restart(), 2 * self.INTERVAL)
        reach = self.speed * elapsed / 1000.
        for hold in list(self._holds):
            if self._mouseHas(hold.group):
                self._finish(hold)
                continue
            r = hold.group.r
            way = hold.target - r[:2]
            distance = float(np.hypot(*way))
            if distance > 0.:
                r[:2] += way * min(1., reach / distance)
                hold.group.r = r
            if hold.finger is None and distance <= reach:
                self._finish(hold)
        if not self._holds:
            self._steps.stop()

    def _finish(self, hold: Hold) -> None:
        '''Let go of a trap, and make its move one that can be undone.'''
        self._holds.remove(hold)
        if not np.allclose(hold.group.r, hold.origin):
            self._overlay.undoStack.push(MoveCommand(hold.group, hold.origin))
        if not self._mouseHas(hold.group):
            self._overlay.rest(hold.group)

    def _release(self) -> None:
        '''Let go of every trap, where it is.'''
        for hold in list(self._holds):
            self._finish(hold)
        self._corners.clear()
        self._steps.stop()

    @QtCore.Slot(QTrap)
    def _forget(self, group: QTrap) -> None:
        '''Let go of a trap that the overlay no longer has.'''
        self._holds = [h for h in self._holds if h.group is not group]

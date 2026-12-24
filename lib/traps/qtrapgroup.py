'''A trap made of other traps, moved, rotated and saved together.'''
import contextlib
from collections.abc import Iterator
from typing import Any

import numpy as np
import numpy.typing as npt
from qtpy import QtCore

from QHOT.lib.traps.qtrap import QTrap
from QHOT.lib.traps.trapspec import TrapSpec
from QHOT.lib.hottypes import Displacement


class QTrapGroup(QTrap):

    '''Trap composed of multiple traps or nested groups.

    Subclass of ``QTrap``. Iterating a ``QTrapGroup`` yields its direct
    children, which may themselves be groups. Use ``leaves()`` to
    iterate only the leaf traps at the bottom of the hierarchy.

    Attributes
    ----------
    traps : list[QTrap]
        Direct children of this group (may include nested QTrapGroups).
    composite : bool
        Whether the group is one trap made of others (class attribute).
        Default: ``False``.

    Notes
    -----
    There are two kinds of group.  A plain group is a way to handle traps
    together, to move, rotate and save them.  The amplitude of a member
    means the same in a group as alone, so that the traps of a group mix
    with other traps on an equal footing, and the group has no amplitude
    or phase of its own: they are fixed at 1 and 0.

    A composite is a group that is used as a single trap, such as a trap
    made of component traps in particular relations of phase and
    amplitude.  Those relations are fixed, so it has an amplitude and a
    phase of its own, to mix it with other traps.  A class of composites
    sets ``composite = True``.
    '''

    composite: bool = False

    def _registerProperties(self) -> None:
        '''Register the editable properties.

        A plain group is not given an amplitude or a phase to edit.
        '''
        super()._registerProperties()
        if not self.composite:
            for name in ('amplitude', 'phase'):
                self.properties.pop(name, None)

    def __len__(self) -> int:
        return sum(1 for _ in self)

    def __iter__(self) -> Iterator[QTrap]:
        for child in self.children():
            if isinstance(child, QTrap):
                yield child

    def leaves(self) -> Iterator[QTrap]:
        '''Recursively yield all leaf QTraps in this group.

        Yields
        ------
        QTrap
            Each leaf (non-group) trap in the subtree rooted here.
        '''
        for child in self:
            yield from child.leaves()

    def __repr__(self) -> str:
        name = type(self).__name__
        x, y, z = self._r
        return (f'{name}(r=({x:.1f}, {y:.1f}, {z:.1f}), '
                f'ntraps={len(self)})')

    def spec(self) -> TrapSpec:
        '''Return a snapshot of this group and all that it contains.

        The structuring field of a group is the superposition of those of
        its members, so a group needs no parameters of its own.  A plain
        group has no amplitude or phase of its own, so its spec does not
        record them: two groups of the same members in the same place
        have equal specs.  A composite records its own.
        '''
        weight: dict[str, Any] = {}
        if self.composite:
            weight = dict(amplitude=float(self._amplitude),
                          phase=float(self._phase))
        x, y, z = map(float, self._r)
        return TrapSpec(
            kind=type(self).__name__,
            r=(x, y, z),
            children=tuple(child.spec() for child in self),
            isGroup=True,
            composite=self.composite,
            **weight)

    def addTrap(self, traps: QTrap | list[QTrap]) -> None:
        '''Adds one or more traps or groups to this group.

        Parameters
        ----------
        traps : QTrap or list[QTrap]
            A single trap or group, or a list of traps/groups.
            Each item is added as a direct child of this group.
        '''
        if isinstance(traps, list):
            for trap in traps:
                self.addTrap(trap)
        else:
            traps.setParent(self)

    def removeTrap(self, trap: QTrap) -> None:
        '''Removes a trap from the group.'''
        if trap.parent() is self:
            trap.setParent(None)

    def childEvent(self, event: QtCore.QChildEvent) -> None:
        '''Report a change of a subgroup as a change of this group.

        A subgroup that moves, moves part of this group, so its ``changed``
        is forwarded to this group's.  Whatever watches the group at the
        top of a hierarchy then sees every change below it, however the
        hierarchy was put together: membership is Qt's parent and child.
        '''
        child = event.child()
        if isinstance(child, QTrapGroup):
            if event.added():
                child.changed.connect(self.changed)
            elif event.removed():
                with contextlib.suppress(TypeError, RuntimeError):
                    child.changed.disconnect(self.changed)  # if connected
        super().childEvent(event)

    def _translateSilently(self, delta: Displacement) -> None:
        '''Translate this node and all descendants by delta
        without emitting signals.'''
        self._r += delta
        for child in self:
            if isinstance(child, QTrapGroup):
                child._translateSilently(delta)
            else:
                child._r += delta

    def snapshot(self) -> dict:
        '''Record current positions of all descendants, keyed by id.

        Returns
        -------
        dict
            Mapping of ``id(child)`` to a copy of ``child._r`` for
            every direct child and all deeper descendants.
        '''
        s = {}
        for child in self:
            s[id(child)] = child._r.copy()
            if isinstance(child, QTrapGroup):
                s.update(child.snapshot())
        return s

    def _rotateSilently(self,
                        angle: float,
                        cx: float,
                        cy: float,
                        snapshot: dict) -> None:
        '''Rotate all descendants around (cx, cy) using snapshot positions.

        Updates ``_r`` in place without emitting any signals.

        Parameters
        ----------
        angle : float
            Rotation angle in radians.
        cx, cy : float
            Center of rotation in item coordinates.
        snapshot : dict
            Mapping of ``id(child)`` to initial position, as returned
            by ``snapshot()``.
        '''
        cos_a = np.cos(angle)
        sin_a = np.sin(angle)
        for child in self:
            orig = snapshot[id(child)]
            dx = orig[0] - cx
            dy = orig[1] - cy
            child._r[0] = cx + cos_a * dx - sin_a * dy
            child._r[1] = cy + sin_a * dx + cos_a * dy
            if isinstance(child, QTrapGroup):
                child._rotateSilently(angle, cx, cy, snapshot)

    def rotate(self, angle: float, snapshot: dict) -> None:
        '''Rotate all children by angle around the group center.

        Applies the rotation from the snapshotted positions to avoid
        floating-point drift during interactive drag.  All sub-group
        centers are updated recursively.  Like a translation, it changes
        the positions silently and emits ``changed`` once, on the group.

        Parameters
        ----------
        angle : float
            Rotation angle in radians, measured from the positions
            stored in ``snapshot``.
        snapshot : dict
            Mapping of ``id(child)`` to initial position array,
            as returned by ``snapshot()``.
        '''
        cx, cy = self._r[0], self._r[1]
        self._rotateSilently(angle, cx, cy, snapshot)
        self.changed.emit()

    def _scaleSilently(self, factor: float, cx: float, cy: float) -> None:
        '''Scale the places of all descendants about (cx, cy) in the plane,
        without emitting signals.

        A group whose parameters are lengths, such as the spacing of an
        array, overrides this to scale them as well.
        '''
        for child in self:
            child._r[0] = cx + factor * (child._r[0] - cx)
            child._r[1] = cy + factor * (child._r[1] - cy)
            if isinstance(child, QTrapGroup):
                child._scaleSilently(factor, cx, cy)

    def scale(self, factor: float) -> None:
        '''Scale the pattern in the plane about the center of the group.

        The traps stay the same traps, with their amplitudes and phases,
        and a rotated pattern stays rotated.  Like a translation, it
        changes the positions silently and emits ``changed`` once, on the
        group.

        Parameters
        ----------
        factor : float
            Ratio of the new distances to the old ones.
        '''
        self._scaleSilently(factor, self._r[0], self._r[1])
        self.changed.emit()

    @QTrap.r.setter
    def r(self, r: npt.ArrayLike) -> None:
        '''Translate the group so its center moves to ``r``.

        Moves the group node and all descendants by the same delta,
        then emits ``changed`` on the group itself.  Individual leaf
        ``changed`` signals are not emitted; observers that need a
        per-leaf notification should connect to the group's ``changed``.
        '''
        new_r = np.asarray(r, dtype=float)
        delta = new_r - self._r
        self._translateSilently(delta)
        self.changed.emit()

    def toDict(self) -> dict:
        '''Serialize this group and all its children to a plain dict.

        Returns
        -------
        dict
            A dict with ``'type'``, the registered properties,
            ``'locked': True`` when the group is locked, and a
            ``'children'`` list of recursively serialized child traps.
        '''
        d = super().toDict()
        d['children'] = [child.toDict() for child in self]
        return d

    @property
    def traps(self) -> list[QTrap]:
        '''Returns the list of traps in the group.'''
        return list(self)

    def isWithin(self, rect: QtCore.QRectF) -> bool:
        '''Returns True if all traps are within the rectangle.'''
        return all(trap.isWithin(rect) for trap in self)

    @classmethod
    def example(cls) -> None:  # pragma: no cover
        '''Demonstrate group construction, translation, and removal.'''
        group = cls()
        print(len(group))
        a = QTrap(r=(1, 2, 3))
        b = QTrap(r=(10, 20, 30))
        group.addTrap([a, b])
        print(group)
        group.r = (100, 200, 300)
        group.removeTrap(b)
        print(group)
        for trap in group:
            print(trap)


if __name__ == '__main__':  # pragma: no cover
    QTrapGroup.example()

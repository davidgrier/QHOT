'''The optical trap: a position, an amplitude and a phase.'''
from __future__ import annotations

from collections.abc import Iterator
from typing import ClassVar

import numpy as np
import numpy.typing as npt
from qtpy import QtCore

from QHOT.lib.hottypes import Field, Position
from QHOT.lib.traps.structure import structuring_field
from QHOT.lib.traps.trapspec import TrapSpec


class QTrap(QtCore.QObject):
    '''Abstract representation of an optical trap.

    Subclass of ``QtCore.QObject``.

    Attributes
    ----------
    r : Position
        Three-dimensional location of the trap [pixels].
    x : float
        x-coordinate of the trap [pixels].
    y : float
        y-coordinate of the trap [pixels].
    z : float
        z-coordinate of the trap [pixels].
    amplitude : float
        Relative amplitude of the trap field.
    phase : float
        Relative phase of the trap field [radians].

    Signals
    -------
    changed
        Emitted when any property of the trap changes.
    '''

    _registry: ClassVar[dict[str, type]] = {}

    #: Names of the attributes that the structuring field depends on.
    #: A trap with a structure lists them here; ``spec()`` records their
    #: values, and ``structuringField`` receives them as keywords.
    structureParams: tuple[str, ...] = ()

    def __init_subclass__(cls, **kwargs) -> None:
        super().__init_subclass__(**kwargs)
        QTrap._registry[cls.__name__] = cls

    #: Emitted when any trap property changes.
    changed = QtCore.Signal()
    #: Emitted when a parameter of the structuring field changes.  This is
    #: a change of the trap, so ``changed`` is emitted too.
    structureChanged = QtCore.Signal()

    def __init__(self,
                 r: npt.ArrayLike = (0., 0., 0.),
                 amplitude: float = 1.,
                 phase: float | None = None,
                 locked: bool = False,
                 parent: QtCore.QObject | None = None) -> None:
        super().__init__(parent)
        self._r = np.array(r, dtype=float)
        self._amplitude = float(amplitude)
        self._phase = (np.random.uniform(0., 2.*np.pi)
                       if phase is None else float(phase))
        self._locked = bool(locked)
        self.structureChanged.connect(self.changed)
        self._registerProperties()

    def __len__(self) -> int:
        return 1

    def __iter__(self) -> Iterator[QTrap]:
        yield self

    def __repr__(self) -> str:
        name = type(self).__name__
        x, y, z = self._r
        return (f'{name}(r=({x:.1f}, {y:.1f}, {z:.1f}), '
                f'amplitude={self.amplitude:.2f}, phase={self.phase:.2f})')

    def _registerProperties(self) -> None:
        '''Register the properties exposed to QTrapWidget for editing.

        Called once from ``__init__``. Subclasses should call
        ``super()._registerProperties()`` and then call
        ``self.registerProperty(name)`` for each additional property
        they wish to expose.
        '''
        self.properties = dict()
        self.registerProperty('x')
        self.registerProperty('y')
        self.registerProperty('z')
        self.registerProperty('amplitude')
        self.registerProperty('phase')

    @property
    def r(self) -> Position:
        '''Three-dimensional location of the trap [pixels]'''
        return self._r.copy()

    @r.setter
    def r(self, r: npt.ArrayLike) -> None:
        self._r[:] = r
        self.changed.emit()

    def _setCoordinate(self, axis: int, value: float) -> None:
        '''Move the trap along one axis, through ``r``.

        Going through ``r`` lets a subclass that overrides it, as a group
        does to carry its members along, handle ``x``, ``y`` and ``z``
        as well.
        '''
        r = self.r
        r[axis] = value
        self.r = r

    @property
    def x(self) -> float:
        '''x-coordinate of the trap [pixels].'''
        return self._r[0]

    @x.setter
    def x(self, x: float) -> None:
        self._setCoordinate(0, x)

    @property
    def y(self) -> float:
        '''y-coordinate of the trap [pixels].'''
        return self._r[1]

    @y.setter
    def y(self, y: float) -> None:
        self._setCoordinate(1, y)

    @property
    def z(self) -> float:
        '''z-coordinate of the trap [pixels].'''
        return self._r[2]

    @z.setter
    def z(self, z: float) -> None:
        self._setCoordinate(2, z)

    @property
    def amplitude(self) -> float:
        '''Relative amplitude of the trap field'''
        return self._amplitude

    @amplitude.setter
    def amplitude(self, amplitude: float) -> None:
        self._amplitude = amplitude
        self.changed.emit()

    @property
    def phase(self) -> float:
        '''Relative phase of the trap field [radians]'''
        return self._phase

    @phase.setter
    def phase(self, phase: float) -> None:
        self._phase = phase
        self.changed.emit()

    @property
    def locked(self) -> bool:
        '''Whether the mouse may not move this trap.

        A locked trap or group cannot be dragged, scrolled or rotated with
        the mouse, which looks at the top-level item only: the lock of a
        group is not a lock of its members.  It is a guard against an
        accidental drag and nothing more: the Traps tab, the tasks and code
        still move it.  The overlay shows it with the ``STATIC`` brush, and
        the lock is saved and loaded with the traps.
        '''
        return self._locked

    @locked.setter
    def locked(self, value: bool) -> None:
        self._locked = bool(value)

    @classmethod
    def structuringField(cls, geometry, **params) -> Field | None:
        '''Return the structuring field of a trap of this class.

        A trap focuses light to a point, and its structuring field shapes
        the focus: a helical phase makes a vortex, a Bessel profile
        makes a ring.  The field depends on the plane of the SLM and on
        the parameters in ``structureParams``, but not on where the trap
        is, so it can be made once and used wherever the trap goes.

        This is a function of values, not of a live trap, so that a
        hologram can be computed in any thread from a ``TrapSpec``.

        Parameters
        ----------
        geometry : Geometry
            The coordinates of the SLM plane.  Nothing else of the
            hologram engine is available to a trap.
        **params
            The parameters named in ``structureParams``.

        The field is made by a function of
        :mod:`~QHOT.lib.traps.structure`, which needs no Qt, so that the
        hologram engine needs none.

        Returns
        -------
        Field or None
            A complex array of shape ``geometry.shape``, or ``None`` for
            a trap without structure, whose field is a plain focus.
        '''
        return structuring_field(cls.__name__, geometry, **params)

    def spec(self) -> TrapSpec:
        '''Return a snapshot of this trap as a plain value.'''
        x, y, z = map(float, self._r)
        return TrapSpec(
            kind=type(self).__name__,
            r=(x, y, z),
            amplitude=float(self._amplitude),
            phase=float(self._phase),
            params=tuple(sorted((name, getattr(self, name))
                                for name in self.structureParams)))

    def leaves(self) -> Iterator[QTrap]:
        '''Yield this trap as its own sole leaf.

        Provides a uniform interface with ``QTrapGroup.leaves()`` so that
        callers needing only leaf traps can call ``leaves()`` on any trap
        without checking its type.

        Yields
        ------
        QTrap
            This trap itself.
        '''
        yield self

    def appearance(self) -> dict:
        '''Returns the visual properties of the trap

        Override in subclasses to return keywords for
        pyqtgraph SpotItem (symbol, size, pen, brush, etc.)
        '''
        return {}

    def isWithin(self, rect: QtCore.QRectF) -> bool:
        '''Returns True if the trap is within the rectangle'''
        return rect.contains(self.x, self.y)

    # Methods for editing properties with QTrapWidget

    def registerProperty(self,
                         name: str,
                         decimals: int = 2,
                         tooltip: bool = False) -> None:
        '''Make a property of the trap editable in the trap panel.

        Parameters
        ----------
        name : str
            Name of an attribute of the trap.
        decimals : int
            Number of decimals the editor shows.  Default: 2.
        tooltip : bool
            Whether the panel shows the name as a tooltip.  Default:
            ``False``.
        '''
        self.properties[name] = {'decimals': decimals,
                                 'tooltip': tooltip}

    @QtCore.Slot(str, float)
    def setTrapProperty(self, name: str, value: float) -> None:
        '''Set a registered property, as the trap panel does.

        Does nothing if ``name`` is not a registered property.

        Parameters
        ----------
        name : str
            Name of the property.
        value : float
            The new value.
        '''
        if name in self.properties:
            setattr(self, name, value)

    @property
    def settings(self) -> dict[str, float]:
        '''Current values of all registered properties.

        Returns
        -------
        dict[str, float]
            Mapping of property name to current value for every property
            registered via ``registerProperty``.
        '''
        return {p: getattr(self, p) for p in self.properties}

    def toDict(self) -> dict:
        '''Serialize this trap to a plain dict suitable for JSON export.

        Returns
        -------
        dict
            A dict with a ``'type'`` key (the class name), one key per
            registered property, and ``'locked': True`` when the trap is
            locked (omitted when unlocked to keep JSON compact).
        '''
        d = {'type': type(self).__name__, **self.settings}
        if self._locked:
            d['locked'] = True
        return d

    @classmethod
    def fromDict(cls, d: dict) -> QTrap:
        '''Reconstruct a trap from a serialized dict.

        Parameters
        ----------
        d : dict
            A dict as produced by ``toDict()``.

        Returns
        -------
        QTrap
            A new instance of ``cls`` initialized from ``d``.
        '''
        r = (d['x'], d['y'], d['z'])
        kwargs = {k: v for k, v in d.items()
                  if k not in ('type', 'x', 'y', 'z', 'children')}
        return cls(r=r, **kwargs)

    @classmethod
    def example(cls) -> None:  # pragma: no cover
        '''Make a trap of this class and print it.'''
        trap = cls(r=(10, 20, 30))
        print(trap)


if __name__ == '__main__':  # pragma: no cover
    QTrap.example()

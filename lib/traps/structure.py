r'''The structuring fields of the traps, as functions of values.

A trap focuses light to a point, and its structuring field :math:`S` shapes
the focus: a helical phase makes a vortex, a Bessel profile makes a ring.
The field depends on the plane of the SLM and on the parameters of the
trap, and not on where the trap is, so it is made once and used wherever
the trap goes.

The fields are here, and not in the classes of the traps, because a trap is
a Qt object and a hologram needs no Qt: the hologram engine
(:mod:`~QHOT.lib.holograms.reference`, the backends, ``Optics`` and
``TrapSpec``) runs in a script or a notebook without a ``QApplication``.
A :class:`~QHOT.lib.traps.qtrap.QTrap` asks for its field with
:meth:`~QHOT.lib.traps.qtrap.QTrap.structuringField`, which calls
:func:`structuring_field` with the name of its class, the ``kind`` of its
:class:`~QHOT.lib.traps.trapspec.TrapSpec`.

A new kind of trap with a structure adds its field here, with
:func:`structure`.
'''
from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

import numpy as np

from QHOT.lib.hottypes import Field

if TYPE_CHECKING:
    from QHOT.lib.holograms.optics import Geometry


__all__ = 'structure structuring_field bessel vortex ring'.split()

#: Smallest magnitude of the field of a ring, relative to its peak: enough
#: to keep the phase in single precision, and too little to matter.
FAINTEST = 1e-9

#: The field of each kind of trap that is not a group.  ``None`` is a plain
#: focus, a trap without structure.
_FIELDS: dict[str, Callable[..., Field] | None] = {'QTweezer': None}


def structure(kind: str) -> Callable:
    '''Register the function that makes the structuring field of a kind.

    Parameters
    ----------
    kind : str
        Name of the class of the trap.

    Returns
    -------
    Callable
        A decorator for ``function(geometry, **params)``.
    '''
    def register(function: Callable[..., Field]) -> Callable[..., Field]:
        _FIELDS[kind] = function
        return function
    return register


def structuring_field(kind: str,
                      geometry: Geometry,
                      **params) -> Field | None:
    r'''Return the structuring field of a trap of a kind.

    The field is scaled so that its mean square over the SLM is 1,

    .. math:: \langle |S(x, y)|^2 \rangle = 1,

    as that of a tweezer is.  So traps of equal amplitude are given equal
    amounts of light, whatever their kind and their parameters.  They are
    not equally bright: a ring spreads its light over its circumference.

    Parameters
    ----------
    kind : str
        Name of the class of the trap (``TrapSpec.kind``).
    geometry : Geometry
        The coordinates of the SLM plane.
    **params
        The parameters of the structuring field (``TrapSpec.params``).

    Returns
    -------
    Field or None
        A complex array of shape ``geometry.shape``, or ``None`` for a
        trap without structure, whose field is a plain focus.  A field
        that is zero everywhere, such as that of a ring with a charge and
        no radius, stays zero.

    Raises
    ------
    KeyError
        If no trap of that kind is known.
    '''
    if kind not in _FIELDS:
        raise KeyError(f'unknown trap kind {kind!r}')
    function = _FIELDS[kind]
    if function is None:
        return None
    field = function(geometry, **params)
    # by its peak first: the square of a very small field rounds to zero
    field = field / (np.abs(field).max() or 1.)
    norm = np.sqrt(np.mean(np.abs(field)**2))
    return field / (norm or 1.)


def bessel(n: int, x: np.ndarray, step: float = 0.05) -> np.ndarray:
    r'''Return the Bessel function of the first kind of a whole order.

    The recurrence

    .. math:: J_{k-1}(x) = \frac{2k}{x} J_k(x) - J_{k+1}(x)

    is run downward from an order at which the function is negligible,
    which gives all the orders up to a common factor, and

    .. math:: J_0(x) + 2 \sum_{k=1}^\infty J_{2k}(x) = 1

    gives the factor (Miller's algorithm).  It is accurate however small
    the function is, and the field of a small ring of large charge is very
    small before :func:`structuring_field` normalizes it.

    It is run on a line that spans *x*, and interpolated: the plane of an
    SLM has millions of pixels, and the function needs only thousands of
    values.

    Parameters
    ----------
    n : int
        The order.
    x : numpy.ndarray
        Where to evaluate the function.
    step : float
        Largest distance between the values that are computed.  The error
        of the interpolation is less than ``step**2 / 8``, which is far
        below one of the 256 levels of phase of an SLM.

    Returns
    -------
    numpy.ndarray
        The function at each ``x``.
    '''
    order = abs(n)
    low, high = float(x.min()), float(x.max())
    line = np.linspace(low, high, max(int((high - low) / step), 1000) + 2)
    zero = line == 0.
    inverse = 2. / np.where(zero, 1., line)
    size = max(order, abs(low), abs(high))
    above, here = np.zeros_like(line), np.ones_like(line)
    total, value = np.zeros_like(line), np.zeros_like(line)
    for k in range(int(size + 10. * np.cbrt(size)) + 20, 0, -1):
        if k == order:
            value = here.copy()
        if k % 2 == 0:
            total += 2. * here
        above, here = here, k * inverse * here - above
        large = np.abs(here) > 1e100        # keep the common factor in range
        if large.any():
            for array in (above, here, total, value):
                array[large] *= 1e-100
    if order == 0:
        value = here
    value = np.where(zero, float(order == 0), value / (total + here))
    if n < 0 and order % 2:
        value = -value
    return np.interp(x, line, value)


@structure('QVortex')
def vortex(geometry: Geometry, ell: int = 0, **params) -> Field:
    r'''Return the helical phase of a vortex.

    .. math:: S(x, y) = e^{i \ell \theta(x, y)}

    Parameters
    ----------
    geometry : Geometry
        The coordinates of the SLM plane; the angle ``theta`` is used.
    ell : int
        Topological charge.

    Returns
    -------
    Field
        Complex phase mask of shape ``geometry.shape``.
    '''
    return np.exp(1j * ell * geometry.theta)


@structure('QRingTrap')
def ring(geometry: Geometry,
         ell: float = 0.,
         radius: float = 0.,
         **params) -> Field:
    r'''Return the Bessel profile and helical phase of a ring.

    .. math::

        S(x, y) = J_\ell(R\, q_r(x, y)) \, e^{i \ell \theta(x, y)}

    with the radius :math:`R` of the ring.  Its size depends on the radius
    and the charge: :func:`structuring_field` normalizes it.

    Near the axis, the field of a ring of large charge is too small for
    the single precision of the hologram engine, which would lose its phase
    and leave a blank disk in the hologram.  The magnitude is therefore
    kept above :data:`FAINTEST` of its peak.

    Parameters
    ----------
    geometry : Geometry
        The coordinates of the SLM plane; ``qr`` and ``theta`` are used.
    ell : float
        Topological charge: a whole number, or it is rounded to one.
    radius : float
        Radius of the ring [pixels].

    Returns
    -------
    Field
        Complex structure mask of shape ``geometry.shape``.
    '''
    n = round(ell)
    profile = bessel(n, radius * geometry.qr)
    sign = -1. if n < 0 and n % 2 else 1.       # where it rounds to zero
    floor = FAINTEST * np.abs(profile).max()
    profile = np.where(np.abs(profile) < floor,
                       np.copysign(floor, np.where(profile, profile, sign)),
                       profile)
    return profile * np.exp(1j * n * geometry.theta)

r'''The hologram of a pattern of traps, stated as plainly as possible.

This is the algorithm of linear superposition
(:cite:p:`liesener2000,curtis2002`), written to be read.
It is slow and keeps nothing between calls, which is the point: it is the
standard that every faster implementation is tested against.  The
engines of QHOT are this, made quick.

A trap focuses the light at a position :math:`\mathbf r` and shapes the
focus.  Its field in the plane of the SLM is the product of three things,

.. math::

    \psi(x, y) = a \; D(x, y; \mathbf r) \; S(x, y),

the complex amplitude :math:`a = A e^{i\varphi}` of the trap, the
*displacement* :math:`D`, which is the phase ramp that moves a focus to
:math:`\mathbf r` (:func:`displacement`), and the *structuring field*
:math:`S`, which shapes the focus and does not depend on where the trap is
(:func:`structuringField`): 1 for a plain tweezer, a helical phase
:math:`e^{i\ell\theta}` for a vortex.

A group has no structuring field of its own.  It is the superposition of
the fields of its members, measured from the displacement of the group's
own center :math:`\mathbf r_G`, and this holds at every depth of nesting,

.. math::

    S_G = D_G^{*} \sum_{k \in G} \psi_k, \qquad
    \psi_G = a_G \, D_G \, S_G = a_G \sum_{k \in G} \psi_k.

The displacement of the group cancels (:math:`|D_G| = 1`), so a group is
exactly the sum of its members.  The complex amplitude of a plain group is
1, so that a member means the same in a group as alone.  A composite, a
group that is used as a single trap, has an amplitude and a phase of its
own.  The structure :math:`S_G` is worth having because it does not change
when the group moves as a rigid body, so a cache of it can be reused until
the members move relative to one another.

If the calibration says so, the field of each trap that is not a group is also
multiplied by a *correction* :math:`C(x, y; \mathbf r)`, a phase that makes up
for the aberrations of the optical train (:func:`correction`).  Then a group
that moves changes its structure, because its members are aberrated
differently in another place.

The hologram is the phase of the superposition of the fields of all the
traps in the pattern, quantized to 8 bits (:func:`quantize`),

.. math::

    H = \operatorname{trunc}\left(\frac{128}{\pi} \arg \sum_j \psi_j + 127
        \right),

where the argument lies in :math:`(-\pi, \pi]` and :math:`\operatorname{trunc}`
drops the fraction (it rounds toward zero, which is the floor for all but
the phases within one level of :math:`-\pi`, where the quantity is negative
and the level is 0).  The levels are 0 to 255, and a level is a step of
:math:`\pi/128` of phase.

The SLM keeps the phase of the superposition and loses its amplitude, so the
traps do not get exactly the light that they were designed to have.
:func:`light` measures what they get, and :func:`optimize` adjusts the complex
amplitudes :math:`a_j` to make up for it.
'''
from __future__ import annotations

from collections.abc import Iterable

import numpy as np

from QHOT.lib.traps.structure import structuring_field
from QHOT.lib.traps.trapspec import TrapSpec
from QHOT.lib.hottypes import Field, Hologram
from .aberrations import phase as aberration
from .optics import Optics


#: The most that :func:`optimize` weights a trap, relative to the others.
LIMIT = 10.

__all__ = [
    'LIMIT',
    'displacement',
    'correction',
    'structuringField',
    'structure',
    'field',
    'quantize',
    'light',
    'optimize',
    'hologram',
]


def displacement(r, optics: Optics) -> Field:
    r'''Return the displacement :math:`D(x, y; \mathbf r)`.

    This is the phase ramp that moves a focus to ``r``, the outer product
    of the phasor of each row and the phasor of each column
    (:meth:`~QHOT.lib.holograms.optics.Optics.phasors`).

    Parameters
    ----------
    r : array_like
        Position (x, y, z) in the camera plane [pixels].
    optics : Optics
        The calibration.

    Returns
    -------
    Field
        A complex array of unit modulus, the shape of the hologram.
    '''
    ey, ex = optics.phasors(r)
    return np.outer(ey, ex)


def correction(r, optics: Optics) -> Field | float:
    r'''Return the correction :math:`C(x, y; \mathbf r)`.

    This is the phase that makes up for the aberrations of a trap at ``r``
    (:mod:`~QHOT.lib.holograms.aberrations`).

    Parameters
    ----------
    r : array_like
        Position (x, y, z) in the camera plane [pixels].
    optics : Optics
        The calibration.

    Returns
    -------
    Field or float
        A complex array of unit modulus, the shape of the hologram, or 1 if
        nothing is corrected.
    '''
    place = optics.place(r)
    if place is None:
        return 1.
    return np.exp(1j * aberration(optics,
                                  place,
                                  optics.px[np.newaxis, :],
                                  optics.py[:, np.newaxis]))


def structuringField(spec: TrapSpec, optics: Optics) -> Field | float:
    '''Return the structuring field of a trap that is not a group.

    The function of the kind of the trap makes it from the geometry of the
    SLM plane and the parameters in the spec
    (:func:`~QHOT.lib.traps.structure.structuring_field`).

    Parameters
    ----------
    spec : TrapSpec
        The trap.
    optics : Optics
        The calibration.

    Returns
    -------
    Field or float
        The structuring field :math:`S`, or 1 for a trap without
        structure.
    '''
    structure = structuring_field(spec.kind,
                                  optics.geometry,
                                  **spec.parameters())
    return 1. if structure is None else structure


def structure(spec: TrapSpec, optics: Optics) -> Field | float:
    r'''Return the structuring field of a trap or group.

    For a group it is the superposition of the fields of the members,
    measured from the displacement of the group,
    :math:`S_G = D_G^{*} \sum_{k \in G} \psi_k`.

    Parameters
    ----------
    spec : TrapSpec
        The trap or group.
    optics : Optics
        The calibration.

    Returns
    -------
    Field or float
        The structuring field :math:`S`.
    '''
    if not spec.isGroup:
        return structuringField(spec, optics)
    total = np.zeros(optics.shape, dtype=complex)
    for member in spec.children:
        total += field(member, optics)
    return total * np.conj(displacement(spec.r, optics))


def field(spec: TrapSpec, optics: Optics) -> Field:
    r'''Return the field :math:`\psi = a D S C` of a trap or group.

    A group has no correction of its own: those of its members are in its
    structure.

    Parameters
    ----------
    spec : TrapSpec
        The trap or group.
    optics : Optics
        The calibration.

    Returns
    -------
    Field
        A complex array, the shape of the hologram.
    '''
    amplitude = spec.amplitude * np.exp(1j * spec.phase)
    return amplitude * _mode(spec, optics)


def _mode(spec: TrapSpec, optics: Optics) -> Field:
    '''Return the field of a trap or group, without its own amplitude.'''
    mode = displacement(spec.r, optics) * structure(spec, optics)
    return mode if spec.isGroup else mode * correction(spec.r, optics)


def quantize(psi: Field) -> Hologram:
    r'''Return the phase of a complex field as 8-bit integers.

    Parameters
    ----------
    psi : Field
        A complex field.

    Returns
    -------
    Hologram
        :math:`\operatorname{trunc}(128 \arg\psi / \pi + 127)`, as
        ``uint8``: the phase in levels of :math:`\pi/128`, with the
        fraction dropped.
    '''
    return ((128. / np.pi) * np.angle(psi) + 127.).astype(np.uint8)


def _modes(pattern: Iterable[TrapSpec],
           optics: Optics) -> tuple[list[Field], np.ndarray]:
    r'''Return the mode of each trap and the complex amplitude of each.

    The mode is the field :math:`D_j S_j` of the trap, scaled to a mean
    square of 1.  The amplitude is that of the trap times the scale that was
    taken out, which is 1 for all but composites.
    '''
    modes, amplitudes = [], []
    for spec in (unit for top in pattern for unit in top.units()):
        mode = _mode(spec, optics)
        scale = np.sqrt(np.mean(np.abs(mode)**2))
        modes.append(mode / (scale or 1.))
        amplitudes.append(scale * spec.amplitude * np.exp(1j * spec.phase))
    return modes, np.array(amplitudes, dtype=complex)


def _overlap(mode: Field, phase: np.ndarray) -> complex:
    '''Return the amplitude of the light that a phase puts in a mode.'''
    return np.mean(np.conj(mode) * np.exp(1j * phase))


def light(h: Hologram,
          pattern: Iterable[TrapSpec],
          optics: Optics) -> np.ndarray:
    r'''Return the share of the light that a hologram puts in each trap.

    An evenly lit SLM that shows the hologram :math:`H` has the field
    :math:`e^{i\Phi}` with :math:`\Phi = \pi (H - 127) / 128`.  The light in
    a trap is what that field has in common with the trap's own mode,

    .. math::

        I_j = |V_j|^2, \qquad
        V_j = \left\langle D_j^{*} S_j^{*} e^{i\Phi} \right\rangle,

    averaged over the SLM.  For a tweezer this is the intensity at the focus.
    For a vortex or a ring it is all the light that goes into the ring with
    the right twist, not the intensity at a point
    (:cite:p:`curtis2002,polin2005`).  A composite is a single trap: its light
    is all that goes into the pattern that its members make together.

    Parameters
    ----------
    h : Hologram
        The hologram.
    pattern : iterable of TrapSpec
        The top-level traps and groups.
    optics : Optics
        The calibration.

    Returns
    -------
    np.ndarray
        For each trap and each composite, in the order of
        :meth:`~QHOT.lib.traps.trapspec.TrapSpec.units`, its part of
        the light on the SLM: 1 is all of it.  The sum is the efficiency of
        the hologram, if the traps do not overlap.
    '''
    modes, _ = _modes(pattern, optics)
    phase = (np.pi / 128.) * (h.astype(float) - 127.)
    return np.array([abs(_overlap(mode, phase))**2 for mode in modes])


def optimize(pattern: Iterable[TrapSpec],
             optics: Optics,
             iterations: int) -> np.ndarray:
    r'''Return complex amplitudes that give each trap the light it should have.

    This is the weighted algorithm of Gerchberg and Saxton
    (:cite:p:`dileonardo2007`), with the modes of the traps in place of
    points of light, so that it works for traps of every kind
    (:cite:p:`curtis2002,polin2005`).  It starts from the amplitudes
    :math:`a_j = A_j e^{i\varphi_j}` of the superposition.  Each iteration
    finds the phase of the superposition, and the light :math:`V_j` that it
    puts in each trap,

    .. math::

        \Phi = \arg \sum_j a_j D_j S_j, \qquad
        V_j = \left\langle D_j^{*} S_j^{*} e^{i\Phi} \right\rangle,

    then gives each trap the phase that the light has there already, and a
    larger weight :math:`w_j` if it has less light than its due,

    .. math::

        w_j \leftarrow w_j \, \frac{A_j}{|V_j|}, \qquad
        a_j = w_j \, A_j \, e^{i \arg V_j}.

    The weights start at 1, and their mean is kept at 1.  They stop changing
    when every :math:`|V_j|` is in proportion to :math:`A_j`, so that the light
    is shared as :math:`A_j^2`.  That cannot be reached if traps of different
    amplitudes are in the same place, and their weights would grow apart for
    ever, so a weight is kept between 1/:const:`LIMIT` and :const:`LIMIT`.

    The members of a plain group, such as an array, are traps like any
    others.  A composite is a single trap: its amplitude and phase are
    adjusted, and the relative amplitudes and phases of its members are not,
    because they are its design.  Its mode is the superposition of the fields
    of its members, and its share of the light is that of its members
    together.

    A trap that is designed to have no light, or cannot have any, is left as
    it is.

    Parameters
    ----------
    pattern : iterable of TrapSpec
        The top-level traps and groups.
    optics : Optics
        The calibration.
    iterations : int
        How often to adjust the amplitudes.  With 0 they are those of the
        traps.

    Returns
    -------
    np.ndarray
        The complex amplitude of the mode of each trap and each composite,
        in the order of :meth:`~QHOT.lib.traps.trapspec.TrapSpec.units`.
        The modes have a mean square of 1.
    '''
    modes, a = _modes(pattern, optics)
    design = np.abs(a)
    weight = np.ones(len(a))
    for _ in range(iterations):
        phase = np.angle(_superpose(a, modes, optics))
        v = np.array([_overlap(mode, phase) for mode in modes])
        lit = (design > 0.) & (np.abs(v) > 0.)
        if not lit.any():
            break
        w = weight[lit] * design[lit] / np.abs(v[lit])
        weight[lit] = np.clip(w / w.mean(), 1. / LIMIT, LIMIT)
        a[lit] = weight[lit] * design[lit] * np.exp(1j * np.angle(v[lit]))
    return a


def _superpose(amplitudes: np.ndarray,
               modes: list[Field],
               optics: Optics) -> Field:
    '''Return the sum of the modes, each times its complex amplitude.'''
    psi = np.zeros(optics.shape, dtype=complex)
    for a, mode in zip(amplitudes, modes, strict=True):
        psi += a * mode
    return psi


def hologram(pattern: Iterable[TrapSpec],
             optics: Optics,
             iterations: int = 0) -> Hologram:
    r'''Return the hologram of a pattern of traps.

    Parameters
    ----------
    pattern : iterable of TrapSpec
        The top-level traps and groups.
    optics : Optics
        The calibration.
    iterations : int
        How often to adjust the amplitudes of the traps (:func:`optimize`).
        Default: 0, the superposition of the fields as they are designed.

    Returns
    -------
    Hologram
        The phase of the superposition :math:`\sum_j \psi_j` of the
        fields, as ``uint8``.
    '''
    pattern = list(pattern)
    if iterations > 0:
        modes, _ = _modes(pattern, optics)
        a = optimize(pattern, optics, iterations)
        return quantize(_superpose(a, modes, optics))
    psi = np.zeros(optics.shape, dtype=complex)
    for spec in pattern:
        psi += field(spec, optics)
    return quantize(psi)

r'''The phase that makes up for the aberrations of the optical train.

A trap is meant to focus at a point, and an instrument that has aberrations
blurs it.  The aberrations are described by the operators of
:cite:t:`gronert2026`.  Each has a generator :math:`D_n(\mathbf q, \mathbf p)`,
a polynomial in the position :math:`\mathbf q` where a ray crosses the focal
plane of the objective and the momentum :math:`\mathbf p` of the ray, whose
size is :math:`n_m \sin\beta` for a ray at the angle :math:`\beta` to the
optical axis.  A hologram is corrected by the inverse operators, whose
coefficients have the opposite signs.

**In the plane of the SLM**, the operators are phases.  The SLM is
conjugate to the back focal plane of the objective, so each of its pixels sends
light in one direction: a pixel is a momentum.  The rays of a trap at the
position :math:`\mathbf r`, at a depth :math:`z` downstream of the focal plane,
cross that plane at

.. math::

    \mathbf q = \mathbf r - z \, \frac{\mathbf p}{\sqrt{n_m^2 - p^2}} .

This is where the depth of the trap comes in.  Defocus and spherical aberration
depend on :math:`\mathbf p` alone, so they are the same for all traps.
Coma, astigmatism, field curvature and distortion depend on :math:`\mathbf q`,
and are different for each trap and for each depth.

With :math:`\boldsymbol\eta = (\mathbf q - \mathbf r_a) / \lambda`, the
position relative to the center :math:`\mathbf r_a` of the aberrations, the
phase of the correction is

.. math::

    \varphi_C = -2\pi \left[
        4 s \, p^4
        + 3 c \, p^2 \, (\mathbf p \cdot \boldsymbol\eta)
        + 2 a \, (\mathbf p \cdot \boldsymbol\eta)^2
        + 2 f \, p^2 \eta^2
        + d \, \eta^2 \, (\mathbf p \cdot \boldsymbol\eta)
    \right],

where the coefficients :math:`s, c, a, f, d` of spherical aberration, coma,
astigmatism, field curvature and distortion are in wavelengths.  They have the
units and the meaning of those of pylorenzmie, but not the same values: the
trapping light has another wavelength and takes another path than the light
that makes an image.  Defocus is not here, because it is a shift of ``zc``.

**The exact lens.**  QHOT moves a trap along the axis with the phase of a
thin lens, :math:`k_0 z p^2 / (2 n_m)`, which is the first term of the phase
that does it exactly, :math:`k_0 z (n_m - \sqrt{n_m^2 - p^2})`.  The rest is
spherical aberration that grows with the depth of the trap.  The exact lens
adds the difference.

Light whose momentum would be larger than :math:`n_m` does not reach the
sample.  Pixels that would send it are left alone.
'''
from __future__ import annotations

from typing import TYPE_CHECKING, Any

import numpy as np

if TYPE_CHECKING:
    from QHOT.lib.holograms.optics import Optics, Place


__all__ = 'phase'.split()

#: Largest momentum that is corrected, relative to the refractive index.
GRAZING = 0.999


def phase(optics: Optics,
          place: Place,
          px: Any,
          py: Any,
          xp: Any = np) -> Any:
    '''Return the phase that corrects a trap at a place.

    The backends share this function: it computes with the arrays that it is
    given, wherever they are.

    Parameters
    ----------
    optics : Optics
        The calibration.
    place : tuple[float, float, float]
        What the correction depends on (:meth:`Optics.place
        <QHOT.lib.holograms.optics.Optics.place>`).
    px, py : array
        Momentum of the light from each column and from each row of the SLM
        (:attr:`Optics.px <QHOT.lib.holograms.optics.Optics.px>`), in shapes
        that broadcast to that of the hologram.
    xp : module
        The library of the arrays: ``numpy``, ``torch`` or ``cupy``.

    Returns
    -------
    array
        The phase at each pixel [radians].
    '''
    n = optics.n_m
    x, y, z = (length * optics.camerapitch / optics.magnification
               for length in place)                         # [um]
    p2 = px * px + py * py
    inside = p2 < (GRAZING * n)**2
    p2 = xp.where(inside, p2, 0. * p2)
    root = xp.sqrt(n * n - p2)
    total = 0. * p2
    if optics.exactlens:
        k0 = 2. * np.pi / optics.wavelength
        total = total + k0 * z * (n - root - p2 / (2. * n))
    if optics.correct:
        ex = (x - z * px / root) / optics.wavelength
        ey = (y - z * py / root) / optics.wavelength
        pe = px * ex + py * ey
        e2 = ex * ex + ey * ey
        spherical = optics.spherical + optics.dspherical * z
        waves = (4. * spherical * p2 * p2
                 + 3. * optics.coma * p2 * pe
                 + 2. * optics.astigmatism * pe * pe
                 + 2. * optics.fieldcurvature * p2 * e2
                 + optics.distortion * e2 * pe)
        total = total - 2. * np.pi * waves
    return xp.where(inside, total, 0. * total)

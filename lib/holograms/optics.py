'''The calibration of the optical train, as a value.'''
from __future__ import annotations

from dataclasses import dataclass, fields
from functools import cached_property
from typing import NamedTuple, TypeAlias, cast

import numpy as np

from QHOT.lib.hottypes import Shape


__all__ = 'Geometry Optics Place'.split()

#: What the correction of a trap depends on: a position from the center of the
#: aberrations, along the axes of the SLM [pixels].
Place: TypeAlias = tuple[float, float, float]


class Geometry(NamedTuple):

    '''The coordinates of the SLM plane, as a trap needs them.

    This is all that a trap is given to make its structuring field.

    Attributes
    ----------
    shape : tuple[int, int]
        Height and width of the hologram [pixels].
    theta : np.ndarray
        Angle about the optical axis at each pixel [radians].
    qr : np.ndarray
        Radial wavenumber at each pixel [radians/pixel].
    '''

    shape: Shape
    theta: np.ndarray
    qr: np.ndarray


@dataclass(frozen=True, eq=False)
class Optics:

    r'''The calibration of the optical train, and what follows from it.

    An ``Optics`` is a value: it never changes, so a hologram computed
    from it in one thread cannot be disturbed by a calibration edited in
    another.  A changed calibration is a new ``Optics``.

    A trap at :math:`\mathbf r = (r_x, r_y, r_z)` in the camera plane is
    brought to a focus there by a phase that is linear in the position
    :math:`(x, y)` in the SLM plane, which moves the focus across the
    plane, and quadratic, which moves it along the axis,

    .. math::

        \varphi(x, y) = q_\perp (x\, r_x - y\, r_y)
            + q_\parallel (x^2 + y^2)\, r_z,

    with the gradient :math:`q_\perp` and the curvature :math:`q_\parallel`
    that the calibration sets (:attr:`qprp`, :attr:`qpar`).  The linear
    term is the phase of a diffraction grating, which steers the beam, and
    the quadratic term is the phase of a lens, which moves the focus along
    the axis (:cite:p:`dufresne1998,dufresne2001`).  Because the
    phase is a sum of a function of :math:`x` and a function of :math:`y`,
    the phasor :math:`e^{i\varphi}` is the product of a factor for each
    column and a factor for each row (:meth:`phasors`), which is what makes
    a hologram of many traps cheap to compute.

    Parameters
    ----------
    shape : tuple[int, int]
        Height and width of the hologram [pixels].
    wavelength : float
        Vacuum wavelength of the trapping light [um].
    n_m : float
        Refractive index of the medium.
    magnification : float
        Magnification of the objective lens.
    focallength : float
        Focal length of the objective lens [um].  Only the product of
        this and ``scale`` matters to a hologram.
    camerapitch : float
        Camera pixel pitch [um/pixel].
    slmpitch : float
        SLM pixel pitch [um/phixel].
    scale : float
        SLM scale factor.
    splay : float
        Axial splay correction (dimensionless).
    xs, ys : float
        Coordinates of the optical axis in the SLM plane [phixels].
        Default: the center of the SLM, where the axis of a well-aligned
        instrument is.
    phis : float
        Tilt of the SLM relative to the optical axis [degrees].
    xc, yc, zc : float
        Coordinates of the optical axis in the camera plane [pixels].
    thetac : float
        Rotation of the camera relative to the SLM [degrees].
    exactlens : bool
        Move traps along the axis with the exact phase of a lens and not
        with that of a thin lens (:mod:`~QHOT.lib.holograms.aberrations`).
        Default: ``False``.
    correct : bool
        Correct the aberrations of the optical train, which the
        coefficients that follow describe.  Default: ``False``.
    spherical, coma, astigmatism, fieldcurvature, distortion : float
        Coefficients of the aberrations [wavelengths].
    dspherical : float
        Change of ``spherical`` with the depth of a trap
        [wavelengths/um].
    xa, ya : float
        Center of the aberrations in the camera plane, from the optical
        axis [pixels].
    '''

    shape: Shape = (512, 512)
    wavelength: float = 1.064
    n_m: float = 1.340
    magnification: float = 100.
    focallength: float = 200.
    camerapitch: float = 4.8
    slmpitch: float = 8.
    scale: float = 3.
    splay: float = 0.01
    xs: float = cast(float, None)   # the center, once the shape is known
    ys: float = cast(float, None)
    phis: float = 8.
    xc: float = 320.
    yc: float = 240.
    zc: float = 0.
    thetac: float = 0.
    exactlens: bool = False
    correct: bool = False
    spherical: float = 0.
    dspherical: float = 0.
    coma: float = 0.
    astigmatism: float = 0.
    fieldcurvature: float = 0.
    distortion: float = 0.
    xa: float = 0.
    ya: float = 0.

    def __post_init__(self) -> None:
        '''Put the optical axis at the center of the SLM, unless told.'''
        for name, size in (('xs', self.width), ('ys', self.height)):
            if getattr(self, name) is None:
                object.__setattr__(self, name, (size - 1) / 2.)

    @classmethod
    def from_settings(cls, settings: dict) -> Optics:
        '''Make the optics of a calibration, such as ``QCGH.settings``.'''
        names = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in settings.items() if k in names})

    @property
    def settings(self) -> dict[str, object]:
        '''The calibration as a dict.'''
        return {f.name: getattr(self, f.name) for f in fields(self)}

    @property
    def height(self) -> int:
        '''Number of rows of the hologram.'''
        return self.shape[0]

    @property
    def width(self) -> int:
        '''Number of columns of the hologram.'''
        return self.shape[1]

    @property
    def wavenumber(self) -> float:
        r'''Wavenumber of the light in the medium [radians/um].

        .. math:: k = 2\pi n_m / \lambda
        '''
        return 2. * np.pi * self.n_m / self.wavelength

    @property
    def qprp(self) -> float:
        r'''Phase gradient in the plane per unit displacement of a trap.

        .. math::

            q_\perp = \frac{k}{f}\,\frac{p_c}{M}\,\frac{p_s}{s}

        with the focal length :math:`f`, the camera pitch :math:`p_c`, the
        magnification :math:`M`, the SLM pitch :math:`p_s` and its scale
        :math:`s`.
        '''
        cfactor = self.camerapitch / self.magnification  # [um/pixel]
        sfactor = self.slmpitch / self.scale             # [um/phixel]
        return (self.wavenumber / self.focallength) * cfactor * sfactor

    @property
    def qpar(self) -> float:
        r'''Phase curvature per unit axial displacement of a trap.

        .. math::

            q_\parallel = \frac{q_\perp}{2 f}\,\frac{p_s}{s}
        '''
        sfactor = self.slmpitch / self.scale             # [um/phixel]
        return self.qprp * sfactor / (2. * self.focallength)

    @cached_property
    def x(self) -> np.ndarray:
        '''Coordinate along x of each column, from the optical axis.'''
        alpha = np.cos(np.radians(self.phis))
        return alpha * (np.arange(self.width) - self.xs)

    @cached_property
    def y(self) -> np.ndarray:
        '''Coordinate along y of each row, from the optical axis.'''
        return np.arange(self.height) - self.ys

    @cached_property
    def qx(self) -> np.ndarray:
        '''Phase gradient along x at each column [radians/pixel].'''
        return self.qprp * self.x

    @cached_property
    def qy(self) -> np.ndarray:
        '''Phase gradient along y at each row [radians/pixel].'''
        return self.qprp * self.y

    @cached_property
    def px(self) -> np.ndarray:
        r'''Momentum along x of the light from each column.

        The size of the momentum of a ray is :math:`n_m \sin\beta` at the
        angle :math:`\beta` to the optical axis.  A phase that rises along x
        moves a trap to larger x because it makes up for the momentum of the
        light, which therefore has the opposite sign.
        '''
        return -self.qx / self._phasePerMomentum

    @cached_property
    def py(self) -> np.ndarray:
        '''Momentum along y of the light from each row.'''
        return self.qy / self._phasePerMomentum

    @property
    def _phasePerMomentum(self) -> float:
        '''Phase of a unit of momentum over a pixel of the camera.'''
        cfactor = self.camerapitch / self.magnification     # [um/pixel]
        return 2. * np.pi / self.wavelength * cfactor

    @cached_property
    def geometry(self) -> Geometry:
        '''The coordinates that a trap makes its structuring field from.'''
        theta = np.arctan2.outer(self.y, self.x)
        qr = np.hypot.outer(self.qprp * self.y, self.qprp * self.x)
        return Geometry(self.shape, theta, qr)

    def toSLM(self, r) -> np.ndarray:
        '''Map a position in the camera plane to the SLM plane.

        Translates to the optical axis, rotates by ``thetac`` and corrects
        the in-plane position for the splay of the beam with depth.

        Parameters
        ----------
        r : array_like
            Position (x, y, z) in the camera plane [pixels], or an array
            of them with the coordinates along the last axis.

        Returns
        -------
        np.ndarray
            Position (x, y, z) in the SLM plane, in the shape of ``r``.

        Notes
        -----
        The depth of a trap is its distance ``z - zc`` from the focal
        plane, and the splay grows with that depth.
        '''
        c, s = (f(np.radians(self.thetac)) for f in (np.cos, np.sin))
        d = np.asarray(r, dtype=float) - (self.xc, self.yc, self.zc)
        dx, dy, dz = d[..., 0], d[..., 1], d[..., 2]
        x, y = c * dx - s * dy, s * dx + c * dy
        fac = 1. / (1. + self.splay * dz)
        return np.stack([x * fac, y * fac, dz], axis=-1)

    def place(self, r) -> Place | None:
        '''Return what the correction of a trap depends on.

        Traps that have the same place have the same correction.  A
        coordinate that makes no difference with this calibration is 0, so
        that traps share a correction if they can: all of them if there is only
        spherical aberration, and those of the same depth if there is only the
        exact lens.

        Parameters
        ----------
        r : array_like
            Position (x, y, z) in the camera plane [pixels].

        Returns
        -------
        tuple[float, float, float] or None
            The position from the center of the aberrations, along the axes
            of the SLM [pixels], or ``None`` for a trap that needs no
            correction.
        '''
        x, y, z = (float(a - b) for a, b in zip(
            r, (self.xc + self.xa, self.yc + self.ya, self.zc), strict=True))
        if self.correct and (self.coma or self.astigmatism
                             or self.fieldcurvature or self.distortion):
            c, s = (float(f(np.radians(self.thetac)))
                    for f in (np.cos, np.sin))
            return c * x - s * y, s * x + c * y, z
        if z and (self.exactlens or (self.correct and self.dspherical)):
            return 0., 0., z
        if self.correct and self.spherical:
            return 0., 0., 0.
        return None

    def phasors(self, r) -> tuple[np.ndarray, np.ndarray]:
        r'''Return the phasors that move a focus to ``r``.

        The field of a focus at ``r`` is the outer product of the two
        vectors: one factor :math:`e^{i\varphi_y(y)}` for each row and one
        factor :math:`e^{i\varphi_x(x)}` for each column.

        Parameters
        ----------
        r : array_like
            Position (x, y, z) in the camera plane [pixels].

        Returns
        -------
        tuple[np.ndarray, np.ndarray]
            The phasor of each row (length ``height``) and of each column
            (length ``width``).

        Notes
        -----
        The phase falls with :math:`y` where it rises with :math:`x`,
        because the image of the camera has its first row at the top and
        the SLM shows the first row of a hologram at the bottom
        (:class:`~QHOT.lib.qslm.QSLM`).
        '''
        rx, ry, rz = self.toSLM(r)
        ex = np.exp(1j * (self.qx * rx + self.qpar * self.x**2 * rz))
        ey = np.exp(1j * (-self.qy * ry + self.qpar * self.y**2 * rz))
        return ey, ex

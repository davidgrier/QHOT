'''The corrections of aberrations undo what the aberrations do.

The aberrations are those of the operator formalism of Gronert et al.  Their
phases are stated here as in the paper, in the focal plane and for a point
source at a height above it, and are independent of the module that is tested,
which works in the plane of the SLM.  Fourier transforms connect the two.
'''
import unittest

import numpy as np

from QHOT.lib.holograms import NumpyBackend, Optics
from QHOT.lib.holograms import reference as ref
from QHOT.lib.traps import TrapSpec

try:
    from patterns import CALIBRATIONS, SHAPE, optics
except ImportError:  # run from the root of the repository
    from tests.patterns import CALIBRATIONS, SHAPE, optics

N = 512
PIXEL = 0.1         # of the camera, in the sample [um]
WAVELENGTH = 1.
N_M = 1.34
NAMES = 'spherical coma astigmatism fieldcurvature distortion'.split()
#: Coefficients that blur a trap a little.
COEFFICIENTS = dict(
    spherical=0.05,
    coma=0.003,
    astigmatism=2e-4,
    fieldcurvature=2e-4,
    distortion=1.5e-5,
)


def instrument(**kwargs) -> Optics:
    '''Return optics whose SLM is the Fourier transform of a focal plane of
    N x N points at a spacing of 0.4 um, which holds momenta up to 1.25.'''
    span = N * 0.4                      # width of the focal plane [um]
    given = dict(
        shape=(N, N),
        wavelength=WAVELENGTH,
        n_m=N_M,
        camerapitch=PIXEL,
        magnification=1.,
        focallength=N_M * span / WAVELENGTH,
        slmpitch=1.,
        scale=1.,
        splay=0.,
        phis=0.,
        xc=0.,
        yc=0.,
        xs=N // 2,
        ys=N // 2,
    )
    return Optics(**{**given, **kwargs})


def illumination(o: Optics) -> np.ndarray:
    '''Return a beam that falls to nothing within the pupil.'''
    p2 = np.add.outer(o.py**2, o.px**2)
    return np.exp(-(p2 / 0.8**2)**4)


def paper(r, r_p, z_p: float, coefficients: dict) -> np.ndarray:
    '''Return the phase of the paper at the points r of the focal plane.

    This is Table 1 for a source at ``r_p``, at the height ``z_p`` upstream of
    the plane, with positions in units of the wavelength, as in pylorenzmie.
    '''
    x, y = r
    dx, dy = x - r_p[0], y - r_p[1]
    s = np.hypot(dx, dy)
    sine = s / np.hypot(s, z_p)
    s = np.where(s == 0., 1., s)
    ux, uy = dx / s, dy / s
    ex, ey = x / WAVELENGTH, y / WAVELENGTH
    along, e2 = ux * ex + uy * ey, ex**2 + ey**2
    p = N_M * sine
    c = {**dict.fromkeys(NAMES, 0.), **coefficients}
    return 2. * np.pi * (4. * c['spherical'] * p**4
                         + 3. * c['coma'] * p**3 * along
                         + 2. * c['astigmatism'] * p**2 * along**2
                         + 2. * c['fieldcurvature'] * p**2 * e2
                         + c['distortion'] * p * e2 * along)


def sharpness(o: Optics, r, coefficients: dict) -> float:
    '''Return how much light an aberrated trap has of that of a perfect one.

    The field that the SLM makes goes to the focal plane, where the
    aberrations act, and back, to be compared with the field of a perfect
    trap: an exact lens and nothing else.
    '''
    light = illumination(o)
    field = light * ref.displacement(r, o) * ref.correction(r, o)
    axis = (np.arange(N) - N // 2) * 0.4                    # [um]
    x, y = np.meshgrid(axis, axis)
    # The light of a pixel has the momentum (px, py): exp(i k0 p.r).
    # The columns run against px, and the rows run with py.
    shift = np.fft.ifftshift
    plane = np.fft.fftshift(np.fft.ifft2(shift(field[:, ::-1])))
    if coefficients:
        place = np.asarray(r) * PIXEL
        plane = plane * np.exp(1j * paper((x, y),
                                          place[:2],
                                          -place[2],
                                          coefficients))
    back = np.fft.fftshift(np.fft.fft2(shift(plane)))[:, ::-1]
    ideal = light * ref.displacement(r, instrument(exactlens=True)) \
        * ref.correction(r, instrument(exactlens=True))
    norm = np.sum(np.abs(ideal)**2) * np.sum(np.abs(back)**2)
    return abs(np.vdot(ideal, back))**2 / norm


class TestTheAberrationsOfThePaper(unittest.TestCase):

    '''A trap that is corrected is sharp although the optics are not.

    The phases of the paper are those of the operators far from the source, so
    a corrected trap is nearly perfect, and the nearer the farther it is from
    the focal plane.  A mistake in the geometry or in a sign would leave the
    same error at any distance.
    '''

    def left(self, name: str, r, scale: float = 1.) -> tuple[float, float]:
        '''Return the error of a trap as it is, and the part of its size that
        is left when the trap is corrected.'''
        wrong = {name: scale * COEFFICIENTS[name]}
        as_is, right = (1. - sharpness(o, r, wrong) for o in (
            instrument(exactlens=True),
            instrument(exactlens=True, correct=True, **wrong)))
        return as_is, np.sqrt(right / as_is)

    def test_each_is_corrected_at_every_place(self):
        # The power of the position in each: a trap twice as far is given a
        # smaller coefficient, so that it is aberrated about as much.
        for name, power in zip(NAMES, (0, 1, 2, 2, 3), strict=True):
            for x, y in ((60., -40.), (-30., -70.)):
                with self.subTest(name, x=x, y=y):
                    error, near = self.left(name, (x, y, -200.))
                    self.assertGreater(error, 0.005)
                    self.assertLess(near, 0.3)
                    error, far = self.left(name,
                                           (2. * x, 2. * y, -400.),
                                           0.5**power)
                    self.assertGreater(error, 0.005)
                    self.assertLess(far, 0.7 * near)

    def test_a_trap_that_is_not_aberrated_is_sharp(self):
        self.assertGreater(
            sharpness(instrument(exactlens=True), (60., -40., -200.), {}),
            0.9999)


class TestTheExactLens(unittest.TestCase):

    def test_it_is_the_phase_of_free_space(self):
        '''Moving the focus is the propagation of each plane wave.'''
        o = instrument(exactlens=True)
        z = 80.
        p2 = np.add.outer(o.py**2, o.px**2)
        inside = p2 < 1.2**2
        k0 = 2. * np.pi / WAVELENGTH
        root = np.sqrt(N_M**2 - p2[inside])
        expected = np.exp(1j * k0 * z * PIXEL * (N_M - root))
        field = ref.displacement((0., 0., z), o) \
            * ref.correction((0., 0., z), o)
        np.testing.assert_allclose(field[inside], expected, atol=1e-9)

    def test_it_changes_nothing_in_the_focal_plane(self):
        o = instrument(exactlens=True, zc=5.)
        self.assertIsNone(o.place((30., 40., 5.)))

    def test_light_that_cannot_reach_the_sample_is_left_alone(self):
        o = instrument(exactlens=True, scale=0.5)
        c = ref.correction((0., 0., 50.), o)
        p2 = np.add.outer(o.py**2, o.px**2)
        self.assertTrue(np.isfinite(c).all())
        np.testing.assert_array_equal(c[p2 > N_M**2], 1.)


class TestTheMomentum(unittest.TestCase):

    def test_it_is_that_of_the_light_that_moves_a_trap(self):
        '''The phase of a trap makes up for the momentum of the light.'''
        o = instrument(phis=10.)
        k0 = 2. * np.pi / WAVELENGTH
        ey, ex = o.phasors((7., -4., 0.))
        np.testing.assert_allclose(ex, np.exp(-1j * k0 * o.px * 7. * PIXEL))
        np.testing.assert_allclose(ey, np.exp(1j * k0 * o.py * 4. * PIXEL))


class TestThePlace(unittest.TestCase):

    '''Traps share a correction when it is the same for them.'''

    def places(self, **kwargs):
        o = optics(**kwargs)
        return [o.place(r) for r in ((10., 5., 0.), (3., 8., 2.),
                                     (30., 9., 2.))]

    def test_nothing_is_corrected_by_default(self):
        self.assertEqual(self.places(), [None] * 3)

    def test_coefficients_do_nothing_while_the_switch_is_off(self):
        self.assertEqual(self.places(**COEFFICIENTS, dspherical=1.),
                         [None] * 3)

    def test_the_switch_does_nothing_without_coefficients(self):
        self.assertEqual(self.places(correct=True), [None] * 3)

    def test_spherical_aberration_is_the_same_for_all(self):
        self.assertEqual(self.places(correct=True, spherical=1.),
                         [(0., 0., 0.)] * 3)

    def test_the_exact_lens_depends_on_the_depth(self):
        self.assertEqual(self.places(exactlens=True),
                         [None, (0., 0., 2.), (0., 0., 2.)])

    def test_spherical_aberration_can_change_with_the_depth(self):
        self.assertEqual(self.places(correct=True, dspherical=1.),
                         [None, (0., 0., 2.), (0., 0., 2.)])

    def test_the_others_depend_on_the_whole_position(self):
        for name in NAMES[1:]:
            with self.subTest(name):
                places = self.places(correct=True, **{name: 1e-3})
                self.assertEqual(len(set(places)), 3)

    def test_it_is_measured_from_the_center_of_the_aberrations(self):
        o = optics(correct=True, coma=1., xa=4., ya=-2., zc=1.)
        self.assertEqual(o.place((o.xc + 4., o.yc - 2., 1.)), (0., 0., 0.))

    def test_the_camera_can_be_rotated(self):
        o = optics(correct=True, coma=1., thetac=90.)
        np.testing.assert_allclose(o.place((o.xc + 3., o.yc, 0.)),
                                   (0., 3., 0.),
                                   atol=1e-12)


def spec(x, y, z=0., phase=0.4) -> TrapSpec:
    return TrapSpec(kind='QTweezer', r=(x, y, z), phase=phase)


class TestTheHologram(unittest.TestCase):

    def test_it_is_the_same_while_the_switches_are_off(self):
        pattern = [spec(10., 12., 3.), spec(40., 30., -2., 2.)]
        for iterations in (0, 3):
            with self.subTest(iterations=iterations):
                np.testing.assert_array_equal(
                    NumpyBackend().hologram(pattern, optics(), iterations),
                    NumpyBackend().hologram(pattern,
                                            optics(**COEFFICIENTS, xa=3.),
                                            iterations))

    def test_a_correction_changes_it(self):
        pattern = [spec(10., 12., 3.)]
        for name in ('exact lens', 'spherical', 'aberrated'):
            with self.subTest(name):
                on = CALIBRATIONS[name]
                off = {**on, 'correct': False, 'exactlens': False}
                self.assertTrue(np.any(
                    ref.hologram(pattern, optics(**on))
                    != ref.hologram(pattern, optics(**off))))


class Counting(NumpyBackend):

    '''A backend that counts the corrections that it makes.'''

    def __init__(self) -> None:
        super().__init__()
        self.made = 0

    def correction(self, optics, place):
        self.made += 1
        return super().correction(optics, place)


class TestTheCorrectionsAreShared(unittest.TestCase):

    def setUp(self):
        self.backend = Counting()

    def test_none_is_made_while_the_switches_are_off(self):
        self.backend.hologram([spec(1., 2., 3.)], optics(**COEFFICIENTS), 2)
        self.assertEqual(self.backend.made, 0)

    def test_one_is_made_for_each_depth(self):
        o = optics(exactlens=True)
        pattern = [spec(x, 5., z) for x in (1., 9., 20.) for z in (0., 2., 4.)]
        self.backend.hologram(pattern, o, 2)
        self.assertEqual(self.backend.made, 2)      # none at z = 0
        self.backend.hologram([spec(x, 7., 2.) for x in (3., 4.)], o)
        self.assertEqual(self.backend.made, 2)      # moved sideways

    def test_those_of_traps_that_have_moved_are_dropped(self):
        o = optics(correct=True, coma=0.01)
        for x in range(10):
            self.backend.hologram([spec(x, 5.), spec(30., 9.)], o, 1)
        self.assertEqual(self.backend.made, 11)
        self.assertEqual(len(self.backend._corrected), 2)

    def test_they_are_made_again_when_the_calibration_changes(self):
        pattern = [spec(3., 5.)]
        h = [self.backend.hologram(pattern,
                                   optics(correct=True, spherical=s, scale=20.))
             for s in (0.05, 0.2)]
        self.assertEqual(self.backend.made, 2)
        self.assertEqual(h[0].shape, SHAPE)
        self.assertTrue(np.any(h[0] != h[1]))


if __name__ == '__main__':
    unittest.main()

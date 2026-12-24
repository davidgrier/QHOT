'''Specification tests for the hologram of a pattern of traps.

The reference (``lib/holograms/reference.py``) is the algorithm as plainly
as it can be written.  These tests state what it must do, and that the
engines of QHOT do the same.
'''
import dataclasses
import unittest

import numpy as np
from qtpy import QtWidgets

from QHOT.lib.holograms import QCGH, Geometry, Optics
from QHOT.lib.holograms import reference as ref
from QHOT.lib.traps import QTrap, QTrapGroup, TrapSpec
from QHOT.traps import QRingTrap, QTweezer, QVortex

try:
    from patterns import (CALIBRATIONS, SHAPE, Composite, group, levels,
                          optics, patterns, tweezer)
except ImportError:  # run from the root of the repository
    from tests.patterns import (CALIBRATIONS, SHAPE, Composite, group,
                                levels, optics, patterns, tweezer)

app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])

class TestOptics(unittest.TestCase):

    def test_is_immutable(self):
        o = optics()
        with self.assertRaises(dataclasses.FrozenInstanceError):
            o.xc = 1.

    def test_from_settings_ignores_unknown_names(self):
        o = Optics.from_settings({'xc': 5., 'nonsense': 1})
        self.assertEqual(o.xc, 5.)

    def test_settings_round_trip(self):
        o = optics(thetac=5.)
        self.assertEqual(Optics.from_settings(o.settings).settings,
                         o.settings)

    def test_agrees_with_cgh_settings(self):
        cgh = QCGH(shape=SHAPE, thetac=7.)
        self.assertEqual({**Optics.from_settings(cgh.settings).settings,
                          'iterations': 0},
                         cgh.settings)

    def test_the_axis_is_at_the_center_of_the_slm(self):
        o = Optics(shape=(48, 64))
        self.assertEqual((o.xs, o.ys), (31.5, 23.5))
        self.assertAlmostEqual(o.x.sum(), 0.)
        self.assertAlmostEqual(o.y.sum(), 0.)

    def test_an_axis_that_is_given_is_kept(self):
        o = Optics(shape=(48, 64), xs=0., ys=-2.)
        self.assertEqual((o.xs, o.ys), (0., -2.))

    def test_moving_a_trap_along_the_axis_does_not_move_it_sideways(self):
        '''The light of the trap has no slope across a centered beam.'''
        o = Optics(shape=(48, 64))
        for phasor in o.phasors((o.xc, o.yc, 40.)):
            np.testing.assert_allclose(phasor, phasor[::-1])

    def test_geometry_is_all_a_trap_gets(self):
        g = optics().geometry
        self.assertIsInstance(g, Geometry)
        self.assertEqual(g.shape, SHAPE)
        self.assertEqual(g.theta.shape, SHAPE)
        self.assertEqual(g.qr.shape, SHAPE)

    def test_splay_follows_the_depth_from_the_focal_plane(self):
        '''The same height above the focal plane splays the same.'''
        for zc in (0., 7., -4.):
            with self.subTest(zc=zc):
                o = optics(zc=zc, splay=0.05)
                x, y, z = o.toSLM((o.xc + 10., o.yc, zc + 5.))
                self.assertAlmostEqual(x, 10. / (1. + 0.05 * 5.))
                self.assertAlmostEqual(z, 5.)

    def test_the_camera_rotates_counterclockwise(self):
        '''A quarter turn takes the x axis to the y axis.'''
        o = optics(thetac=90., splay=0.)
        x, y, z = o.toSLM((o.xc + 10., o.yc, o.zc))
        self.assertAlmostEqual(x, 0.)
        self.assertAlmostEqual(y, 10.)
        self.assertAlmostEqual(z, 0.)

    def test_the_origin_of_the_camera_is_the_optical_axis(self):
        o = optics(thetac=33., zc=4.)
        self.assertTrue(np.allclose(o.toSLM((o.xc, o.yc, o.zc)), 0.))

    def test_depth_is_measured_from_the_focal_plane(self):
        o = optics(zc=4., splay=0.)
        self.assertAlmostEqual(o.toSLM((o.xc, o.yc, 9.))[2], 5.)

    def test_displacement_has_unit_modulus(self):
        ey, ex = optics().phasors((10., 20., 3.))
        self.assertTrue(np.allclose(np.abs(ey), 1.))
        self.assertTrue(np.allclose(np.abs(ex), 1.))

    def test_displacement_shape(self):
        ey, ex = optics().phasors((10., 20., 3.))
        self.assertEqual(ey.shape, (SHAPE[0],))
        self.assertEqual(ex.shape, (SHAPE[1],))


class TestTheOrientation(unittest.TestCase):

    '''The signs that the calibrations of the instruments depend on.'''

    @staticmethod
    def slope(phasor):
        '''Return the phase from one pixel to the next.'''
        return np.angle(phasor[1:] / phasor[:-1])

    def test_the_phase_rises_with_x_and_falls_with_y(self):
        optics = Optics(shape=(48, 64))
        ey, ex = optics.phasors((optics.xc + 5., optics.yc + 5., optics.zc))
        self.assertTrue((self.slope(ex) > 0).all())
        self.assertTrue((self.slope(ey) < 0).all())

    def test_180_degrees_minus_the_tilt_mirrors_x_only(self):
        optics = Optics(shape=(48, 64), phis=8.)
        mirrored = Optics(shape=(48, 64), phis=172.)
        x, y, z = optics.xc + 5., optics.yc + 7., optics.zc + 2.
        here = mirrored.phasors((x, y, z))
        there = optics.phasors((optics.xc - 5., y, z))
        for a, b in zip(here, there, strict=True):
            np.testing.assert_allclose(a, b)


class TestTrapSpec(unittest.TestCase):

    def test_tweezer(self):
        spec = tweezer(1., 2., 3., phase=0.25, amplitude=0.5).spec()
        self.assertEqual(spec.kind, 'QTweezer')
        self.assertEqual(spec.r, (1., 2., 3.))
        self.assertEqual(spec.amplitude, 0.5)
        self.assertEqual(spec.phase, 0.25)
        self.assertEqual(spec.params, ())
        self.assertFalse(spec.isGroup)

    def test_vortex_records_its_charge(self):
        spec = QVortex(r=(1, 2, 3), ell=4, phase=0.).spec()
        self.assertEqual(spec.parameters(), {'ell': 4})

    def test_ring_records_its_radius_and_charge(self):
        spec = QRingTrap(r=(1, 2, 3), radius=7., ell=2, phase=0.).spec()
        self.assertEqual(spec.parameters(), {'ell': 2, 'radius': 7.})

    def test_group_holds_its_members(self):
        inner = group(tweezer(1, 1), QVortex(r=(2, 2, 0), ell=1, phase=0.))
        outer = group(inner, tweezer(3, 3))
        spec = outer.spec()
        self.assertTrue(spec.isGroup)
        self.assertEqual([c.kind for c in spec.children],
                         ['QTrapGroup', 'QTweezer'])
        self.assertEqual([c.kind for c in spec.children[0].children],
                         ['QTweezer', 'QVortex'])

    def test_leaves_at_any_depth(self):
        outer = group(group(tweezer(1, 1), tweezer(2, 2)), tweezer(3, 3))
        self.assertEqual(len(list(outer.spec().leaves())), 3)

    def test_empty_group(self):
        spec = QTrapGroup(r=(0, 0, 0)).spec()
        self.assertTrue(spec.isGroup)
        self.assertEqual(spec.children, ())
        self.assertEqual(list(spec.leaves()), [])

    def test_is_a_snapshot(self):
        trap = tweezer(1., 2., 3.)
        spec = trap.spec()
        trap.r = (9., 9., 9.)
        trap.phase = 2.
        self.assertEqual(spec.r, (1., 2., 3.))
        self.assertEqual(spec.phase, 0.5)

    def test_is_immutable(self):
        spec = tweezer(1., 2.).spec()
        with self.assertRaises(dataclasses.FrozenInstanceError):
            spec.phase = 1.

    def test_equal_by_value_and_hashable(self):
        a = QVortex(r=(1, 2, 3), ell=4, phase=0.5).spec()
        b = QVortex(r=(1, 2, 3), ell=4, phase=0.5).spec()
        self.assertEqual(a, b)
        self.assertEqual(hash(a), hash(b))
        self.assertNotEqual(a, QVortex(r=(1, 2, 3), ell=5, phase=0.5).spec())

    def test_group_equality_includes_members(self):
        a = group(tweezer(1, 1)).spec()
        b = group(tweezer(1, 1)).spec()
        self.assertEqual(a, b)
        b = group(tweezer(1, 2)).spec()
        self.assertNotEqual(a, b)

    def test_every_trap_class_has_a_structuring_field(self):
        o = optics()
        self.assertIsNone(QTweezer.structuringField(o.geometry))
        ell3 = QVortex.structuringField(o.geometry, ell=3)
        self.assertEqual(ell3.shape, SHAPE)
        self.assertTrue(np.allclose(np.abs(ell3), 1.))


class TestTheReference(unittest.TestCase):

    def setUp(self):
        self.o = optics()

    def test_empty_pattern(self):
        h = ref.hologram([], self.o)
        self.assertEqual(h.dtype, np.uint8)
        self.assertEqual(h.shape, SHAPE)
        self.assertTrue((h == 127).all())

    def test_a_tweezer_is_its_displacement(self):
        spec = tweezer(20., 25., 2., phase=0.7).spec()
        expected = np.exp(0.7j) * ref.displacement(spec.r, self.o)
        self.assertTrue(np.allclose(ref.field(spec, self.o), expected))

    def test_a_tweezer_has_no_structure(self):
        self.assertEqual(ref.structure(tweezer(1, 1).spec(), self.o), 1.)

    def test_a_vortex_has_a_helical_structure(self):
        spec = QVortex(r=(20, 20, 0), ell=3, phase=0.).spec()
        expected = np.exp(3j * self.o.geometry.theta)
        self.assertTrue(np.allclose(ref.structure(spec, self.o), expected))

    def test_amplitude_does_not_change_the_phase_of_one_trap(self):
        a = ref.hologram([tweezer(20, 25, amplitude=1.).spec()], self.o)
        b = ref.hologram([tweezer(20, 25, amplitude=7.).spec()], self.o)
        self.assertTrue(np.array_equal(a, b))

    def test_unknown_kind_is_an_error(self):
        with self.assertRaises(KeyError):
            ref.field(TrapSpec(kind='NoSuchTrap', r=(0., 0., 0.)), self.o)

    def test_the_group_own_amplitude_and_phase_are_not_used(self):
        a = group(tweezer(20, 20), tweezer(40, 28, phase=1.))
        b = group(tweezer(20, 20), tweezer(40, 28, phase=1.))
        b.phase, b.amplitude = 2.5, 9.
        self.assertEqual(a.spec(), b.spec())
        self.assertTrue(np.array_equal(
            ref.hologram([a.spec()], self.o),
            ref.hologram([b.spec()], self.o)))


class TestSuperposition(unittest.TestCase):

    '''A group is exactly the superposition of its members.'''

    def setUp(self):
        self.o = optics(splay=0.03, zc=1.)
        self.members = [tweezer(20, 20, 0.), tweezer(40, 28, 2., phase=1.),
                        QVortex(r=(30, 15, -1.), ell=3, phase=0.2),
                        QRingTrap(r=(15, 30, 1.), radius=5., ell=2, phase=0.9)]

    def total(self, pattern):
        return sum(ref.field(s, self.o) for s in pattern)

    def test_group_is_the_sum_of_its_members(self):
        grouped = [group(*self.members).spec()]
        loose = [m.spec() for m in self.members]
        self.assertTrue(np.allclose(self.total(grouped), self.total(loose)))

    def test_nesting_does_not_matter(self):
        a, b, c, d = self.members
        flat = [m.spec() for m in self.members]
        nested = [group(group(a, b), group(c, group(d))).spec()]
        self.assertTrue(np.allclose(self.total(nested), self.total(flat)))

    def test_holograms_agree_to_rounding(self):
        a = ref.hologram([group(*self.members).spec()], self.o)
        b = ref.hologram([m.spec() for m in self.members], self.o)
        self.assertLessEqual(levels(a, b).max(), 1)

    def test_a_group_may_be_empty(self):
        spec = QTrapGroup(r=(10., 10., 0.)).spec()
        self.assertTrue((ref.field(spec, self.o) == 0).all())


class TestOptimize(unittest.TestCase):

    '''Each trap gets the light that it is designed to have.'''

    def setUp(self):
        self.o = Optics(shape=(128, 128), xc=0., yc=0.)
        phases = np.random.default_rng(3).uniform(0., 2. * np.pi, 25)
        self.grid = [tweezer(40. * (n % 5 - 2), 40. * (n // 5 - 2), 0., p).spec()
                     for n, p in enumerate(phases)]
        self.mixed = [
            tweezer(-60., -50., 0., 0.3).spec(),
            tweezer(70., -40., 5., 1.9, amplitude=2.).spec(),
            QVortex(r=(-60., 70., 0.), ell=3, phase=4.).spec(),
            QRingTrap(r=(60., 70., 0.), radius=20., ell=2, phase=5.).spec(),
        ]

    def spread(self, pattern, iterations):
        '''The variation of the light, relative to the design.'''
        h = ref.hologram(pattern, self.o, iterations)
        design = np.array([u.amplitude**2 for s in pattern for u in s.units()])
        share = ref.light(h, pattern, self.o) / design
        return share.std() / share.mean()

    def test_one_trap_gets_all_the_light(self):
        for spec in (tweezer(20., 30., 4.).spec(),
                     QVortex(r=(20., 30., 4.), ell=5, phase=1.).spec()):
            with self.subTest(kind=spec.kind):
                h = ref.hologram([spec], self.o)
                (share,) = ref.light(h, [spec], self.o)
                self.assertAlmostEqual(share, 1., places=3)

    def test_there_is_no_light_where_there_is_no_trap(self):
        h = ref.hologram([tweezer(0., 0.).spec()], self.o)
        (share,) = ref.light(h, [tweezer(80., 60.).spec()], self.o)
        self.assertLess(share, 1e-3)

    def test_the_light_of_a_trap_does_not_depend_on_its_amplitude(self):
        '''It is measured, not designed: also where none is wanted.'''
        h = ref.hologram(self.mixed, self.o)
        for amplitude in (0., 1., 3.):
            with self.subTest(amplitude=amplitude):
                there = tweezer(-60., -50., 0., amplitude=amplitude).spec()
                (share,) = ref.light(h, [there], self.o)
                self.assertGreater(share, 0.05)

    def test_no_iterations_is_the_superposition(self):
        a = ref.optimize(self.mixed, self.o, 0)
        design = [a for s in self.mixed for _, a in s.components()]
        np.testing.assert_allclose(a, design)

    def test_a_grid_becomes_even(self):
        self.assertGreater(self.spread(self.grid, 0), 0.1)
        self.assertLess(self.spread(self.grid, 30), 0.02)

    def test_every_kind_of_trap_gets_its_share(self):
        self.assertGreater(self.spread(self.mixed, 0), 0.05)
        self.assertLess(self.spread(self.mixed, 30), 0.02)

    def test_groups_do_not_matter(self):
        members = [tweezer(-60., -50., 0., 0.3), tweezer(70., -40., 5., 1.9),
                   tweezer(10., 60., 0., 4.)]
        loose = [m.spec() for m in members]
        np.testing.assert_allclose(
            ref.optimize([group(*members).spec()], self.o, 3),
            ref.optimize(loose, self.o, 3))

    def composite(self, **kwargs):
        '''Three spots close enough to interfere, with phases by design.'''
        c = Composite(r=(0., 0., 0.), **kwargs)
        c.addTrap([tweezer(-6., 0., 0., 0.), tweezer(0., 0., 0., 2., amplitude=2.),
                   group(tweezer(6., 0., 0., 4.))])
        return c

    def test_the_members_of_a_composite_keep_their_relative_phases(self):
        '''The field of the pattern has the composite in it as designed.'''
        spec = self.composite(phase=1.).spec()
        alone = ref.field(spec, self.o)
        modes, _ = ref._modes([*self.mixed, spec], self.o)
        a = ref.optimize([*self.mixed, spec], self.o, 5)
        self.assertEqual(len(a), len(self.mixed) + 1)
        ratio = a[-1] * modes[-1] / alone
        np.testing.assert_allclose(ratio, ratio[0, 0])

    def test_a_composite_gets_the_light_of_its_members_together(self):
        spec = self.composite(phase=1., amplitude=0.7).spec()
        pattern = [*self.mixed, spec]
        design = [u.amplitude**2 for s in self.mixed for u in s.units()]
        design.append(np.mean(np.abs(ref.field(spec, self.o))**2))
        share = ref.light(ref.hologram(pattern, self.o, 30), pattern, self.o)
        share /= design
        self.assertLess(share.std() / share.mean(), 0.02)

    def test_a_composite_in_a_group_is_still_one_trap(self):
        c, t = self.composite(phase=1.), tweezer(60., 60., 0., 1.)
        loose = [c.spec(), t.spec()]
        np.testing.assert_allclose(
            ref.optimize([group(c, t).spec()], self.o, 3),
            ref.optimize(loose, self.o, 3))

    def test_a_composite_may_be_empty(self):
        a = ref.optimize([*self.mixed, Composite().spec()], self.o, 2)
        self.assertEqual(a[-1], 0.)
        self.assertTrue(np.isfinite(a).all())

    def test_traps_in_the_same_place_do_not_spoil_the_others(self):
        '''They cannot have different amounts of light, so this never ends.'''
        pattern = [*self.mixed, tweezer(0., 0., amplitude=1.).spec(),
                   tweezer(0., 0., phase=2., amplitude=3.).spec()]
        a = ref.optimize(pattern, self.o, 100)
        self.assertTrue(np.isfinite(a).all())
        design = np.array([u.amplitude for s in pattern for u in s.units()])
        weight = np.abs(a) / design
        self.assertGreaterEqual(weight.min(), 1. / ref.LIMIT - 1e-9)
        self.assertLessEqual(weight.max(), ref.LIMIT + 1e-9)

    def test_a_trap_without_light_is_left_alone(self):
        dark = [tweezer(0., 0., amplitude=0.).spec(),
                QRingTrap(r=(20., 0., 0.), radius=0., ell=2, phase=0.).spec()]
        a = ref.optimize([*self.mixed, *dark], self.o, 5)
        self.assertTrue(np.isfinite(a).all())
        self.assertEqual(a[-2], 0.)
        np.testing.assert_allclose(a[:-2], ref.optimize(self.mixed, self.o, 5))

    def test_nothing_to_optimize(self):
        for pattern in ([], [tweezer(0., 0., amplitude=0.).spec()]):
            with self.subTest(traps=len(pattern)):
                h = ref.hologram(pattern, self.o, 5)
                self.assertTrue((h == 127).all())


class TestPlainGroupsAndComposites(unittest.TestCase):

    '''Plain groups have no amplitude of their own; composites do.'''

    def setUp(self):
        self.o = optics()

    def members(self):
        return [tweezer(20, 20, amplitude=2.), tweezer(40, 28, phase=1.),
                QVortex(r=(30, 15, 0), ell=2, phase=0.3, amplitude=0.5)]

    def test_a_plain_group_has_unit_amplitude_and_no_phase(self):
        spec = group(*self.members()).spec()
        self.assertEqual((spec.amplitude, spec.phase), (1., 0.))

    def test_a_plain_group_has_nothing_to_edit_but_its_position(self):
        self.assertEqual(sorted(QTrapGroup().properties), ['x', 'y', 'z'])

    def test_a_plain_group_does_not_save_an_amplitude(self):
        d = group(*self.members()).toDict()
        self.assertNotIn('amplitude', d)
        self.assertNotIn('phase', d)

    def test_older_files_with_a_group_amplitude_still_load(self):
        d = {'type': 'QTrapGroup', 'x': 1., 'y': 2., 'z': 0.,
             'amplitude': 3., 'phase': 1.5, 'children': []}
        spec = QTrapGroup.fromDict(d).spec()
        self.assertEqual((spec.amplitude, spec.phase), (1., 0.))

    def test_setting_it_anyway_changes_nothing(self):
        a, b = group(*self.members()), group(*self.members())
        b.amplitude, b.phase = 9., 2.5
        self.assertEqual(a.spec(), b.spec())

    def test_a_member_means_the_same_in_a_group_as_alone(self):
        alone = [m.spec() for m in self.members()]
        grouped = group(*self.members()).spec()
        total = sum(ref.field(s, self.o) for s in alone)
        self.assertTrue(np.allclose(ref.field(grouped, self.o), total))

    def test_a_composite_has_an_amplitude_and_a_phase_to_edit(self):
        self.assertEqual(sorted(Composite().properties),
                         ['amplitude', 'phase', 'x', 'y', 'z'])

    def test_a_composite_records_its_own(self):
        c = Composite(r=(32., 24., 0.), amplitude=3., phase=0.7)
        c.addTrap(self.members())
        spec = c.spec()
        self.assertEqual((spec.amplitude, spec.phase), (3., 0.7))
        self.assertTrue(spec.isGroup)

    def test_a_composite_scales_the_superposition_of_its_members(self):
        c = Composite(r=(32., 24., 0.), amplitude=3., phase=0.7)
        c.addTrap(self.members())
        total = sum(ref.field(m.spec(), self.o) for m in self.members())
        self.assertTrue(np.allclose(ref.field(c.spec(), self.o),
                                    3. * np.exp(0.7j) * total))

    def test_a_composite_mixes_with_other_traps_by_amplitude(self):
        other = tweezer(10, 40, phase=0.2).spec()
        weak, strong = (Composite(r=(32., 24., 0.), amplitude=a, phase=0.)
                        for a in (0.2, 5.))
        for c in (weak, strong):
            c.addTrap(self.members()[:2])
        def near(c):
            return ref.hologram([c.spec(), other], self.o)
        self.assertFalse(np.array_equal(near(weak), near(strong)))

    def test_the_phase_of_a_composite_shifts_its_hologram(self):
        shifts = []
        for phase in (0., 1.2):
            c = Composite(r=(32., 24., 0.), amplitude=1., phase=phase)
            c.addTrap(self.members())
            shifts.append(ref.hologram([c.spec()], self.o))
        d = (shifts[1].astype(int) - shifts[0].astype(int)) % 256
        expected = round(1.2 * 128. / np.pi)
        wrapped = np.minimum(np.abs(d - expected), 256 - np.abs(d - expected))
        self.assertLessEqual(wrapped.max(), 2)


class TestRelocation(unittest.TestCase):

    '''The structure of a group does not change when the group moves.'''

    def members(self, dx, dy, dz, spread):
        return [tweezer(20 + dx, 20 + dy, 0. + dz),
                tweezer(40 + dx, 28 + dy, spread + dz, phase=1.),
                QVortex(r=(30 + dx, 15 + dy, dz), ell=3, phase=0.2)]

    def structure(self, o, dx, dy, dz, spread):
        g = group(*self.members(dx, dy, dz, spread),
                  r=(30. + dx, 21. + dy, dz))
        return ref.structure(g.spec(), o)

    def test_rigid_motion_leaves_the_structure_alone(self):
        o = optics(splay=0.)
        s0 = self.structure(o, 0, 0, 0, spread=2.)
        for move in ((5., -3., 0.), (0., 0., 4.), (-7., 6., -2.)):
            with self.subTest(move=move):
                self.assertTrue(np.allclose(
                    self.structure(o, *move, spread=2.), s0))

    def test_splay_with_uniform_depth_leaves_it_alone_too(self):
        '''Members at one depth are scaled alike, so they stay put.'''
        o = optics(splay=0.03)
        s0 = self.structure(o, 0, 0, 0, spread=0.)
        self.assertTrue(np.allclose(
            self.structure(o, 5., -3., 0., spread=0.), s0))

    def test_splay_with_spread_in_depth_does_not(self):
        '''Then a cached structure would be stale: it must be rebuilt.'''
        o = optics(splay=0.03)
        s0 = self.structure(o, 0, 0, 0, spread=6.)
        moved = self.structure(o, 8., -5., 0., spread=6.)
        self.assertFalse(np.allclose(moved, s0, atol=1e-3))


if __name__ == '__main__':
    unittest.main()

'''The pattern of an overlay describes the traps as they are.

Whatever is done to the traps, as the user does it, ``overlay.pattern()``
must be the traps as they are afterwards.  The expected pattern is
described here through the public interface of the traps, independently
of ``QTrap.spec()``, and the hologram made from the pattern must be the
hologram of the traps put where they are.
'''
import unittest
from unittest.mock import patch

import numpy as np
from qtpy import QtCore, QtTest, QtWidgets

from QHOT.lib.holograms import NumpyBackend
from QHOT.lib.holograms import reference as ref
from QHOT.lib.traps import QTrapGroup, QTrapOverlay, TrapSpec
from QHOT.traps import QRingTrap, QTweezer, QVortex

try:
    from patterns import SHAPE, group, levels, optics, tweezer
except ImportError:  # run from the root of the repository
    from tests.patterns import SHAPE, group, levels, optics, tweezer

app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def describe(trap) -> TrapSpec:
    '''Describe a trap through its public interface.'''
    params = tuple(sorted((name, getattr(trap, name))
                          for name in trap.structureParams))
    if isinstance(trap, QTrapGroup):
        weight = (dict(amplitude=trap.amplitude, phase=trap.phase)
                  if trap.composite else {})
        return TrapSpec(
            kind=type(trap).__name__,
            r=(trap.x, trap.y, trap.z),
            children=tuple(describe(c) for c in trap),
            isGroup=True,
            composite=trap.composite,
            **weight,
        )
    return TrapSpec(
        kind=type(trap).__name__,
        r=(trap.x, trap.y, trap.z),
        amplitude=trap.amplitude,
        phase=trap.phase,
        params=params,
    )


def make_group():
    return group(
        tweezer(20, 20),
        tweezer(40, 20),
        QVortex(r=(30, 30, 0), ell=3, phase=0.7),
        QRingTrap(r=(30, 15, 0), radius=5., ell=2, phase=0.2),
        r=(30., 24., 0.),
    )


class PatternCase(unittest.TestCase):

    def setUp(self):
        # A trap that is added without a phase has a random one.  The sum
        # of the fields of two traps cancels along lines, and next to a
        # pixel on a line the phase is the rounding of a tiny number: the
        # backend (float32) and the reference (float64) then differ by
        # several levels (about 1 pair of phases in 700, on any Python), so
        # the phases of these tests are the same in every run.
        np.random.seed(2026)
        self.overlay = QTrapOverlay()
        self.backend = NumpyBackend()
        self.signals = QtTest.QSignalSpy(self.overlay.patternChanged)
        self.seen = (self.overlay.pattern(), len(self.signals))

    def check(self):
        '''The pattern is the traps, and makes the hologram of the traps.

        Whenever the pattern is not what it was at the last check, the
        overlay has said so: whatever follows the overlay, as the CGH
        does, would otherwise show a hologram that is out of date.
        '''
        pattern = self.overlay.pattern()
        before, count = self.seen
        if pattern != before:
            self.assertGreater(
                len(self.signals),
                count,
                'the pattern changed in silence',
            )
        self.seen = (pattern, len(self.signals))
        expected = tuple(describe(t) for t in self.overlay)
        self.assertEqual(pattern, expected)
        o = optics()
        self.assertLessEqual(
            levels(self.backend.hologram(pattern, o),
                   ref.hologram(expected, o)).max(), 1)

    def breakAt(self, leaf):
        '''Detach a trap from its group, as a click on it would.'''
        with patch.object(self.overlay, 'trapAt', return_value=leaf):
            return self.overlay.gestures.breakGroup(QtCore.QPointF(leaf.x, leaf.y))


class TestSingleTraps(PatternCase):

    def test_empty(self):
        self.check()

    def test_add_and_change(self):
        a = tweezer(10, 12)
        self.overlay.addTrap(a)
        self.check()
        a.r = (20, 5, 3)
        self.check()
        a.x = 30
        self.check()
        a.amplitude = 0.4
        self.check()
        a.phase = 2.
        self.check()

    def test_the_pattern_is_a_snapshot(self):
        a = tweezer(10, 12)
        self.overlay.addTrap(a)
        before = self.overlay.pattern()
        a.r = (50., 40., 2.)
        self.assertEqual(before[0].r, (10., 12., 0.))
        self.assertNotEqual(self.overlay.pattern(), before)

    def test_several_traps(self):
        for n in range(5):
            self.overlay.addTrap(tweezer(5 + 8 * n, 10 + 3 * n, n))
        self.check()

    def test_remove(self):
        a, b = tweezer(10, 12), tweezer(30, 20)
        self.overlay.addTrap([a, b])
        self.overlay.removeTrap(a)
        self.check()
        self.assertEqual(len(self.overlay.pattern()), 1)

    def test_clear(self):
        self.overlay.addTrap([tweezer(10, 12), tweezer(30, 20)])
        self.overlay.clearTraps()
        self.assertEqual(self.overlay.pattern(), ())
        self.check()

    def test_undo_and_redo(self):
        self.overlay.addTweezer(20., 15.)
        self.overlay.addTweezer(40., 25.)
        self.check()
        self.overlay._undoStack.undo()
        self.check()
        self.assertEqual(len(self.overlay.pattern()), 1)
        self.overlay._undoStack.redo()
        self.check()
        self.assertEqual(len(self.overlay.pattern()), 2)

    def test_structure_follows_the_parameters(self):
        v = QVortex(r=(20, 20, 0), ell=3, phase=0.3)
        ring = QRingTrap(r=(40, 28, 0), radius=6., ell=2, phase=0.1)
        self.overlay.addTrap([v, ring])
        self.check()
        v.ell = 7
        ring.radius = 9.
        ring.ell = 4
        self.check()
        self.assertEqual(self.overlay.pattern()[0].parameters(), {'ell': 7})


class TestGroups(PatternCase):

    def setUp(self):
        super().setUp()
        self.group = make_group()
        self.overlay.addTrap(self.group)

    def test_group(self):
        self.check()

    def test_translate(self):
        self.group.r = (35., 28., 1.)
        self.check()
        self.group.r = (10., 10., 0.)
        self.check()

    def test_the_members_move_with_the_group(self):
        before = [s.r for s in self.overlay.pattern()[0].leaves()]
        self.group.r = (40., 34., 0.)
        after = [s.r for s in self.overlay.pattern()[0].leaves()]
        for old, new in zip(before, after):
            self.assertAlmostEqual(new[0] - old[0], 10.)
            self.assertAlmostEqual(new[1] - old[1], 10.)

    def test_member_moved(self):
        self.group.traps[0].x = 25.
        self.check()
        self.group.r = (35., 28., 0.)
        self.group.traps[1].y = 11.
        self.check()

    def test_member_structure_changed(self):
        self.group.traps[2].ell = 6
        self.group.traps[3].radius = 8.
        self.check()

    def test_rotate(self):
        snapshot = self.group.snapshot()
        for angle in (0.3, 0.6, 1.1):
            self.group.rotate(angle, snapshot)
            self.check()

    def test_rotation_turns_the_members_about_the_group(self):
        snapshot = self.group.snapshot()
        self.group.rotate(np.pi / 2, snapshot)
        leaf = next(s for s in self.overlay.pattern()[0].leaves()
                    if s.kind == 'QTweezer')
        self.assertAlmostEqual(leaf.r[0], 30. + (24. - 20.), places=5)

    def test_remove_group(self):
        self.overlay.removeTrap(self.group)
        self.assertEqual(self.overlay.pattern(), ())

    def test_nested(self):
        inner = group(tweezer(8, 36), tweezer(12, 38), r=(10., 37., 0.))
        outer = group(inner, tweezer(55, 20, 0., 1.4), r=(40., 28., 0.))
        self.overlay.addTrap(outer)
        self.check()
        outer.r = (45., 28., 0.)
        self.check()
        inner.r = (12., 30., 0.)
        self.check()
        inner.traps[0].x = 5.
        self.check()

    def test_break_a_trap_out_of_a_group(self):
        leaf = self.group.traps[0]
        self.assertTrue(self.breakAt(leaf))
        self.assertNotIsInstance(leaf.parent(), QTrapGroup)
        self.check()
        leaf.x = 22.
        self.group.r = (33., 26., 0.)
        self.check()

    def test_break_a_subgroup_out_of_a_nested_group(self):
        self.overlay.removeTrap(self.group)
        inner = group(tweezer(8, 36), tweezer(12, 38), r=(10., 37., 0.))
        outer = group(
            inner,
            tweezer(55, 20, 0., 1.4),
            tweezer(58, 24, 0., 0.9),
            r=(50., 30., 0.),
        )
        self.overlay.addTrap(outer)
        self.check()
        self.assertTrue(self.breakAt(inner.traps[0]))
        self.assertIs(inner.parent(), self.overlay)
        self.check()
        outer.r = (40., 20., 0.)
        self.check()

    def test_break_three_levels(self):
        self.overlay.removeTrap(self.group)
        inner = group(tweezer(8, 36), tweezer(12, 38), r=(10., 37., 0.))
        middle = group(inner, tweezer(30, 40, 0., 0.8), r=(25., 38., 0.))
        top = group(middle, tweezer(55, 20, 0., 1.4), r=(50., 30., 0.))
        self.overlay.addTrap(top)
        self.check()
        leftover = middle.traps[1]
        self.assertTrue(self.breakAt(inner.traps[0]))
        # middle is left with one trap, which takes its place in top
        self.assertIsNone(middle.parent())
        self.assertIs(leftover.parent(), top)
        self.assertIs(inner.parent(), self.overlay)
        self.check()
        top.r = (44., 26., 0.)
        self.check()


class TestPatternChanged(PatternCase):

    def emitted(self, operation) -> bool:
        count = len(self.signals)
        operation()
        return len(self.signals) > count

    def test_adding_a_trap(self):
        self.assertTrue(self.emitted(lambda: self.overlay.addTrap(
            tweezer(10, 12))))

    def test_removing_a_trap(self):
        a = tweezer(10, 12)
        self.overlay.addTrap(a)
        self.assertTrue(self.emitted(lambda: self.overlay.removeTrap(a)))

    def test_clearing_the_traps(self):
        self.overlay.addTrap(tweezer(10, 12))
        self.assertTrue(self.emitted(self.overlay.clearTraps))

    def test_changing_a_trap(self):
        a = tweezer(10, 12)
        self.overlay.addTrap(a)
        for name, value in (('x', 20.), ('amplitude', 0.5), ('phase', 1.)):
            with self.subTest(name):
                self.assertTrue(self.emitted(
                    lambda n=name, v=value: setattr(a, n, v)))

    def test_changing_the_structure_of_a_trap(self):
        v = QVortex(r=(20., 20., 0.), phase=0., ell=3)
        r = QRingTrap(r=(30., 20., 0.), phase=0., ell=2, radius=5.)
        self.overlay.addTrap([v, r])
        self.assertTrue(self.emitted(lambda: setattr(v, 'ell', 4)))
        self.assertTrue(self.emitted(lambda: setattr(r, 'radius', 9.)))

    def test_moving_a_group(self):
        g = make_group()
        self.overlay.addTrap(g)
        self.assertTrue(self.emitted(lambda: setattr(g, 'r', (40., 30., 0.))))

    def test_undoing_and_redoing(self):
        self.overlay.addTweezer(10., 12.)
        stack = self.overlay.undoStack
        self.assertTrue(self.emitted(stack.undo))
        self.assertEqual(self.overlay.pattern(), ())
        self.assertTrue(self.emitted(stack.redo))
        self.assertEqual(len(self.overlay.pattern()), 1)

    def test_a_removed_trap_is_no_longer_followed(self):
        a = tweezer(10, 12)
        self.overlay.addTrap(a)
        self.overlay.removeTrap(a)
        self.assertFalse(self.emitted(lambda: setattr(a, 'x', 30.)))

    def test_a_removed_group_is_no_longer_followed(self):
        g = make_group()
        member = g.traps[0]
        self.overlay.addTrap(g)
        self.overlay.removeTrap(g)
        self.assertFalse(self.emitted(lambda: setattr(g, 'r', (1., 2., 0.))))
        self.assertFalse(self.emitted(lambda: setattr(member, 'x', 5.)))

    def test_a_trap_that_is_added_again_is_followed_once(self):
        a = tweezer(10, 12)
        for _ in range(3):
            self.overlay.addTrap(a)
            self.overlay.removeTrap(a)
        self.overlay.addTrap(a)
        count = len(self.signals)
        a.x = 33.
        self.assertEqual(len(self.signals) - count, 1)


if __name__ == '__main__':
    unittest.main()

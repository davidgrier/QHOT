'''Unit tests for lib/traps/commands.py.'''
import sys
import unittest
import numpy as np
from qtpy import QtCore, QtTest, QtWidgets
from QHOT.lib.traps.qtrap import QTrap
from QHOT.lib.traps.qtrapgroup import QTrapGroup
from QHOT.lib.traps.qtrapoverlay import QTrapOverlay
from QHOT.lib.traps.commands import (
    AddTrapCommand, RemoveTrapCommand,
    MoveCommand, RotateCommand, WheelCommand,
    LockCommand, PropertyCommand, QUndoStack)
from QHOT.lib.traps.qtrapwidget import QTrapWidget
from QHOT.traps.qletterarray import QLetterArray
from QHOT.traps.qtextarray import QTextArray
from QHOT.traps.qtraparray import QTrapArray
from QHOT.traps.qtweezer import QTweezer


app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(sys.argv)


def make_overlay():
    return QTrapOverlay()


class TestPropertyCommand(unittest.TestCase):

    def setUp(self):
        self.overlay = make_overlay()
        self.stack = self.overlay.undoStack
        self.trap = QTweezer(r=(10., 20., 0.))
        self.overlay.addTrap(self.trap)
        self.stack.clear()

    def test_an_edit_sets_the_property_and_undo_sets_it_back(self):
        self.overlay.editTrap(self.trap, 'x', 55.)
        self.assertEqual(self.trap.x, 55.)
        self.stack.undo()
        self.assertEqual(self.trap.x, 10.)
        self.stack.redo()
        self.assertEqual(self.trap.x, 55.)

    def test_the_undo_menu_says_what_was_edited(self):
        self.overlay.editTrap(self.trap, 'amplitude', 0.5)
        self.assertEqual(self.stack.undoText(), 'Edit amplitude')

    def test_an_edit_that_changes_nothing_is_not_a_step(self):
        self.overlay.editTrap(self.trap, 'x', 10.)
        self.assertEqual(self.stack.count(), 0)

    def test_editing_a_group_and_undoing_puts_the_members_back(self):
        group = QTrapGroup(r=(100., 100., 0.))
        group.addTrap([QTweezer(r=(90., 100., 0.)),
                       QTweezer(r=(110., 100., 0.))])
        self.overlay.addTrap(group)
        self.stack.clear()
        before = [leaf.r.copy() for leaf in group.leaves()]
        self.overlay.editTrap(group, 'x', 200.)
        self.assertEqual(next(group.leaves()).x, 190.)
        self.stack.undo()
        for leaf, r in zip(group.leaves(), before):
            np.testing.assert_allclose(leaf.r, r)

    def test_undoing_a_reshape_gives_the_mask_back(self):
        from QHOT.traps.qtraparray import QTrapArray
        mask = np.array([[True, False, True], [True, True, False]])
        array = QTrapArray(r=(100., 100., 0.), shape=(2, 3), mask=mask)
        self.overlay.addTrap(array)
        self.stack.clear()
        self.overlay.editTrap(array, 'nx', 4.)
        self.assertIsNone(array.mask)
        self.stack.undo()
        self.assertEqual(array.shape, (2, 3))
        np.testing.assert_array_equal(array.mask, mask)
        self.assertEqual(len(list(array.leaves())), 4)

    def test_undoing_a_change_of_separation_keeps_the_mask(self):
        from QHOT.traps.qtraparray import QTrapArray
        mask = np.array([[True, False], [True, True]])
        array = QTrapArray(r=(100., 100., 0.), shape=(2, 2), mask=mask)
        self.overlay.addTrap(array)
        self.stack.clear()
        self.overlay.editTrap(array, 'separation', 80.)
        self.stack.undo()
        self.assertEqual(array.separation, 50.)
        np.testing.assert_array_equal(array.mask, mask)


class TestAddTrapCommand(unittest.TestCase):

    def setUp(self):
        self.overlay = make_overlay()
        self.stack = self.overlay._undoStack
        self.stack.push(AddTrapCommand(self.overlay,
                                       QTweezer(r=(3., 7., 0.))))

    def test_redo_adds_trap(self):
        self.assertEqual(len(list(self.overlay.leaves())), 1)

    def test_trap_is_tweezer(self):
        self.assertIsInstance(next(self.overlay.leaves()), QTweezer)

    def test_trap_position(self):
        trap = next(self.overlay.leaves())
        self.assertAlmostEqual(trap.x, 3.)
        self.assertAlmostEqual(trap.y, 7.)

    def test_trap_added_signal(self):
        overlay = make_overlay()
        received = []
        overlay.trapAdded.connect(received.append)
        overlay._undoStack.push(AddTrapCommand(overlay, QTrap()))
        self.assertEqual(len(received), 1)

    def test_undo_removes_trap(self):
        self.stack.undo()
        self.assertEqual(len(list(self.overlay.leaves())), 0)

    def test_undo_emits_trap_removed(self):
        received = []
        self.overlay.trapRemoved.connect(received.append)
        self.stack.undo()
        self.assertEqual(len(received), 1)

    def test_redo_after_undo_restores_trap(self):
        self.stack.undo()
        self.stack.redo()
        self.assertEqual(len(list(self.overlay.leaves())), 1)

    def test_repeated_undo_redo_cycle(self):
        for _ in range(3):
            self.stack.undo()
            self.assertEqual(len(list(self.overlay.leaves())), 0)
            self.stack.redo()
            self.assertEqual(len(list(self.overlay.leaves())), 1)


class TestRemoveTrapCommand(unittest.TestCase):

    def setUp(self):
        self.overlay = make_overlay()
        self.stack = self.overlay._undoStack
        self.trap = QTrap(r=(5., 5., 0.), phase=0.)
        self.overlay.addTrap(self.trap)
        self.stack.push(RemoveTrapCommand(self.overlay, self.trap))

    def test_redo_removes_trap(self):
        self.assertNotIn(self.trap, list(self.overlay.leaves()))

    def test_trap_removed_signal_emitted(self):
        overlay = make_overlay()
        trap = QTrap(r=(1., 1., 0.), phase=0.)
        overlay.addTrap(trap)
        received = []
        overlay.trapRemoved.connect(received.append)
        overlay._undoStack.push(RemoveTrapCommand(overlay, trap))
        self.assertEqual(len(received), 1)

    def test_undo_adds_trap_back(self):
        self.stack.undo()
        self.assertIn(self.trap, list(self.overlay.leaves()))

    def test_undo_emits_trap_added(self):
        received = []
        self.overlay.trapAdded.connect(received.append)
        self.stack.undo()
        self.assertEqual(len(received), 1)

    def test_redo_after_undo_removes_again(self):
        self.stack.undo()
        self.stack.redo()
        self.assertNotIn(self.trap, list(self.overlay.leaves()))

    def test_repeated_undo_redo_cycle(self):
        for _ in range(3):
            self.stack.undo()
            self.assertIn(self.trap, list(self.overlay.leaves()))
            self.stack.redo()
            self.assertNotIn(self.trap, list(self.overlay.leaves()))


class TestMoveCommand(unittest.TestCase):

    def setUp(self):
        self.trap = QTrap(r=(1., 2., 0.), phase=0.)
        self.origin = self.trap._r.copy()
        self.trap.r = (4., 5., 0.)
        self.cmd = MoveCommand(self.trap, self.origin)
        self.stack = self.trap._undoStack = QUndoStack()
        self.stack.push(self.cmd)

    def test_first_redo_is_noop(self):
        np.testing.assert_array_almost_equal(self.trap._r, [4., 5., 0.])

    def test_undo_restores_origin(self):
        self.stack.undo()
        np.testing.assert_array_almost_equal(self.trap._r, [1., 2., 0.])

    def test_redo_after_undo_restores_destination(self):
        self.stack.undo()
        self.stack.redo()
        np.testing.assert_array_almost_equal(self.trap._r, [4., 5., 0.])

    def test_undo_emits_changed(self):
        received = []
        self.trap.changed.connect(lambda: received.append(1))
        self.stack.undo()
        self.assertTrue(len(received) > 0)

    def test_text(self):
        self.assertEqual(self.cmd.text(), 'Move trap')


class TestRotateCommand(unittest.TestCase):

    def setUp(self):
        self.t1 = QTweezer(r=(4., 0., 0.))
        self.t2 = QTweezer(r=(-4., 0., 0.))
        self.group = QTrapGroup(r=(0., 0., 0.))
        self.group.addTrap([self.t1, self.t2])
        self.snapshot_before = self.group.snapshot()
        self.group.rotate(np.pi / 2., self.snapshot_before)
        self.cmd = RotateCommand(self.group, self.snapshot_before)
        self.stack = QUndoStack()
        self.stack.push(self.cmd)

    def test_first_redo_is_noop(self):
        self.assertAlmostEqual(self.t1._r[0], 0., places=5)
        self.assertAlmostEqual(self.t1._r[1], 4., places=5)

    def test_undo_restores_original_positions(self):
        self.stack.undo()
        self.assertAlmostEqual(self.t1._r[0], 4., places=5)
        self.assertAlmostEqual(self.t1._r[1], 0., places=5)

    def test_redo_after_undo_restores_rotated_positions(self):
        self.stack.undo()
        self.stack.redo()
        self.assertAlmostEqual(self.t1._r[0], 0., places=5)
        self.assertAlmostEqual(self.t1._r[1], 4., places=5)

    def test_text(self):
        self.assertEqual(self.cmd.text(), 'Rotate group')


class TestWheelCommand(unittest.TestCase):

    def setUp(self):
        self.trap = QTrap(r=(0., 0., 10.), phase=0.)
        self.trap._r[2] += 1.
        self.cmd = WheelCommand(self.trap, 1.)
        self.stack = QUndoStack()
        self.stack.push(self.cmd)

    def test_first_redo_is_noop(self):
        self.assertAlmostEqual(self.trap.z, 11.)

    def test_undo_reverses_scroll(self):
        self.stack.undo()
        self.assertAlmostEqual(self.trap.z, 10.)

    def test_redo_after_undo_reapplies(self):
        self.stack.undo()
        self.stack.redo()
        self.assertAlmostEqual(self.trap.z, 11.)

    def test_text(self):
        self.assertEqual(self.cmd.text(), 'Scroll trap z')


class TestWheelCommandMerge(unittest.TestCase):

    def setUp(self):
        self.trap = QTrap(r=(0., 0., 0.), phase=0.)
        self.stack = QUndoStack()
        # Three wheel events each incrementing z by 1
        for _ in range(3):
            self.trap._r[2] += 1.
            self.stack.push(WheelCommand(self.trap, 1.))

    def test_commands_merged_into_one(self):
        self.assertEqual(self.stack.count(), 1)

    def test_merged_dz(self):
        cmd = self.stack.command(0)
        self.assertAlmostEqual(cmd._dz, 3.)

    def test_z_after_scroll(self):
        self.assertAlmostEqual(self.trap.z, 3.)

    def test_undo_reverses_all_scrolls(self):
        self.stack.undo()
        self.assertAlmostEqual(self.trap.z, 0.)

    def test_redo_reapplies_all_scrolls(self):
        self.stack.undo()
        self.stack.redo()
        self.assertAlmostEqual(self.trap.z, 3.)


class TestWheelCommandNoMergeAcrossGroups(unittest.TestCase):

    def test_different_groups_not_merged(self):
        trap_a = QTrap(r=(0., 0., 0.), phase=0.)
        trap_b = QTrap(r=(1., 1., 0.), phase=0.)
        stack = QUndoStack()
        trap_a._r[2] += 1.
        stack.push(WheelCommand(trap_a, 1.))
        trap_b._r[2] += 1.
        stack.push(WheelCommand(trap_b, 1.))
        self.assertEqual(stack.count(), 2)


class TestLockCommand(unittest.TestCase):

    def setUp(self):
        self.overlay = make_overlay()
        self.trap = QTrap(r=(5., 5., 0.), phase=0.)
        self.overlay.addTrap(self.trap)
        self.stack = self.overlay._undoStack

    def test_redo_locks_trap(self):
        self.stack.push(LockCommand(self.overlay, self.trap))
        self.assertTrue(self.trap.locked)

    def test_undo_unlocks_trap(self):
        self.stack.push(LockCommand(self.overlay, self.trap))
        self.stack.undo()
        self.assertFalse(self.trap.locked)

    def test_redo_after_undo_locks_again(self):
        self.stack.push(LockCommand(self.overlay, self.trap))
        self.stack.undo()
        self.stack.redo()
        self.assertTrue(self.trap.locked)

    def test_redo_unlocks_already_locked(self):
        self.trap.locked = True
        self.stack.push(LockCommand(self.overlay, self.trap))
        self.assertFalse(self.trap.locked)

    def test_undo_relocks_after_unlock(self):
        self.trap.locked = True
        self.stack.push(LockCommand(self.overlay, self.trap))
        self.stack.undo()
        self.assertTrue(self.trap.locked)

    def test_text_lock(self):
        cmd = LockCommand(self.overlay, self.trap)
        self.assertEqual(cmd.text(), 'Lock trap')

    def test_text_unlock(self):
        self.trap.locked = True
        cmd = LockCommand(self.overlay, self.trap)
        self.assertEqual(cmd.text(), 'Unlock trap')

    def test_redo_sets_static_brush(self):
        self.stack.push(LockCommand(self.overlay, self.trap))
        spot = self.overlay.points()[0]
        self.assertEqual(spot.brush().color(),
                         self.overlay.brush[self.overlay.State.STATIC].color())

    def test_undo_restores_normal_brush(self):
        self.stack.push(LockCommand(self.overlay, self.trap))
        self.stack.undo()
        spot = self.overlay.points()[0]
        self.assertEqual(spot.brush().color(),
                         self.overlay.brush[self.overlay.State.NORMAL].color())


class TestUndoStackIntegration(unittest.TestCase):
    '''Integration: add, move, and remove via overlay and undo.'''

    def setUp(self):
        from qtpy import QtCore
        self.overlay = make_overlay()
        self.stack = self.overlay._undoStack
        self.overlay.addTweezer(5., 5.)

    def test_undo_add_empties_overlay(self):
        self.stack.undo()
        self.assertEqual(len(list(self.overlay.leaves())), 0)

    def test_redo_add_restores_overlay(self):
        self.stack.undo()
        self.stack.redo()
        self.assertEqual(len(list(self.overlay.leaves())), 1)

    def test_clear_traps_clears_stack(self):
        self.overlay.clearTraps()
        self.assertFalse(self.stack.canUndo())


class TestRegroupCommand(unittest.TestCase):

    '''Grouping and breaking are undone with the traps that they act on.'''

    def setUp(self):
        self.overlay = make_overlay()
        self.stack = self.overlay.undoStack
        for x in (10., 20., 30.):
            self.overlay.addTweezer(x, 10.)
        self.traps = list(self.overlay)

    def group(self):
        gestures = self.overlay.gestures
        gestures.startSelection(QtCore.QPointF(0., 0.))
        gestures.growSelection(QtCore.QPointF(50., 50.))
        gestures.endSelection()
        (group,) = self.overlay
        return group

    def breakOut(self, trap):
        self.overlay.trapAt = lambda pos: trap
        self.assertTrue(self.overlay.gestures.breakGroup(QtCore.QPointF()))

    def test_undoing_a_group_leaves_the_traps(self):
        self.group()
        self.assertEqual(self.stack.undoText(), 'Group traps')
        self.stack.undo()
        self.assertEqual(set(self.overlay), set(self.traps))

    def test_the_same_group_comes_back(self):
        group = self.group()
        self.stack.undo()
        self.stack.redo()
        self.assertEqual(list(self.overlay), [group])
        self.assertEqual(list(group), self.traps)

    def test_undoing_a_break_puts_the_trap_back(self):
        group = self.group()
        self.breakOut(self.traps[0])
        self.assertEqual(self.stack.undoText(), 'Break group')
        self.stack.undo()
        self.assertEqual(list(self.overlay), [group])
        self.assertEqual(list(group), self.traps)

    def test_a_group_that_dissolved_comes_back(self):
        self.stack.undo()
        group = self.group()            # of two
        self.breakOut(self.traps[0])    # leaves one, which leaves too
        self.assertNotIn(group, list(self.overlay))
        self.stack.undo()
        self.assertEqual(list(self.overlay), [group])
        self.assertEqual(len(group), 2)

    def test_a_trap_that_came_in_the_meantime_stays(self):
        self.group()
        other = QTweezer(r=(200., 200., 0.))
        self.overlay.addTrap(other)     # as the Add Trap menu does
        self.stack.undo()
        self.assertEqual(set(self.overlay), {*self.traps, other})

    def test_a_rubber_band_around_one_trap_is_not_a_step(self):
        steps = self.stack.count()
        gestures = self.overlay.gestures
        gestures.startSelection(QtCore.QPointF(0., 0.))
        gestures.growSelection(QtCore.QPointF(15., 15.))
        gestures.endSelection()
        self.assertEqual(self.stack.count(), steps)

    def test_the_panel_follows(self):
        panel = QTrapWidget()
        self.overlay.trapAdded.connect(panel.registerTrap)
        self.overlay.trapRemoved.connect(panel.unregisterTrap)
        for trap in self.traps:
            panel.registerTrap(trap)
        group = self.group()
        self.breakOut(self.traps[0])
        self.stack.undo()
        self.assertEqual(set(panel._trapWidgets), {group, *self.traps})
        self.stack.undo()
        self.assertEqual(set(panel._trapWidgets), set(self.traps))

    def test_everything_is_undone_and_done_again(self):
        group = self.group()
        origin = group.r
        group.r = (100., 100., 0.)
        self.stack.push(MoveCommand(group, origin))
        self.breakOut(self.traps[1])
        end = self.overlay.pattern()
        while self.stack.canUndo():
            self.stack.undo()
        self.assertEqual(list(self.overlay), [])
        while self.stack.canRedo():
            self.stack.redo()
        self.assertEqual(set(self.overlay.pattern()), set(end))


class TestReshapingKeepsTheTraps(unittest.TestCase):

    '''Undoing a reshape gives an array the traps that it had.'''

    def setUp(self):
        self.overlay = make_overlay()
        self.stack = self.overlay.undoStack
        self.array = QTrapArray(r=(100., 100., 0.), shape=(2, 2))
        self.overlay.addTrap(self.array)
        before = self.array.snapshot()
        self.array.rotate(0.5, before)
        self.stack.push(RotateCommand(self.array, before))
        self.rotated = self.overlay.pattern()
        self.overlay.editTrap(self.array, 'nx', 3.)

    def test_the_rotation_comes_back(self):
        self.stack.undo()
        self.assertEqual(self.overlay.pattern(), self.rotated)

    def test_the_rotation_is_undone_and_done_again(self):
        reshaped = self.overlay.pattern()
        self.stack.undo()
        self.stack.undo()
        self.stack.redo()
        self.assertEqual(self.overlay.pattern(), self.rotated)
        self.stack.redo()
        self.assertEqual(self.overlay.pattern(), reshaped)

    def test_the_traps_go_where_a_task_has_moved_the_array(self):
        self.array.r = (150., 100., 0.)
        self.stack.undo()
        center = np.mean([trap.r for trap in self.array], axis=0)
        np.testing.assert_allclose(center, (150., 100., 0.))


class TestSpacingKeepsTheTraps(unittest.TestCase):

    '''A change of spacing moves the traps of an array, and keeps what
    has been done to them.'''

    def edited(self, array):
        '''Add an array that is rotated, with a trap that is changed and
        one that is taken out, and return its traps.'''
        self.overlay = make_overlay()
        self.overlay.addTrap(array)
        array.rotate(0.5, array.snapshot())
        first, second, *_ = array.leaves()
        first.amplitude, first.phase = 0.3, 1.2
        second.parent().removeTrap(second)
        self.overlay.refresh()
        return list(array.leaves())

    def arrays(self):
        '''Yield an array of each kind, and its traps.'''
        r = (100., 200., 5.)
        for array in (QTrapArray(r=r, separation=40.),
                      QLetterArray(r=r, separation=40.),
                      QTextArray(r=r, separation=40.)):
            with self.subTest(kind=type(array).__name__):
                yield array, self.edited(array)

    def places(self, traps):
        return np.array([trap.r for trap in traps])

    def test_the_traps_move_away_from_the_center_and_stay_as_they_are(self):
        for array, traps in self.arrays():
            before = self.places(traps)
            looks = [(trap.amplitude, trap.phase) for trap in traps]
            self.overlay.editTrap(array, 'separation', 60.)
            self.assertEqual(list(array.leaves()), traps)
            self.assertEqual(
                [(trap.amplitude, trap.phase) for trap in traps], looks)
            center = np.array([100., 200., 5.])
            np.testing.assert_allclose(
                self.places(traps),
                center + (before - center) * [1.5, 1.5, 1.])
            self.assertEqual(array.separation, 60.)

    def test_it_is_undone_and_done_again(self):
        for array, traps in self.arrays():
            before = self.places(traps)
            self.overlay.editTrap(array, 'separation', 70.)
            after = self.places(traps)
            self.overlay.undoStack.undo()
            np.testing.assert_allclose(self.places(traps), before)
            self.assertAlmostEqual(array.separation, 40.)
            self.overlay.undoStack.redo()
            np.testing.assert_allclose(self.places(traps), after)

    def test_the_spots_follow_and_one_change_is_told(self):
        for array, traps in self.arrays():
            told = QtTest.QSignalSpy(self.overlay.patternChanged)
            remade = QtTest.QSignalSpy(array.reshaping)
            self.overlay.editTrap(array, 'separation', 60.)
            self.assertEqual((len(told), len(remade)), (1, 0))
            for trap in traps:
                spot = self.overlay.spotOf(trap).pos()
                np.testing.assert_allclose((spot.x(), spot.y()), trap.r[:2])

    def test_a_saved_array_comes_back_with_its_spacing(self):
        for array, traps in self.arrays():
            self.overlay.editTrap(array, 'separation', 60.)
            other = make_overlay()
            other.fromList(self.overlay.toList())
            np.testing.assert_allclose(
                self.places(other.leaves()), self.places(traps))
            self.assertAlmostEqual(next(iter(other)).separation, 60.)

    def test_the_random_displacements_are_scaled_too(self):
        array = QTrapArray(shape=(3, 2), separation=40., fuzz=4., seed=1)
        array.separation = 60.
        self.assertAlmostEqual(array.fuzz, 6.)
        made = QTrapArray(shape=(3, 2), separation=60., fuzz=6., seed=1)
        np.testing.assert_allclose(self.places(array), self.places(made))


if __name__ == '__main__':
    unittest.main()

'''The traps that are moved with the fingers, on a tablet.'''
import unittest

import numpy as np
from qtpy import QtCore, QtTest, QtWidgets
from QVideo.screens.web._touch import Touch

from QHOT.lib.traps.qtouchcontrol import QTouchControl
from QHOT.lib.traps.qtrapgroup import QTrapGroup
from QHOT.lib.traps.qtrapoverlay import QTrapOverlay
from QHOT.traps import QTrapArray, QTweezer

app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


class Web(QtCore.QObject):

    '''A web screen that keeps the marks and has no server.'''

    touched = QtCore.Signal(object)

    def __init__(self) -> None:
        super().__init__()
        self.sent = []

    def setMarks(self, marks) -> None:
        self.sent.append(marks)


class TouchCase(unittest.TestCase):

    def setUp(self):
        self.web = Web()
        self.overlay = QTrapOverlay()
        self.touch = QTouchControl(self.web, self.overlay, lambda: (640, 480))
        self.addCleanup(self.touch.stop)
        self.touch.speed = 1e6              # arrive in one step
        self.trap = QTweezer(r=(100., 100., 5.))
        self.overlay.addTrap(self.trap)

    def markOf(self, trap):
        leaves = list(self.overlay.leaves())
        return self.touch.marks()[leaves.index(trap)]

    def send(self, kind, x, y, trap=None, finger=0):
        mark = self.markOf(trap)['id'] if trap is not None else None
        self.web.touched.emit(Touch(kind, finger, mark, x, y))

    def drag(self, trap, start, end, finger=0):
        self.send('start', *start, trap, finger)
        self.send('move', *end, trap, finger)
        self.send('end', *end, trap, finger)

    def settle(self):
        for _ in range(100):
            if not self.touch._holds:
                return
            QtTest.QTest.qWait(10)
        self.fail('the traps are still on their way')

    def assertAt(self, trap, *r):
        np.testing.assert_allclose(trap.r, r, atol=1e-6)


class TestTheMarks(TouchCase):

    def test_a_mark_is_where_the_trap_is(self):
        mark = self.markOf(self.trap)
        self.assertEqual((mark['x'], mark['y']), (100., 100.))
        self.assertEqual(mark['color'], '#64ff64')
        self.assertFalse(mark['fixed'])

    def test_a_trap_keeps_its_id_when_others_come_and_go(self):
        first = QTweezer(r=(10., 10., 0.))
        self.overlay.addTrap(first)
        ident = self.markOf(self.trap)['id']
        self.overlay.removeTrap(first)
        self.overlay.addTrap(QTweezer(r=(20., 20., 0.)))
        self.assertEqual(self.markOf(self.trap)['id'], ident)
        idents = [mark['id'] for mark in self.touch.marks()]
        self.assertEqual(len(set(idents)), len(idents))

    def test_the_traps_of_a_group_move_together(self):
        self.overlay.addTrap(QTrapArray())
        groups = [mark['group'] for mark in self.touch.marks()]
        self.assertEqual(len(set(groups)), 2)

    def test_they_are_sent_while_it_runs(self):
        self.touch.start()
        clock = QtCore.QElapsedTimer()
        clock.start()
        while not self.web.sent and clock.elapsed() < 5000:
            QtTest.QTest.qWait(10)      # a busy machine can be late
        self.touch.stop()
        self.assertTrue(self.web.sent, 'no marks were sent')
        self.assertEqual(self.web.sent[-1], self.touch.marks())
        count = len(self.web.sent)
        QtTest.QTest.qWait(150)
        self.assertEqual(len(self.web.sent), count)


class TestDragging(TouchCase):

    def test_a_trap_goes_as_far_as_the_finger(self):
        self.drag(self.trap, (105., 98.), (205., 148.))
        self.settle()
        self.assertAt(self.trap, 200., 150., 5.)

    def test_it_can_be_undone_as_one_move(self):
        self.drag(self.trap, (100., 100.), (200., 150.))
        self.settle()
        self.overlay.undoStack.undo()
        self.assertAt(self.trap, 100., 100., 5.)
        self.assertFalse(self.overlay.undoStack.canUndo())

    def test_it_follows_no_faster_than_its_speed(self):
        self.touch.speed = 100.
        steps = [self.trap.r[0]]
        self.trap.changed.connect(lambda: steps.append(self.trap.r[0]))
        clock = QtCore.QElapsedTimer()
        clock.start()
        self.drag(self.trap, (100., 100.), (130., 100.))
        self.settle()
        self.assertGreaterEqual(clock.elapsed(), 280)       # 30 pixels
        self.assertLessEqual(max(np.diff(steps)), 3.01)     # two intervals
        self.assertAt(self.trap, 130., 100., 5.)

    def test_a_trap_stays_in_the_image(self):
        self.drag(self.trap, (100., 100.), (-50., 9000.))
        self.settle()
        self.assertAt(self.trap, 0., 480., 5.)

    def test_a_group_moves_as_a_whole(self):
        array = QTrapArray()
        array.r = (300., 200., 0.)
        self.overlay.addTrap(array)
        member = next(iter(array))
        before = member.r
        self.drag(member, (0., 0.), (10., 20.))
        self.settle()
        self.assertAt(array, 310., 220., 0.)
        self.assertAt(member, *(before + (10., 20., 0.)))

    def test_two_fingers_move_two_traps(self):
        other = QTweezer(r=(300., 300., 0.))
        self.overlay.addTrap(other)
        self.send('start', 100., 100., self.trap, 0)
        self.send('start', 300., 300., other, 1)
        self.send('move', 110., 100., self.trap, 0)
        self.send('move', 300., 330., other, 1)
        QtTest.QTest.qWait(60)
        self.assertAt(self.trap, 110., 100., 5.)
        self.assertAt(other, 300., 330., 0.)

    def test_a_second_finger_does_not_take_a_trap_from_the_first(self):
        self.send('start', 100., 100., self.trap, 0)
        self.send('start', 100., 100., self.trap, 1)
        self.send('move', 400., 400., self.trap, 1)
        QtTest.QTest.qWait(60)
        self.assertAt(self.trap, 100., 100., 5.)

    def test_a_locked_trap_does_not_move(self):
        self.trap.locked = True
        self.assertTrue(self.markOf(self.trap)['fixed'])
        self.drag(self.trap, (100., 100.), (200., 200.))
        QtTest.QTest.qWait(60)
        self.assertAt(self.trap, 100., 100., 5.)

    def test_a_trap_that_does_not_exist_is_ignored(self):
        self.web.touched.emit(Touch('start', 0, 999, 1., 1.))
        self.assertEqual(self.touch._holds, [])


class TestStopping(TouchCase):

    def test_the_traps_stop_where_they_are_when_control_ends(self):
        self.touch.speed = 100.
        self.drag(self.trap, (100., 100.), (400., 100.))
        QtTest.QTest.qWait(100)
        self.web.touched.emit(Touch('cancel'))
        there = self.trap.r
        self.assertLess(there[0], 200.)
        QtTest.QTest.qWait(100)
        self.assertAt(self.trap, *there)
        self.overlay.undoStack.undo()
        self.assertAt(self.trap, 100., 100., 5.)

    def test_the_mouse_takes_the_trap_from_the_finger(self):
        self.touch.speed = 100.
        self.drag(self.trap, (100., 100.), (400., 100.))
        gestures = self.overlay.gestures
        gestures.dragged, gestures.dragOrigin = self.trap, self.trap.r
        QtTest.QTest.qWait(60)
        self.assertEqual(self.touch._holds, [])
        self.assertLess(self.trap.r[0], 110.)

    def test_a_trap_that_is_removed_is_let_go(self):
        self.touch.speed = 100.
        self.drag(self.trap, (100., 100.), (400., 100.))
        self.overlay.clearTraps()
        self.assertEqual(self.touch._holds, [])


class TestGrouping(TouchCase):

    def setUp(self):
        super().setUp()
        self.other = QTweezer(r=(200., 100., 5.))
        self.overlay.addTrap(self.other)

    def box(self):
        self.send('start', 250., 150.)          # from any corner
        self.send('move', 150., 100.)
        self.send('end', 50., 50.)

    def assertGrouped(self, grouped):
        together = (self.overlay.groupOf(self.trap)
                    is self.overlay.groupOf(self.other))
        self.assertEqual(together, grouped)

    def test_a_box_groups_the_traps_in_it(self):
        self.box()
        self.assertGrouped(True)
        self.drag(self.trap, (100., 100.), (110., 130.))
        self.settle()
        self.assertAt(self.other, 210., 130., 5.)

    def test_it_can_be_undone(self):
        self.box()
        self.overlay.undoStack.undo()
        self.assertGrouped(False)

    def test_a_box_around_one_trap_does_nothing(self):
        self.send('start', 50., 50.)
        self.send('end', 150., 150.)
        self.assertFalse(self.overlay.undoStack.canUndo())

    def test_a_locked_trap_is_left_out(self):
        self.trap.locked = True
        self.box()
        self.assertGrouped(False)

    def test_a_trap_that_is_moving_stops_and_joins(self):
        self.touch.speed = 100.
        self.drag(self.trap, (100., 100.), (400., 100.))
        self.box()
        self.assertEqual(self.touch._holds, [])
        self.assertGrouped(True)
        self.overlay.undoStack.undo()
        self.overlay.undoStack.undo()
        self.assertAt(self.trap, 100., 100., 5.)

    def test_holding_takes_a_trap_out_and_the_finger_can_drag_it(self):
        self.box()
        self.send('hold', 100., 100., self.trap)
        self.assertGrouped(False)
        self.drag(self.trap, (100., 100.), (100., 200.))
        self.settle()
        self.assertAt(self.trap, 100., 200., 5.)
        self.assertAt(self.other, 200., 100., 5.)
        self.overlay.undoStack.undo()
        self.overlay.undoStack.undo()
        self.assertGrouped(True)

    def test_a_locked_group_is_not_broken(self):
        self.box()
        self.overlay.groupOf(self.trap).locked = True
        self.send('hold', 100., 100., self.trap)
        self.assertGrouped(True)

    def test_holding_a_trap_that_is_in_no_group_does_nothing(self):
        self.send('hold', 100., 100., self.trap)
        self.assertFalse(self.overlay.undoStack.canUndo())


class TestTurning(TouchCase):

    '''Two fingers on one group.'''

    def setUp(self):
        super().setUp()
        self.overlay.clearTraps()
        self.left = QTweezer(r=(200., 200., 1.))
        self.right = QTweezer(r=(300., 200., 1.))
        self.pair = QTrapGroup(r=(250., 200., 1.))
        self.pair.addTrap([self.left, self.right])
        self.overlay.addTrap(self.pair)
        self.send('start', 200., 200., self.left, 0)
        self.send('start', 300., 200., self.right, 1)

    def lift(self, left, right):
        self.send('move', *left, self.left, 0)
        self.send('move', *right, self.right, 1)
        self.send('end', *left, self.left, 0)
        self.send('end', *right, self.right, 1)
        self.settle()

    def test_the_traps_stay_under_the_fingers(self):
        self.lift((250., 150.), (250., 250.))
        self.assertAt(self.left, 250., 150., 1.)
        self.assertAt(self.right, 250., 250., 1.)
        self.assertAt(self.pair, 250., 200., 1.)

    def test_it_turns_about_a_finger_that_rests(self):
        self.lift((200., 200.), (200., 300.))
        self.assertAt(self.left, 200., 200., 1.)
        self.assertAt(self.right, 200., 300., 1.)
        self.assertAt(self.pair, 200., 250., 1.)

    def test_fingers_that_move_together_only_move_it(self):
        self.lift((220., 230.), (320., 230.))
        self.assertAt(self.left, 220., 230., 1.)
        self.assertAt(self.right, 320., 230., 1.)

    def test_the_size_does_not_change(self):
        self.lift((150., 200.), (350., 200.))
        self.assertAt(self.left, 200., 200., 1.)
        self.assertAt(self.right, 300., 200., 1.)

    def test_it_goes_on_past_half_a_turn(self):
        hold, = self.touch._holds
        for angle in np.radians(range(0, 541, 30)):
            x, y = 200. + 100. * np.cos(angle), 200. + 100. * np.sin(angle)
            self.send('move', x, y, self.right, 1)
        self.assertAlmostEqual(hold.turn, 3. * np.pi)

    def test_one_finger_goes_on_after_the_other_lifts(self):
        self.send('move', 200., 300., self.right, 1)
        self.send('end', 200., 300., self.right, 1)
        self.send('move', 240., 210., self.left, 0)
        self.send('end', 240., 210., self.left, 0)
        self.settle()
        self.assertAt(self.left, 240., 210., 1.)
        self.assertAt(self.right, 240., 310., 1.)

    def test_no_trap_goes_faster_than_the_speed(self):
        self.touch.speed = 200.
        steps = [self.right.r]
        self.pair.changed.connect(lambda: steps.append(self.right.r))
        self.lift((200., 200.), (200., 300.))
        far = max(np.hypot(*(b - a)[:2])
                  for a, b in zip(steps, steps[2:], strict=False))
        self.assertLessEqual(far, 2 * 6.01)     # two signals for each step
        self.assertAt(self.right, 200., 300., 1.)

    def test_it_is_undone_and_redone_as_one(self):
        self.lift((250., 200.), (250., 300.))
        stack = self.overlay.undoStack
        stack.undo()
        self.assertFalse(stack.canUndo())
        self.assertAt(self.pair, 250., 200., 1.)
        self.assertAt(self.left, 200., 200., 1.)
        self.assertAt(self.right, 300., 200., 1.)
        stack.redo()
        self.assertAt(self.left, 250., 200., 1.)
        self.assertAt(self.right, 250., 300., 1.)


class TestTapping(TouchCase):

    def test_beside_the_traps_adds_one_that_can_be_undone(self):
        self.send('double', 300., 200.)
        self.assertAt(list(self.overlay)[-1], 300., 200., 0.)
        self.overlay.undoStack.undo()
        self.assertEqual(list(self.overlay), [self.trap])

    def test_on_a_trap_removes_it_and_can_be_undone(self):
        self.send('double', 100., 100., self.trap)
        self.assertEqual(list(self.overlay), [])
        self.overlay.undoStack.undo()
        self.assertEqual(list(self.overlay), [self.trap])

    def test_on_a_member_removes_the_group(self):
        group = QTrapGroup()
        members = [QTweezer(r=(x, 50., 0.)) for x in (200., 250.)]
        group.addTrap(members)
        self.overlay.addTrap(group)
        self.send('double', 200., 50., members[0])
        self.assertEqual(list(self.overlay), [self.trap])

    def test_a_locked_trap_is_not_removed(self):
        self.trap.locked = True
        self.send('double', 100., 100., self.trap)
        self.assertEqual(list(self.overlay), [self.trap])


if __name__ == '__main__':  # pragma: no cover
    unittest.main()

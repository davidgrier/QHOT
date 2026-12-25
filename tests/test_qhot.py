'''The QHOT window: the parts of the system, wired together.

A real window is built, with the camera that makes noise, and whatever
the user does to the traps must show up in the hologram that is made for
the SLM, which is compared here with the algorithm in ``reference``.
'''
import contextlib
import importlib
import io
from argparse import Namespace
import json
import os
import subprocess
import sys
import tempfile
import tomllib
import unittest
import urllib.request
from pathlib import Path
from unittest.mock import MagicMock, patch

import numpy as np
from qtpy import QtCore, QtGui, QtTest, QtWidgets
from QVideo.cameras import chooser
from QVideo.dvr import formats

from QHOT.lib import QSLM
from QHOT.lib.qhotscreen import QHOTScreen
from QHOT.lib.qscreensource import QScreenSource
from QHOT.lib.holograms import QCGH
from QHOT.lib.holograms import reference as ref
from QHOT.lib.traps import QTrapGroup
from QHOT.traps import QTweezer

try:
    from filefixtures import saving
except ImportError:  # run from the root of the repository
    from tests.filefixtures import saving

qhot = importlib.import_module('QHOT.qhot')

app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])

MODIFIER = QtCore.Qt.KeyboardModifier
NO, SHIFT, CTRL, ALT = (MODIFIER.NoModifier, MODIFIER.ShiftModifier,
                        MODIFIER.ControlModifier, MODIFIER.AltModifier)


def wait_for(condition, timeout=5000):
    '''Run the event loop until the condition holds.'''
    waited = 0
    while not condition() and waited < timeout:
        QtTest.QTest.qWait(10)
        waited += 10
    return condition()


class Window:

    '''A window that is built once, without touching the user's files.'''

    window = None
    tree = None
    camera = None
    home = None

    @classmethod
    def build(cls) -> None:
        # Saving and restoring the settings would read and write the
        # configuration of the user, and the file helper makes its
        # directories in the home of the user.
        cls.home = tempfile.TemporaryDirectory()
        with patch.object(qhot.QHOT, 'saveSettings'), \
                patch.object(qhot.QHOT, 'restoreSettings'), \
                patch.object(Path, 'home', return_value=Path(cls.home.name)), \
                patch.object(sys, 'argv', ['qhot']):   # not pytest's flags
            key, cls.camera = chooser.open_camera()
            cls.tree = chooser.make_tree(key, cls.camera).start()   # as main()
            slm = QSLM()
            cls.window = qhot.QHOT(cls.tree, slm=slm, cgh=QCGH(shape=slm.shape))
            cls.window.ready = QtTest.QSignalSpy(cls.window.cgh.hologramReady)
        wait_for(lambda: cls.window.videoScreen.image.image is not None)

    @classmethod
    def close(cls) -> None:
        with patch.object(qhot.QHOT, 'saveSettings'):
            cls.window.close()
        cls.tree.stop()               # before the camera goes away
        cls.camera.close()
        cls.home.cleanup()


def setUpModule():
    Window.build()


def tearDownModule():
    Window.close()


class WindowCase(unittest.TestCase):

    def setUp(self):
        self.window = Window.window
        self.cgh = self.window.cgh
        self.overlay = self.window.videoScreen.overlay
        self.overlay.clearTraps()
        self.settle()

    def tearDown(self):
        self.overlay.clearTraps()

    @property
    def ready(self):
        return self.window.ready

    def settle(self):
        '''Wait until holograms stop arriving.'''
        count = -1
        while count != len(self.ready):
            count = len(self.ready)
            QtTest.QTest.qWait(60)
        self.seen = len(self.ready)

    def after(self, change):
        '''Make a change; wait for the hologram that follows it.'''
        count = len(self.ready)
        change()
        self.assertTrue(wait_for(lambda: len(self.ready) > count),
                        'no hologram followed the change')
        self.settle()

    def disagreement(self):
        '''Return the fraction of pixels where the hologram that the SLM got
        last is not that of the traps, which the reference computes.'''
        shown = np.array(self.ready[len(self.ready) - 1][0]).astype(int)
        expected = ref.hologram(self.overlay.pattern(),
                                self.cgh.optics).astype(int)
        difference = np.abs(shown - expected)
        difference = np.minimum(difference, 256 - difference)   # it wraps
        # Where fields nearly cancel, float32 and float64 may disagree.
        return (difference > 2).mean()

    def assertHologramOfTheTraps(self):
        # The hologram of the traps may be computed after the quiet that
        # ``settle`` waits for, on a slow machine: wait until it arrives.
        wait_for(lambda: self.disagreement() < 1e-3)
        self.assertLess(self.disagreement(), 1e-3)


class TestSharing(WindowCase):

    '''The Share tab: the video on the phones of visitors.'''

    def setUp(self):
        super().setUp()
        self.share = self.window.share
        self.addCleanup(self.share.stop)

    def title(self):
        tabs = self.window.tabWidget
        return tabs.tabText(tabs.indexOf(self.window.shareScroll))

    def test_it_is_off_until_it_is_asked_for(self):
        self.assertFalse(self.share.web.isRunning())
        self.assertFalse(self.share.tablet.isRunning())
        self.assertEqual(self.title(), 'Share')

    def test_a_phone_gets_the_page_while_the_switch_is_on(self):
        self.share.watch.click()
        url = f'http://127.0.0.1:{self.share.web.port}/'
        with urllib.request.urlopen(url, timeout=5) as page:
            self.assertEqual(page.status, 200)
        self.share.watch.click()
        self.assertFalse(self.share.web.isRunning())

    def test_the_tab_says_so_in_every_tab(self):
        self.share.watch.click()
        self.assertEqual(self.title(), 'Share ●')
        self.share.watch.click()
        self.assertEqual(self.title(), 'Share')

    def test_it_shows_what_the_screen_shows_and_is_view_only(self):
        self.share.watch.click()
        self.assertIs(self.share.web.source, self.share._pictures)
        self.assertIs(self.share._pictures.source, self.window.videoScreen)
        self.assertFalse(self.share.web.controlAvailable)

    def test_no_pictures_are_taken_when_nothing_is_shared(self):
        self.share.watch.click()
        self.share.watch.click()
        self.assertIsNone(self.share.web.source)
        with patch.object(self.share._pictures, '_picture') as picture:
            QtTest.QTest.qWait(300)
        picture.assert_not_called()


class TestControlFromATablet(WindowCase):

    def setUp(self):
        super().setUp()
        self.share = self.window.share
        self.addCleanup(self.share.stop)
        self.share.watch.click()
        self.share.control.click()

    def test_one_code_is_shown_at_a_time(self):
        share = self.share
        self.assertTrue(share.watchPanel.isHidden())
        self.assertFalse(share.controlPanel.isHidden())
        self.assertIn(share.web.url, share.address.text())
        share.control.click()
        self.assertFalse(share.watchPanel.isHidden())
        self.assertTrue(share.controlPanel.isHidden())
        self.assertTrue(share.address.isHidden())

    def test_visitors_go_on_watching(self):
        self.assertTrue(self.share.web.isRunning())
        self.share.control.click()
        self.assertTrue(self.share.web.isRunning())

    def test_it_ends_with_the_sharing_and_does_not_come_back(self):
        self.share.watch.click()
        self.assertFalse(self.share.tablet.isRunning())
        self.assertFalse(self.share.control.isEnabled())
        self.share.watch.click()
        self.assertFalse(self.share.control.isChecked())

    def test_it_needs_pairing_and_the_operator(self):
        tablet = self.share.tablet
        self.assertTrue(tablet.isRunning())
        self.assertTrue(tablet.access)
        self.assertTrue(tablet.controlAvailable)
        self.assertIsNone(tablet.controller)

    def test_it_pairs_only_while_the_code_is_on_the_screen(self):
        window = self.window
        tabs, shown = window.tabWidget, window.tabWidget.currentIndex()
        self.addCleanup(tabs.setCurrentIndex, shown)
        window.show()
        tabs.setCurrentWidget(window.shareScroll)
        self.assertTrue(self.share.tablet.pairing)
        tabs.setCurrentIndex(0)
        self.assertFalse(self.share.tablet.pairing)
        self.assertTrue(self.share.tablet.isRunning())

    def test_the_switch_ends_it(self):
        self.share.control.click()
        self.assertFalse(self.share.tablet.isRunning())
        self.assertFalse(self.share.touch._looks.isActive())
        self.assertEqual(self.share.tablet.viewers, [])

    def test_a_camera_that_is_lost_ends_it(self):
        self.window._onCameraLost('unplugged')
        self.assertFalse(self.share.tablet.isRunning())
        self.assertFalse(self.share.control.isChecked())

    def test_a_trap_can_go_as_far_as_the_image(self):
        height, width = self.window.videoScreen.image.image.shape[:2]
        self.assertEqual(self.share._imageSize(), (width, height))


class TestTheHologramFollowsTheTraps(WindowCase):

    def test_adding_a_trap(self):
        self.after(lambda: self.overlay.addTweezer(60., 40.))
        self.assertHologramOfTheTraps()

    def test_moving_a_trap(self):
        self.after(lambda: self.overlay.addTweezer(60., 40.))
        trap = next(iter(self.overlay))
        self.after(lambda: setattr(trap, 'r', (30., 50., 2.)))
        self.assertHologramOfTheTraps()

    def test_removing_a_trap(self):
        self.after(lambda: self.overlay.addTweezer(60., 40.))
        self.after(lambda: self.overlay.addTweezer(20., 70.))
        self.after(lambda: self.overlay.removeTrap(next(iter(self.overlay))))
        self.assertEqual(len(self.overlay.pattern()), 1)
        self.assertHologramOfTheTraps()

    def test_undo_and_redo(self):
        self.after(lambda: self.overlay.addTweezer(60., 40.))
        self.after(lambda: self.overlay.addTweezer(20., 70.))
        self.after(self.overlay.undoStack.undo)
        self.assertEqual(len(self.overlay.pattern()), 1)
        self.assertHologramOfTheTraps()
        self.after(self.overlay.undoStack.redo)
        self.assertEqual(len(self.overlay.pattern()), 2)
        self.assertHologramOfTheTraps()

    def test_an_edit_in_the_panel_can_be_undone(self):
        self.after(lambda: self.overlay.addTweezer(60., 40.))
        trap = next(iter(self.overlay))
        row = self.window.traps._trapWidgets[trap]

        def edit():
            row.wid['x'].setText('90.00')
            row.wid['x'].updateValue()
        self.after(edit)
        self.assertAlmostEqual(trap.x, 90.)
        self.assertHologramOfTheTraps()
        self.after(self.overlay.undoStack.undo)
        self.assertAlmostEqual(trap.x, 60.)
        self.assertAlmostEqual(row.wid['x'].value, 60.)
        self.assertHologramOfTheTraps()

    def test_clearing_the_traps(self):
        self.after(lambda: self.overlay.addTweezer(60., 40.))
        self.after(self.overlay.clearTraps)
        self.assertHologramOfTheTraps()

    def test_a_trap_with_structure(self):
        from QHOT.traps import QVortex
        vortex = QVortex(r=(50., 40., 0.), phase=0., ell=3)
        self.after(lambda: self.overlay.addTrap(vortex))
        self.assertHologramOfTheTraps()
        self.after(lambda: setattr(vortex, 'ell', 5))
        self.assertHologramOfTheTraps()

    def test_a_group_that_moves(self):
        from QHOT.lib.traps import QTrapGroup
        from QHOT.traps import QTweezer
        members = [QTweezer(r=(40., 30., 0.), phase=0.),
                   QTweezer(r=(60., 50., 0.), phase=1.)]
        group = QTrapGroup(r=(50., 40., 0.))
        group.addTrap(members)
        self.after(lambda: self.overlay.addTrap(group))
        self.after(lambda: setattr(group, 'r', (70., 45., 0.)))
        self.assertHologramOfTheTraps()

    def test_a_change_of_the_calibration(self):
        self.after(lambda: self.overlay.addTweezer(60., 40.))
        self.after(lambda: setattr(self.cgh, 'wavelength', 0.9))
        self.assertHologramOfTheTraps()

    def test_nothing_is_computed_when_nothing_changes(self):
        self.after(lambda: self.overlay.addTweezer(60., 40.))
        count = len(self.ready)
        QtTest.QTest.qWait(200)
        self.assertEqual(len(self.ready), count)

    def test_the_hologram_reaches_the_slm(self):
        self.after(lambda: self.overlay.addTweezer(60., 40.))
        made = np.array(self.ready[len(self.ready) - 1][0])
        self.assertEqual(self.window.slm.shape, made.shape)
        self.assertTrue(np.array_equal(self.window.slm.data, made))

    def test_the_hologram_reaches_the_view_of_the_slm(self):
        self.after(lambda: self.overlay.addTweezer(60., 40.))
        made = np.array(self.ready[len(self.ready) - 1][0])
        # The preview draws nothing while its tab is hidden, but keeps
        # the newest hologram for when it is shown.
        self.assertTrue(np.array_equal(self.window.slmView._hologram, made))


class TestTheWindow(WindowCase):

    def test_a_failed_hologram_is_reported(self):
        self.cgh.computeFailed.emit('nothing today')
        self.assertIn('nothing today',
                      self.window.statusBar().currentMessage())

    def test_the_task_manager_is_wired_to_the_system(self):
        manager = self.window.manager
        self.assertIs(manager.overlay, self.overlay)
        self.assertIs(manager.cgh, self.cgh)
        self.assertIs(manager.dvr, self.window.dvr)
        self.assertIs(manager.save, self.window.save)

    def test_no_attribute_of_the_window_hides_a_method_of_qt(self):
        # The window is a QMainWindow, and a widget of the .ui file or an
        # attribute that takes the name of one of its methods (a widget
        # called ``screen`` once hid QWidget.screen) hides it from Python.
        hidden = [name for name in vars(self.window)
                  if hasattr(QtWidgets.QMainWindow, name)]
        self.assertEqual(hidden, [])
        self.assertIsInstance(self.window.videoScreen, QHOTScreen)

    def test_a_frame_of_the_screen_steps_the_tasks(self):
        from QHOT.tasks import Delay
        manager = self.window.manager
        manager.clear()
        manager.register(Delay(frames=5))
        self.assertIsNone(manager.active)
        self.window.videoScreen.newFrame.emit(np.zeros((4, 4), np.uint8), None)
        self.assertIsInstance(manager.active, Delay)
        manager.clear()

    def test_a_recording_that_stops_by_itself_is_reported(self):
        self.window.dvr.stopped.emit('the file could not be written')
        self.assertIn('the file could not be written',
                      self.window.statusBar().currentMessage())

    def test_a_recording_that_stops_by_itself_stops_the_queue(self):
        from QHOT.tasks import Delay
        manager = self.window.manager
        manager.clear()
        manager.register(Delay(frames=50))
        failed = QtTest.QSignalSpy(manager.activeRaw.failed)
        self.window.videoScreen.newFrame.emit(np.zeros((4, 4), np.uint8), None)
        self.window.dvr.stopped.emit('the writer stopped')
        self.assertEqual(failed[0][0], 'the writer stopped')
        manager.clear()

    def test_a_lost_camera_is_reported_and_stops_the_queue(self):
        from QHOT.tasks import Delay
        manager = self.window.manager
        manager.clear()
        manager.register(Delay(frames=50))
        failed = QtTest.QSignalSpy(manager.activeRaw.failed)
        self.window.videoScreen.newFrame.emit(np.zeros((4, 4), np.uint8), None)
        tree = self.window.cameraTree
        try:
            self.window.source.lost.emit('unplugged')
            self.assertIn('unplugged',
                          self.window.statusBar().currentMessage())
            self.assertEqual(failed[0][0], 'unplugged')
        finally:
            tree.setEnabled(True)    # the tree is shared by the tests
            tree.setToolTip('')
            manager.clear()

    def test_the_trap_tab_follows_the_overlay(self):
        traps = self.window.traps
        self.assertEqual(len(traps._trapWidgets), 0)
        trap = QTweezer(r=(60., 40., 0.), phase=0.)
        self.overlay.addTrap(trap)
        self.assertIn(trap, traps._trapWidgets)
        self.overlay.removeTrap(trap)
        self.assertNotIn(trap, traps._trapWidgets)



@contextlib.contextmanager
def window_on(display):
    '''A window of its own, started as the program does, on a display of
    this size (the usable area, with the menu bar and the dock taken out).'''
    rect = QtCore.QRect(0, 0, *display)
    home = tempfile.TemporaryDirectory()
    available = patch.object(
        QtGui.QScreen,
        'availableGeometry',
        lambda screen: rect,
    )
    with patch.object(qhot.QHOT, 'saveSettings'), \
            patch.object(qhot.QHOT, 'restoreSettings'), \
            patch.object(Path, 'home', return_value=Path(home.name)), \
            patch.object(sys, 'argv', ['qhot']), available:
        key, camera = chooser.open_camera()
        tree = chooser.make_tree(key, camera).start()
        slm = QSLM()
        window = qhot.QHOT(tree, slm=slm, cgh=QCGH(shape=slm.shape))
        window.show()
        wait_for(lambda: window.videoScreen.image.image is not None)
        QtTest.QTest.qWait(700)
        try:
            yield window
        finally:
            window.close()
            tree.stop()
            camera.close()
            home.cleanup()


class TestTheWindowSize(unittest.TestCase):

    '''The screen fits the window to the video, and the window does not
    fight the user (as QCamcorder does not).  The size of the window comes
    from Qt: it once added a height of menu bar and status bar that it
    measured before the layout had run, 486 pixels, so that on a display
    that is not very tall the window shrank to a fraction of the video.'''

    def assertShows(self, window, width, height, delta=8):
        '''The screen is as large as the video, which it shows whole.  It
        may be taller, because the panels beside it may be (as in
        QCamcorder, the window is as tall as the taller of the two).'''
        screen = window.videoScreen
        self.assertAlmostEqual(screen.width(), width, delta=delta)
        self.assertGreaterEqual(screen.height(), height - delta)

    def test_the_video_is_shown_at_its_own_size_on_any_display(self):
        for display in ((1366, 728), (1440, 875), (1920, 1055)):
            with self.subTest(display=display), window_on(display) as window:
                video = window.videoScreen.sizeHint()
                self.assertShows(window, video.width(), video.height())

    def test_a_display_that_is_too_short_for_the_video_holds_the_window(self):
        with window_on((1280, 480)) as window:
            # (a few pixels over: Qt's size hint is not exact to the pixel)
            self.assertLessEqual(window.frameGeometry().height(), 480 + 8)

    def test_a_resize_by_the_user_is_left_alone(self):
        with window_on((1920, 1055)) as window:
            for size in ((900, 700), (1200, 500), (800, 600)):
                window.resize(*size)
                QtTest.QTest.qWait(800)
                self.assertEqual((window.width(), window.height()), size)

    def test_a_change_of_shape_fits_the_window_to_it(self):
        # As far as the panels allow: they do not get narrower or shorter
        # than they are, and the video is shown whole, with bars, where the
        # window is taller than it needs.
        with window_on((1920, 1055)) as window:
            video = window.videoScreen.sizeHint()
            before = window.size()
            window.videoScreen.updateShape(QtCore.QSize(320, 240))
            QtTest.QTest.qWait(900)
            self.assertAlmostEqual(window.videoScreen.width(), 320, delta=8)
            self.assertLess(window.width(), before.width())
            window.videoScreen.updateShape(video)
            QtTest.QTest.qWait(900)
            self.assertShows(window, video.width(), video.height())


class TestTheSplitter(WindowCase):

    def test_the_screen_takes_the_width_that_the_panels_do_not_use(self):
        window = self.window
        size = window.size()
        window.show()
        try:
            QtTest.QTest.qWait(50)
            panel = window.tabWidget.width()
            screen = window.videoScreen.width()
            window.resize(window.width() + 100, window.height())
            QtTest.QTest.qWait(50)
            self.assertEqual(window.tabWidget.width(), panel)
            self.assertEqual(window.videoScreen.width(), screen + 100)
        finally:
            window.hide()
            window.resize(size)


class TestTheMouseOnTheScreen(WindowCase):

    '''The user's hands: real mouse events on the real screen, through the
    mapping from the pixels of the view to the coordinates of the overlay,
    to the traps and to the hologram on the SLM.

    The unit tests of the gestures stand in for the hit test of the spots,
    which needs a view; here there is one.
    '''

    #: How far a trap is from where it was clicked: the pixel that the click
    #: was rounded to is more than a unit of the overlay on a small screen.
    PIXEL = 2.5

    @classmethod
    def setUpClass(cls):
        cls.window = Window.window
        cls.size = cls.window.size()
        # The traps are 40 units apart, and a marker is 16 pixels across:
        # the screen must show the video at about its own size, which a
        # window that starts small (PyQt5 offscreen) does not.
        cls.window.resize(1000, 800)
        cls.window.show()
        QtTest.QTest.qWait(500)

    @classmethod
    def tearDownClass(cls):
        cls.window.hide()
        cls.window.resize(cls.size)

    def setUp(self):
        super().setUp()
        self.screen = self.window.videoScreen
        self.viewport = self.screen.viewport()
        self.assertGreater(self.screen.width(), 400, 'the screen is too small')

    # --- the hands

    def pixel(self, x, y):
        '''Where in the view is the point (x, y) of the overlay.'''
        scene = self.overlay.mapToScene(QtCore.QPointF(x, y))
        return self.screen.mapFromScene(scene)

    def click(self, x, y, modifiers=NO):
        left = QtCore.Qt.MouseButton.LeftButton
        point = self.pixel(x, y)
        QtTest.QTest.mouseClick(self.viewport, left, modifiers, point)

    def drag(self, start, end, modifiers=NO):
        left = QtCore.Qt.MouseButton.LeftButton
        here = self.pixel(*start)
        QtTest.QTest.mousePress(self.viewport, left, modifiers, here)
        for t in (.25, .5, .75, 1.):
            x = start[0] + t * (end[0] - start[0])
            y = start[1] + t * (end[1] - start[1])
            self.move(x, y, modifiers)
        there = self.pixel(*end)
        QtTest.QTest.mouseRelease(self.viewport, left, modifiers, there)

    def move(self, x, y, modifiers=NO):
        '''Move the cursor with the left button down.

        ``QTest.mouseMove`` does not say which buttons are down in Qt 5.
        '''
        local = QtCore.QPointF(self.pixel(x, y))
        event = QtGui.QMouseEvent(
            QtCore.QEvent.Type.MouseMove,
            local,
            QtCore.QPointF(self.viewport.mapToGlobal(local.toPoint())),
            QtCore.Qt.MouseButton.NoButton,
            QtCore.Qt.MouseButton.LeftButton,
            modifiers,
        )
        QtWidgets.QApplication.sendEvent(self.viewport, event)

    def traps(self):
        return list(self.overlay)

    def add(self, x, y):
        '''Shift-click a trap into place, and wait for its hologram.'''
        self.after(lambda: self.click(x, y, SHIFT))
        return self.traps()[-1]

    # --- the gestures

    def test_a_shift_click_adds_a_trap_where_it_was_clicked(self):
        trap = self.add(60., 40.)
        self.assertEqual(len(self.traps()), 1)
        self.assertAlmostEqual(trap.x, 60., delta=self.PIXEL)
        self.assertAlmostEqual(trap.y, 40., delta=self.PIXEL)
        self.assertHologramOfTheTraps()

    def test_a_drag_moves_the_trap_and_its_hologram(self):
        trap = self.add(60., 40.)
        self.after(lambda: self.drag((60., 40.), (100., 80.)))
        self.assertAlmostEqual(trap.x, 100., delta=self.PIXEL)
        self.assertAlmostEqual(trap.y, 80., delta=self.PIXEL)
        self.assertHologramOfTheTraps()

    def test_a_drag_can_be_undone(self):
        trap = self.add(60., 40.)
        self.after(lambda: self.drag((60., 40.), (100., 80.)))
        self.after(self.overlay.undoStack.undo)
        self.assertAlmostEqual(trap.x, 60., delta=self.PIXEL)
        self.assertAlmostEqual(trap.y, 40., delta=self.PIXEL)
        self.assertHologramOfTheTraps()

    def test_ctrl_shift_click_removes_a_trap(self):
        self.add(60., 40.)
        self.after(lambda: self.click(60., 40., QtCore.Qt.KeyboardModifier
                                      .ControlModifier
                                      | SHIFT))
        self.assertEqual(self.traps(), [])
        self.assertHologramOfTheTraps()

    def test_ctrl_click_marks_a_trap(self):
        trap = self.add(60., 40.)
        self.click(60., 40., CTRL)
        self.assertEqual(self.overlay.markedGroups, [trap])

    def test_ctrl_alt_click_locks_a_trap_and_it_stays_where_it_is(self):
        trap = self.add(60., 40.)
        self.click(60., 40., CTRL | ALT)
        self.assertTrue(trap.locked)
        self.drag((60., 40.), (100., 80.))
        self.assertAlmostEqual(trap.x, 60., delta=self.PIXEL)
        self.assertAlmostEqual(trap.y, 40., delta=self.PIXEL)

    def test_a_rubber_band_groups_the_traps_that_it_encloses(self):
        for x in (60., 100., 140.):
            self.add(x, 40.)
        far = self.add(60., 160.)
        self.after(lambda: self.drag((40., 20.), (170., 70.)))
        groups = [t for t in self.traps() if isinstance(t, QTrapGroup)]
        self.assertEqual(len(groups), 1)
        self.assertEqual(len(list(groups[0])), 3)
        self.assertIn(far, self.traps())
        self.assertHologramOfTheTraps()

    def test_a_drag_moves_a_group_as_a_whole(self):
        for x in (60., 100.):
            self.add(x, 40.)
        self.after(lambda: self.drag((40., 20.), (120., 70.)))
        (group,) = [t for t in self.traps() if isinstance(t, QTrapGroup)]
        before = group.r
        self.after(lambda: self.drag((60., 40.), (60., 90.)))
        self.assertAlmostEqual(group.y - before[1], 50., delta=self.PIXEL)
        self.assertHologramOfTheTraps()

    def test_alt_shift_click_breaks_a_group(self):
        for x in (60., 100., 140.):
            self.add(x, 40.)
        self.after(lambda: self.drag((40., 20.), (170., 70.)))
        self.after(lambda: self.click(100., 40., QtCore.Qt.KeyboardModifier
                                      .AltModifier
                                      | SHIFT))
        self.assertEqual(len(self.traps()), 2)
        self.assertHologramOfTheTraps()

    def test_an_alt_drag_rotates_a_group_about_its_center(self):
        for x in (60., 140.):
            self.add(x, 100.)
        self.after(lambda: self.drag((40., 80.), (170., 120.)))
        (group,) = [t for t in self.traps() if isinstance(t, QTrapGroup)]
        cx, cy = group.x, group.y
        first, second = group.leaves()
        # The trap follows the cursor about the center of the group.
        start, end = (first.x, first.y), (cx, cy - 40.)
        self.after(lambda: self.drag(start, end, ALT))
        self.assertAlmostEqual(group.x, cx, delta=self.PIXEL)    # not moved
        self.assertAlmostEqual(group.y, cy, delta=self.PIXEL)
        self.assertAlmostEqual(first.x, cx, delta=self.PIXEL)
        self.assertAlmostEqual(first.y, cy - 40., delta=self.PIXEL)
        self.assertAlmostEqual(second.x, cx, delta=self.PIXEL)
        self.assertAlmostEqual(second.y, cy + 40., delta=self.PIXEL)
        self.assertHologramOfTheTraps()

    def test_the_wheel_changes_the_height(self):
        trap = self.add(60., 40.)
        z = trap.z
        pos = QtCore.QPointF(self.pixel(60., 40.))
        where = QtCore.QPointF(self.viewport.mapToGlobal(pos.toPoint()))
        event = QtGui.QWheelEvent(
            pos,
            where,
            QtCore.QPoint(0, 0),
            QtCore.QPoint(0, 120),
            QtCore.Qt.MouseButton.NoButton,
            NO,
            QtCore.Qt.ScrollPhase.NoScrollPhase,
            False,
        )
        send = QtWidgets.QApplication.sendEvent
        self.after(lambda: send(self.viewport, event))
        self.assertAlmostEqual(trap.z, z + 1.)
        self.assertHologramOfTheTraps()


class TestTheConfigurationThatCannotBeSaved(WindowCase):

    '''A window closes even if the file system will not take its settings.'''

    def save(self, error):
        # Neither the settings nor the configuration of the user.
        with patch.object(qhot.QtCore, 'QSettings'), \
                patch.object(self.window.save, 'toToml', side_effect=error):
            self.window.saveSettings()

    def test_it_is_reported(self):
        self.save(PermissionError('read-only file system'))
        message = self.window.statusBar().currentMessage()
        self.assertIn('Could not save the configuration', message)
        self.assertIn('read-only file system', message)

    def test_it_is_logged_with_its_traceback(self):
        with self.assertLogs(qhot.logger, 'ERROR') as logged:
            self.save(OSError('disk full'))
        self.assertIsNotNone(logged.records[0].exc_info)

    def test_a_saved_configuration_is_reported_with_its_name(self):
        name = '/somewhere/QHOT.toml'
        with patch.object(qhot.QtCore, 'QSettings'), \
                patch.object(self.window.save, 'toToml', return_value=name):
            self.window.saveSettings()
        self.assertIn(name, self.window.statusBar().currentMessage())


class TestTheFileMenu(WindowCase):

    '''The actions of the File menu write and read the files that they name.'''

    def setUp(self):
        super().setUp()
        self.data = Path(Window.home.name) / 'data'
        for path in self.data.glob('*'):
            path.unlink()
        self.after(lambda: self.overlay.addTweezer(60., 40.))
        self.after(lambda: self.overlay.addTweezer(90., 70.))

    def files(self):
        return sorted(self.data.glob('*'))

    def trigger(self, action, dialog=None, name=None):
        '''Trigger an action, answering the file dialog with ``name``.'''
        before = set(self.files())
        path = self.data / name if name else None
        answering = saving(path) if dialog is None else patch.object(
            QtWidgets.QFileDialog,
            dialog,
            return_value=(str(path or ''), ''),
        )
        with answering:
            getattr(self.window, action).trigger()
        QtTest.QTest.qWait(50)
        return sorted(set(self.files()) - before)

    def pixels(self, path) -> np.ndarray:
        image = QtGui.QImage(str(path))
        rows = range(image.height())
        columns = range(image.width())
        return np.array([[QtGui.qGray(image.pixel(x, y)) for x in columns]
                         for y in rows])

    def test_save_traps(self):
        (path,) = self.trigger('actionSaveTraps')
        self.assertEqual(path.suffix, '.json')
        self.assertEqual(json.loads(path.read_text()), self.overlay.toList())
        self.assertIn(path.name, self.window.statusBar().currentMessage())

    def test_save_traps_again_goes_to_the_same_file(self):
        (path,) = self.trigger('actionSaveTrapsAs', name='mine.json')
        self.overlay.clearTraps()
        self.assertEqual(self.trigger('actionSaveTraps'), [])    # no new file
        self.assertEqual(json.loads(path.read_text()), [])

    def test_save_traps_as(self):
        (path,) = self.trigger('actionSaveTrapsAs', name='chosen.json')
        self.assertEqual(path.name, 'chosen.json')
        self.assertEqual(len(json.loads(path.read_text())), 2)

    def test_open_traps(self):
        (path,) = self.trigger('actionSaveTrapsAs', name='chosen.json')
        saved = self.overlay.toList()
        self.overlay.clearTraps()
        self.assertEqual(self.overlay.pattern(), ())
        self.trigger('actionOpenTraps', 'getOpenFileName', 'chosen.json')
        self.assertEqual(self.overlay.toList(), saved)
        self.assertIn('chosen.json', self.window.statusBar().currentMessage())

    def test_a_canceled_dialog_changes_nothing(self):
        self.assertEqual(self.trigger('actionSaveTrapsAs'), [])
        self.assertIn('canceled', self.window.statusBar().currentMessage())
        before = self.overlay.toList()
        self.trigger('actionOpenTraps', 'getOpenFileName')
        self.assertEqual(self.overlay.toList(), before)

    def test_save_the_queue_and_open_it_again(self):
        self.window.manager.clear()
        self.window.menuQueue._onTaskSelected('Delay')
        self.window.menuQueue._onTaskSelected('ClearTraps')
        (path,) = self.trigger('actionSaveQueueAs', name='queue.toml')
        saved = tomllib.loads(path.read_text())['tasks']
        self.assertEqual([d['type'] for d in saved], ['Delay', 'ClearTraps'])
        self.window.manager.clear()
        self.trigger('actionOpenQueue', 'getOpenFileName', 'queue.toml')
        self.assertEqual(self.window.manager.toList(), saved)
        self.assertTrue(self.window.manager.paused)  # look before it runs
        self.window.manager.clear()

    def test_a_queue_is_a_toml_file_that_says_what_it_is(self):
        self.window.manager.clear()
        self.window.menuQueue._onTaskSelected('Delay')
        (path,) = self.trigger('actionSaveQueue')
        self.assertEqual(path.suffix, '.toml')
        text = path.read_text()
        self.assertTrue(text.startswith('# A queue of tasks for QHOT.'))
        self.assertIn('[[tasks]]', text)
        self.window.manager.clear()

    def open_by_hand(self, text: str):
        '''Open a queue file that a person wrote.'''
        (self.data / 'by_hand.toml').write_text(text)
        self.window.manager.clear()
        self.trigger('actionOpenQueue', 'getOpenFileName', 'by_hand.toml')

    def message(self) -> str:
        return self.window.statusBar().currentMessage()

    def test_a_queue_that_is_written_by_hand_runs_as_written(self):
        self.open_by_hand('''
# a short experiment
[[tasks]]
type = "Delay"
frames = 12              # settle

[[tasks]]
type = "Move"
x = 100
y = 50.5
step = 2

[[tasks]]
type = "ClearTraps"
''')
        tasks = self.window.manager.scheduled
        self.assertEqual([type(t).__name__ for t in tasks],
                         ['Delay', 'Move', 'ClearTraps'])
        self.assertEqual(tasks[0].frames, 12)
        self.assertEqual((tasks[1].x, tasks[1].y, tasks[1].step),
                         (100, 50.5, 2))
        self.assertIn('Opened queue', self.message())
        self.window.manager.clear()

    def test_a_task_that_leaves_out_its_parameters_has_the_defaults(self):
        self.open_by_hand('[[tasks]]\ntype = "Delay"\n')
        (task,) = self.window.manager.scheduled
        self.assertEqual(task.frames, 30)
        self.window.manager.clear()

    def test_a_mistake_in_the_name_of_a_task_names_it(self):
        with self.assertLogs('QHOT.lib.qfileaction', level='ERROR'):
            self.open_by_hand('[[tasks]]\ntype = "Dely"\n')
        self.assertIn("unknown task type: 'Dely'", self.message())
        self.assertEqual(self.window.manager.scheduled, [])

    def test_a_mistake_in_the_name_of_a_parameter_names_it(self):
        with self.assertLogs('QHOT.lib.qfileaction', level='ERROR'):
            self.open_by_hand('[[tasks]]\ntype = "Delay"\nframe = 5\n')
        self.assertIn("'frame'", self.message())
        self.assertEqual(self.window.manager.scheduled, [])

    def test_a_task_with_no_type_says_so(self):
        with self.assertLogs('QHOT.lib.qfileaction', level='ERROR'):
            self.open_by_hand('[[tasks]]\nframes = 5\n')
        self.assertIn("needs a 'type'", self.message())

    def test_a_fault_in_the_toml_says_where(self):
        with self.assertLogs('QHOT.lib.qfileaction', level='ERROR'):
            self.open_by_hand('[[tasks]]\ntype = Delay\n')
        self.assertIn('line 2', self.message())

    def test_save_the_image(self):
        (path,) = self.trigger('actionSaveImage')
        self.assertEqual(path.suffix, '.png')
        image = QtGui.QImage(str(path))
        self.assertEqual((image.width(), image.height()),
                         self.window.videoScreen.image.image.shape[:2][::-1])

    def test_save_the_image_as(self):
        (path,) = self.trigger('actionSaveImageAs', name='frame.png')
        self.assertEqual(path.name, 'frame.png')
        self.assertFalse(QtGui.QImage(str(path)).isNull())

    def test_save_the_hologram(self):
        (path,) = self.trigger('actionSaveHologram')
        self.assertIn('hologram', path.name)
        np.testing.assert_array_equal(self.pixels(path),
                                      self.window.slm.data)

    def test_save_the_hologram_as(self):
        (path,) = self.trigger('actionSaveHologramAs', name='holo.png')
        self.assertEqual(path.name, 'holo.png')
        np.testing.assert_array_equal(self.pixels(path),
                                      self.window.slm.data)


class TestTheWindowFollowsTheCamera(unittest.TestCase):

    '''The panels of controls scroll, so that they never ask for more height
    than the image has.'''

    @classmethod
    def setUpClass(cls):
        cls.window = Window.window
        cls.window.show()
        QtTest.QTest.qWait(100)

    @classmethod
    def tearDownClass(cls):
        cls.window.hide()

    def camera(self):
        size = self.window.videoScreen.sizeHint()
        return size.width(), size.height()

    def test_the_panels_scroll(self):
        tabs = self.window.tabWidget
        self.assertEqual(tabs.count(), 8)
        for n in range(tabs.count()):
            with self.subTest(tabs.tabText(n)):
                page = tabs.widget(n)
                self.assertIsInstance(page, QtWidgets.QScrollArea)
                self.assertTrue(page.widgetResizable())

    def test_the_panels_do_not_ask_for_more_height_than_the_image_has(self):
        _, height = self.camera()
        self.assertLess(self.window.tabWidget.minimumSizeHint().height(),
                        height)
        self.assertLess(self.window.minimumSizeHint().height(), height)

    def test_the_contents_of_a_panel_are_where_the_program_puts_them(self):
        # the pages are still named, and the widgets are in them
        self.assertIs(self.window.cameraTree.parent(), self.window.videoTab)
        self.assertIsNotNone(self.window.videoTab.layout())
        viewport = self.window.videoTab.parent()
        self.assertIs(viewport.parent(), self.window.videoScroll)


class TestTheCommandLine(unittest.TestCase):
    '''The command line is read before there is a window or a thread.

    ``-h`` once aborted the program (a thread was running when
    ``SystemExit`` left ``main``), and a bad value crashed it.
    '''

    def run_qhot(self, *args: str) -> subprocess.CompletedProcess:
        script = 'from QHOT.qhot import main; main()'
        env = dict(os.environ, QT_QPA_PLATFORM='offscreen')
        return subprocess.run([sys.executable, '-c', script, *args],
                              capture_output=True,
                              text=True,
                              check=False,
                              timeout=120,
                              env=env)

    def test_help_prints_and_ends(self):
        done = self.run_qhot('-h')
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn('camera selection', done.stdout)
        self.assertIn('CGH backend', done.stdout)

    def test_version_prints_and_ends(self):
        from QHOT import __version__
        done = self.run_qhot('--version')
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertTrue(done.stdout.startswith(f'QHOT {__version__} '))

    def test_the_package_runs_as_the_program_does(self):
        done = subprocess.run([sys.executable, '-m', 'QHOT', '--help'],
                              capture_output=True,
                              text=True,
                              check=False,
                              timeout=120,
                              env=dict(os.environ, COLUMNS='80'))
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn('camera selection', done.stdout)
        self.assertIn('CGH backend', done.stdout)

    def test_log_level_is_in_the_help(self):
        done = self.run_qhot('-h')
        self.assertIn('--log-level', done.stdout)

    def test_a_bad_log_level_ends_with_a_message(self):
        done = self.run_qhot('--log-level', 'loud')
        self.assertEqual(done.returncode, 2)
        self.assertIn('invalid choice', done.stderr)
        self.assertNotIn('Traceback', done.stderr)

    def run_main_that(self, *failures: str) -> subprocess.CompletedProcess:
        '''Run the program, with the parts named in ``failures`` broken.'''
        script = (
            'from contextlib import ExitStack\n'
            'from unittest.mock import patch\n'
            'import QHOT.qhot as q\n'
            'with ExitStack() as broken:\n'
            + ''.join(f'    broken.enter_context({f})\n' for f in failures)
            + '    q.main()\n')
        env = dict(os.environ, QT_QPA_PLATFORM='offscreen')
        return subprocess.run([sys.executable, '-c', script],
                              capture_output=True,
                              text=True,
                              check=False,
                              timeout=120,
                              env=env)

    def test_what_cannot_be_made_ends_with_a_message_not_a_traceback(self):
        raises = 'side_effect=RuntimeError("it is broken")'
        for what, failures in (
                ('the SLM',
                 (f'patch.object(q, "choose_slm", {raises})',)),
                ('the hologram engine',
                 (f'patch.object(q, "choose_cgh", {raises})',)),
                ('the camera',
                 ('patch.object(q.QCameraOpener, "waitForCamera", '
                  'lambda self: setattr(self, "reason", "it is broken") '
                  'or False)',)),
                ('the controls of the camera',
                 (f'patch.object(q.chooser, "make_tree", {raises})',))):
            with self.subTest(what):
                done = self.run_main_that(*failures)
                self.assertEqual(done.returncode, 1, done.stderr)
                self.assertIn('Error: it is broken', done.stderr)
                self.assertNotIn('Traceback', done.stderr)

    def test_an_unknown_option_ends_with_a_message(self):
        done = self.run_qhot('--no-such-option')
        self.assertEqual(done.returncode, 2, done.stderr)
        self.assertIn('unrecognized arguments', done.stderr)
        self.assertNotIn('Traceback', done.stderr)

    def test_a_name_that_no_camera_has_ends_with_a_message(self):
        done = self.run_qhot('-c', 'no such camera')
        self.assertEqual(done.returncode, 1, done.stderr)
        self.assertIn('Error: No camera could be opened', done.stderr)
        self.assertNotIn('Traceback', done.stderr)


class TestTheNameOfAVideo(WindowCase):

    '''A recording that is not given a name of its own is written to a file
    of its own, in the data directory, and not over the last one.'''

    def setUp(self):
        super().setUp()
        self.dvr = self.window.dvr
        self.datadir = self.window.save.datadir
        self.window._offerVideoName()           # a name that is not used
        self.addCleanup(self.window._offerVideoName)

    def test_the_recorder_offers_a_timestamped_name_in_the_data_directory(self):
        path = Path(self.dvr.filename)
        self.assertEqual(path.parent, self.datadir)
        self.assertRegex(path.name, r'^video_\d{8}_\d{6}(_\d+)?\.mkv$')

    def test_another_name_is_offered_when_a_recording_is_over(self):
        offered = self.dvr.filename
        Path(offered).touch()                   # what the recording wrote
        self.dvr.recording.emit(False)
        self.assertNotEqual(self.dvr.filename, offered)
        self.assertEqual(Path(self.dvr.filename).parent, self.datadir)

    def test_a_name_that_the_user_chose_is_kept(self):
        mine = str(self.datadir / 'mine.mkv')
        self.dvr.filename = mine
        self.dvr.recording.emit(False)
        self.assertEqual(self.dvr.filename, mine)

    def test_nothing_changes_when_a_recording_starts(self):
        offered = self.dvr.filename
        self.dvr.recording.emit(True)
        self.assertEqual(self.dvr.filename, offered)

    def test_two_recordings_in_a_row_are_two_files(self):
        from QHOT.lib.tasks.recording import startRecording
        names = []
        done = QtTest.QSignalSpy(self.dvr.recording)    # on, and off
        for n in range(1, 3):
            names.append(self.dvr.filename)
            startRecording(self.dvr, self.window.save, '', nframes=3)
            self.assertTrue(wait_for(lambda n=n: len(done) >= 2 * n, 8000),
                            'the recording did not end')
        self.assertEqual(len(set(names)), 2)
        for name in names:
            self.assertTrue(Path(name).exists(), name)
        self.assertNotIn(self.dvr.filename, names)


class TestTheFileBesideAVideo(WindowCase):

    '''A recording of the real window, with the real camera, leaves a file
    that says how the camera was set, what the calibration was and where
    the traps were.'''

    def setUp(self):
        super().setUp()
        self.dvr = self.window.dvr
        self.datadir = self.window.save.datadir
        self.window._offerVideoName()
        self.addCleanup(self.window._offerVideoName)

    def record(self, filename='', frames=8):
        from QHOT.lib.tasks.recording import startRecording
        done = QtTest.QSignalSpy(self.dvr.recording)
        startRecording(self.dvr, self.window.save, filename, nframes=frames)
        self.assertTrue(wait_for(lambda: len(done) >= 2, 8000),
                        'the recording did not end')
        QtTest.QTest.qWait(100)

    def read(self, video):
        with open(Path(video).with_suffix('.toml'), 'rb') as f:
            return tomllib.load(f)

    def test_there_is_one_beside_the_video(self):
        video = self.dvr.filename
        self.record()
        self.assertTrue(Path(video).exists())
        self.assertTrue(Path(video).with_suffix('.toml').exists())

    def test_it_has_the_settings_of_the_camera(self):
        video = self.dvr.filename
        self.record()
        settings = self.read(video)['camera']['settings']
        camera = Window.camera
        self.assertEqual(settings, {name: camera.get(name)
                                    for name in camera.properties})

    def test_it_has_the_frames_the_calibration_and_the_traps(self):
        self.overlay.clearTraps()
        self.overlay.addTweezer(60., 40.)
        video = self.dvr.filename
        self.record(frames=8)
        data = self.read(video)
        self.assertEqual(data['recording']['frames'], 8)
        self.assertEqual(data['cgh']['wavelength'], self.cgh.wavelength)
        (trap,) = data['traps']
        self.assertAlmostEqual(trap['x'], 60.)
        self.overlay.clearTraps()

    def test_a_task_that_names_the_file_is_the_name_the_recorder_shows(self):
        mine = str(self.datadir / 'mine.mkv')
        self.record(filename=mine, frames=3)
        self.assertEqual(self.dvr.filename, mine)
        self.assertTrue(Path(mine).with_suffix('.toml').exists())


class TestRecordingInAQueue(WindowCase):

    '''The tasks that record, on the real recorder, camera and window.'''

    def setUp(self):
        super().setUp()
        self.manager = self.window.manager
        self.dvr = self.window.dvr
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.video = Path(folder.name) / 'run.mkv'
        self.addCleanup(self.window._offerVideoName)
        self.addCleanup(self.manager.clear)
        self.addCleanup(self.dvr.recorder.stop)
        self.failed = QtTest.QSignalSpy(self.manager.failed)

    def run_queue(self, *tasks):
        self.manager.load(list(tasks))
        self.manager.pause(False)
        self.assertTrue(wait_for(
            lambda: self.manager.paused or len(self.failed)))
        self.assertEqual(len(self.failed), 0)

    def assertRecorded(self):
        self.assertFalse(self.dvr.recorder.isRecording())
        self.assertGreater(len(formats.openVideo(str(self.video))), 5)

    def test_start_and_stop(self):
        self.run_queue(
            dict(type='StartRecording', filename=str(self.video)),
            dict(type='Delay', frames=10),
            dict(type='StopRecording'))
        self.assertRecorded()

    def test_record(self):
        self.run_queue(
            dict(type='Record', filename=str(self.video), nframes=10))
        self.assertRecorded()

    def test_the_screen_shows_the_traps(self):
        shape = Window.camera.read()[1].shape[:2]
        self.overlay.addTweezer(60., 40.)
        self.run_queue(
            dict(
                type='StartRecording',
                filename=str(self.video),
                source='screen',
            ),
            dict(type='MoveTraps', dx=30., step=2.),
            dict(type='StopRecording'))
        self.assertRecorded()
        frames = formats.openVideo(str(self.video))
        self.assertEqual(frames[0].shape, (*shape, 3))
        about = tomllib.loads(self.video.with_suffix('.toml').read_text())
        self.assertEqual(about['recording']['source'], 'screen')

    def test_the_record_button_records_the_camera_again(self):
        self.test_the_screen_shows_the_traps()
        self.assertIs(self.dvr.recorder.source, self.window.source)

    def test_nobody_else_gets_the_pictures_of_the_screen(self):
        shapes = set()
        self.window.videoScreen.newFrame.connect(
            lambda frame, _: shapes.add(frame.shape[:2]))
        self.test_the_screen_shows_the_traps()
        self.assertEqual(shapes, {Window.camera.read()[1].shape[:2]})

    def test_no_pictures_are_taken_while_nobody_records(self):
        with patch.object(QScreenSource, '_picture') as picture:
            QtTest.QTest.qWait(200)
        picture.assert_not_called()

    def test_the_record_button(self):
        self.dvr.filename = str(self.video)
        written = QtTest.QSignalSpy(self.dvr.recorder.frameNumber)
        self.dvr.recordButton.click()
        self.assertTrue(wait_for(lambda: len(written) >= 10))
        self.dvr.stopButton.click()
        wait_for(lambda: not self.dvr.recorder.isRecording())
        self.assertRecorded()

    def test_the_status_bar_says_why_a_queue_failed(self):
        self.manager.load([dict(type='LoadTraps', filename='/none.json')])
        self.manager.pause(False)
        self.assertTrue(wait_for(lambda: len(self.failed)))
        self.assertIn('/none.json', self.window.statusBar().currentMessage())


class TestTheSLMChangesSize(WindowCase):

    def test_the_user_is_told_and_the_program_goes_on(self):
        self.window._showHologram(np.zeros((3, 4), np.uint8))
        self.assertIn('SLM', self.window.statusBar().currentMessage())


class TestTheTasksMenu(WindowCase):

    def test_add_tweezer_comes_before_clear_traps(self):
        actions = self.window.menuTasks.actions()
        names = [a.text() for a in actions]
        self.assertLess(names.index('Add &Tweezer'),
                        actions.index(self.window.actionClearTraps))


class TestTheDefaultAxis(unittest.TestCase):
    '''The optical axis starts at the middle of the video.'''

    def test_it_is_the_middle_of_the_video(self):
        cgh = QCGH()
        qhot.centerAxis(cgh, QtCore.QSize(1280, 1024))
        self.assertEqual((cgh.xc, cgh.yc), (640., 512.))

    def test_a_camera_that_cannot_tell_leaves_it(self):
        cgh = QCGH()
        qhot.centerAxis(cgh, QtCore.QSize(0, 0))
        self.assertEqual((cgh.xc, cgh.yc), (320., 240.))


class TestPhasesOfTheHologram(WindowCase):
    '''The Traps tab shows the phases that are in the optimized hologram.'''

    def test_the_tab_follows_the_hologram_and_the_traps_do_not_change(self):
        self.addCleanup(setattr, self.cgh, 'iterations', 0)
        traps = [QTweezer(r=(200. + 60. * n, 200., 0.), phase=0.)
                 for n in range(4)]
        self.after(lambda: self.overlay.addTrap(traps))
        fields = [self.window.traps._trapWidgets[t].wid['phase'] for t in traps]
        shown = lambda: [f.value for f in fields]
        pattern, undoable = self.overlay.pattern(), self.overlay.undoStack.count()
        self.assertEqual(shown(), [0.] * 4)
        self.after(lambda: setattr(self.cgh, 'iterations', 5))
        self.assertNotEqual(self.cgh.phases(pattern), [0.] * 4)
        self.assertTrue(wait_for(lambda: shown() == self.cgh.phases(pattern)))
        self.assertEqual(self.overlay.pattern(), pattern)
        self.assertEqual(self.overlay.undoStack.count(), undoable)
        self.after(lambda: setattr(self.cgh, 'iterations', 0))
        self.assertTrue(wait_for(lambda: shown() == [0.] * 4))


class TestTheAddTrapMenu(WindowCase):
    '''A trap that the menu adds is on the optical axis, as calibrated.'''

    def setUp(self):
        super().setUp()
        self.axis = (self.cgh.xc, self.cgh.yc)
        self.addCleanup(self.restoreAxis)

    def restoreAxis(self):
        self.cgh.xc, self.cgh.yc = self.axis

    def add(self, name):
        menu = self.window.menuAddTrap
        menu.aboutToShow.emit()             # as the menu does when it opens
        action = next(a for a in menu.actions() if a.text() == name)
        action.trigger()

    def test_the_trap_is_where_the_axis_was_calibrated(self):
        self.cgh.xc, self.cgh.yc = 123., 77.
        self.add('QTweezer')
        (trap,) = [self.overlay.groupOf(t) for t in list(self.overlay.leaves())]
        np.testing.assert_allclose(trap.r[:2], [123., 77.])

    def test_every_kind_of_trap_can_be_undone_and_done_again(self):
        stack = self.overlay.undoStack
        for action in self.window.menuAddTrap.actions():
            with self.subTest(kind=action.text()):
                self.add(action.text())
                (trap,) = self.overlay
                before = self.overlay.toList()
                stack.undo()
                self.assertEqual(self.overlay.toList(), [])
                stack.redo()
                self.assertEqual(list(self.overlay), [trap])
                self.assertEqual(self.overlay.toList(), before)
                self.overlay.clearTraps()


class TestStartingUp(unittest.TestCase):
    '''What main() and the window do when something is missing.'''

    def test_no_saved_configuration_is_not_a_warning(self):
        # The first launch on a machine has no configuration file.
        window = MagicMock()
        window.save.fromToml.return_value = ''
        window.SETTINGS = qhot.QHOT.SETTINGS
        with patch.object(qhot.QtCore, 'QSettings') as settings, \
                patch.object(qhot.QtCore.QTimer, 'singleShot'):
            settings.return_value.value.return_value = None
            with self.assertNoLogs(qhot.logger, 'WARNING'):
                qhot.QHOT.restoreSettings(window)
        message = window.setStatus.call_args.args[0]
        self.assertIn('defaults', message)

    parser = MagicMock(
        return_value=MagicMock(**{'parse_args.return_value': Namespace()}))

    def test_a_flag_that_does_not_exist_ends_the_program(self):
        # it ends before there is a window or a thread
        errors = io.StringIO()
        with patch.object(sys, 'argv', ['qhot', '--fake-slim']), \
                patch.object(qhot, 'splash') as splash, \
                contextlib.redirect_stderr(errors):
            with self.assertRaises(SystemExit) as raised:
                qhot.main()
        self.assertEqual(raised.exception.code, 2)
        self.assertIn('--fake-slim', errors.getvalue())
        splash.assert_not_called()

    def test_a_failure_to_make_the_slm_stops_the_camera_thread(self):
        opener = MagicMock()
        screen = MagicMock()
        failing = MagicMock(side_effect=RuntimeError('no SLM'))
        with patch.object(qhot.pg, 'mkQApp'), \
                patch.object(qhot, 'build_parser', self.parser), \
                patch.object(qhot, 'splash', return_value=screen), \
                patch.object(qhot, 'say'), \
                patch.object(qhot, 'QCameraOpener', return_value=opener), \
                patch.object(qhot, 'choose_slm', failing):
            with self.assertRaises(SystemExit) as raised:
                qhot.main()
        opener.stop.assert_called_once()
        screen.close.assert_called_once()
        self.assertIn('no SLM', str(raised.exception))

    def test_a_failure_to_make_the_engine_stops_the_camera_thread(self):
        opener = MagicMock()
        failing = MagicMock(side_effect=RuntimeError('no engine'))
        with patch.object(qhot.pg, 'mkQApp'), \
                patch.object(qhot, 'build_parser', self.parser), \
                patch.object(qhot, 'splash'), \
                patch.object(qhot, 'say'), \
                patch.object(qhot, 'QCameraOpener', return_value=opener), \
                patch.object(qhot, 'choose_slm'), \
                patch.object(qhot, 'choose_cgh', failing):
            with self.assertRaises(SystemExit):
                qhot.main()
        opener.stop.assert_called_once()


if __name__ == '__main__':
    unittest.main()

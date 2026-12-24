'''Unit tests for the screen as a source of frames.'''
import os
import subprocess
import sys
import unittest
from unittest.mock import patch

import numpy as np
from qtpy import QtTest, QtWidgets

from QHOT.lib.qhotscreen import QHOTScreen
from QHOT.lib.qscreensource import QScreenSource

app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


class TestThePictures(unittest.TestCase):

    '''A pixel of a picture is that pixel of the camera.'''

    def setUp(self):
        self.screen = QHOTScreen()
        self.addCleanup(self.screen.close)
        self.screen.resize(500, 300)        # bars at the left and right
        self.screen.show()
        self.frame = np.zeros((480, 640), np.uint8)
        self.frame[:, :40] = 255            # the left edge is white,
        self.frame[-40:] = 255              # and so is the bottom
        self.source = QScreenSource(self.screen)
        self.pictures = []
        self.source.newFrame.connect(
            lambda picture, _: self.pictures.append(picture))

    def show(self):
        '''Show the frame, as the camera does, and return the picture.'''
        height, width = self.frame.shape
        self.screen.view.setRange(
            xRange=(0, width), yRange=(0, height), padding=0)
        QtTest.QTest.qWait(20)
        self.screen._ready = True
        self.screen.setImage(self.frame)
        return self.pictures[-1]

    def assertWhole(self, picture):
        '''The four corners of the picture are those of the frame.'''
        self.assertEqual(picture.shape, (480, 640, 3))
        for y, x in ((10, 10), (10, 630), (470, 10), (470, 630), (240, 80),
                     (430, 320)):
            self.assertAlmostEqual(
                int(picture[y, x, 0]), int(self.frame[y, x]), delta=8)

    def test_it_is_the_whole_video_without_the_bars(self):
        self.assertWhole(self.show())

    def test_it_does_not_depend_on_the_window(self):
        self.show()
        self.screen.resize(300, 420)
        self.assertWhole(self.show())

    def test_a_trap_is_where_the_camera_has_it(self):
        self.screen.overlay.addTweezer(400., 100.)
        picture = self.show()
        red, green, _ = picture[100, 400].astype(int)
        self.assertGreater(green, red + 40)
        self.assertEqual(picture[100, 300].max(), 0)

    def test_the_rate_is_that_of_the_frames_that_are_shown(self):
        self.screen.framerate = 30
        module = 'QHOT.lib.qscreensource.perf_counter'
        with patch(module, side_effect=[1., 1.05, 1.1, 1.15]):
            for _ in range(4):
                self.show()
        self.assertAlmostEqual(self.source.fps, 20.)

    def test_the_rate_is_that_of_the_screen_until_it_shows_frames(self):
        self.screen.framerate = 25
        self.assertEqual(self.source.fps, 25.)

    def test_it_takes_no_more_pictures_than_it_is_asked_for(self):
        self.show()
        source = QScreenSource(self.screen, framerate=10)
        pictures = []
        source.newFrame.connect(lambda picture, _: pictures.append(picture))
        times = [100. + n / 30. for n in range(60)]        # two seconds
        with patch('QHOT.lib.qscreensource.perf_counter', side_effect=times):
            for _ in times:
                source._grab(self.frame, None)
        self.assertAlmostEqual(len(pictures), 20, delta=1)
        self.assertAlmostEqual(source.fps, 10., delta=0.6)

    def test_an_odd_size_is_made_even_for_the_encoders(self):
        self.frame = self.frame[:-1, :-1]
        self.assertEqual(self.show().shape, (478, 638, 3))

    @unittest.skipIf('QT_SCALE_FACTOR' in os.environ, 'it is the one')
    def test_a_display_with_two_pixels_to_a_point(self):
        done = subprocess.run(
            [sys.executable, __file__],
            env=os.environ | {'QT_SCALE_FACTOR': '2'},
            capture_output=True,
            text=True,
        )
        self.assertEqual(done.returncode, 0, done.stderr)


if __name__ == '__main__':
    unittest.main()

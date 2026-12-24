'''The video screen as a source of frames: for a recording of what it shows,
or for visitors who watch.'''
from __future__ import annotations

from collections import deque
from time import perf_counter
from typing import Any

import numpy as np
from qtpy import QtCore, QtGui
import pyqtgraph as pg

from QVideo.lib import FrameSink


__all__ = ['QScreenSource']


class QScreenSource(FrameSink, QtCore.QObject):

    '''What a video screen shows, as a source for a recorder or a web page.

    The frames of the camera do not have the markers of the traps, which
    the screen draws over them.  This takes a picture of the screen for
    each frame that it shows: the video with its filters, the traps and
    the selection box.  It takes none while nobody listens.

    A picture has the size of the frame, whatever the size of the window
    and the resolution of the display, so a pixel of the picture is that
    pixel of the camera, and the window can be resized meanwhile.

    It is a sink of the screen, so a recorder can follow it back through
    the filters to the camera, and describe both.

    Parameters
    ----------
    screen : QVideoScreen
        The screen.
    parent : QObject, optional
        Its owner.
    framerate : float, optional
        The most pictures a second.  A picture takes the time of the
        interface, so ask for no more than are used.  Default: one for
        each frame that the screen shows.

    Signals
    -------
    newFrame : Signal(numpy.ndarray, FrameInfo)
        Emitted with a picture of the screen, and the info of the frame
        of the camera that it shows.
    lost : Signal(str)
        Emitted when the camera is lost, with the reason.
    '''

    #: Emitted with a picture of the screen for each frame that it shows.
    newFrame = QtCore.Signal(np.ndarray, object)
    #: Emitted when the camera is lost, with the reason.
    lost = QtCore.Signal(str)

    def __init__(self,
                 screen: Any,
                 parent: QtCore.QObject | None = None,
                 framerate: float | None = None) -> None:
        super().__init__(parent)
        self._interval = 1. / framerate if framerate else 0.    # [s]
        self._next = 0.                     # when a picture is due [s]
        self._times: deque[float] = deque(maxlen=30)    # of frames shown [s]
        self.source = screen

    def _attach(self, source: Any) -> None:
        source.newFrame.connect(self._grab)

    def _detach(self, source: Any) -> None:
        source.newFrame.disconnect(self._grab)

    @property
    def fps(self) -> float:
        '''The rate of the pictures [frames per second].

        This is the rate of the last frames that the screen showed, which is
        less than its ``framerate``: a video that said 30 would play too
        fast.  Until there are some, it is what the screen says.
        '''
        times = self._times
        if len(times) < 2:
            screen: Any = self.source
            return screen.fps
        return (len(times) - 1) / (times[-1] - times[0])

    @QtCore.Slot(np.ndarray, object)
    def _grab(self, frame: np.ndarray, info: object) -> None:
        '''Take a picture of the screen, if somebody wants it.'''
        now = perf_counter()
        if now < self._next:
            return
        # on a clock of its own, so that the rate is right on the average
        self._next = max(self._next + self._interval, now)
        self._times.append(now)
        if self.receivers(self.newFrame):
            height, width = frame.shape[:2]
            self.newFrame.emit(self._picture(width, height), info)

    def _picture(self, width: int, height: int) -> np.ndarray:
        '''Return the video as the screen shows it, as an RGB array.

        The part of the screen that has the video is drawn in an image of
        *width* by *height* pixels, less one if that is odd, because video
        encoders need an even number.
        '''
        screen: Any = self.source
        view = screen.viewport()
        video = screen.viewportTransform().mapRect(
            screen.image.mapRectToScene(screen.image.boundingRect()))
        pixmap = view.grab()
        scale = pixmap.devicePixelRatio()       # 2 on a Retina display
        pixmap.setDevicePixelRatio(1.)
        shown = QtCore.QRectF(video.topLeft() * scale, video.size() * scale)
        image = QtGui.QImage(
            width, height, QtGui.QImage.Format.Format_RGBA8888)
        painter = QtGui.QPainter(image)
        painter.setRenderHint(
            QtGui.QPainter.RenderHint.SmoothPixmapTransform)
        painter.drawPixmap(
            QtCore.QRectF(0., 0., width, height), pixmap, shown)
        painter.end()
        pixels = pg.functions.ndarray_from_qimage(image)
        return pixels[:height // 2 * 2, :width // 2 * 2, :3].copy()

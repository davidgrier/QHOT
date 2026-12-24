'''The Share tab: the video on phones and tablets, and traps by touch.'''
from __future__ import annotations

from typing import TYPE_CHECKING, cast

from qtpy import QtCore, QtWidgets

from QVideo.lib import QVideoSource
from QVideo.screens.web import QWebScreen
from QVideo.widgets import QWebSharePanel

from QHOT.lib.qscreensource import QScreenSource
from QHOT.lib.traps.qtouchcontrol import QTouchControl

if TYPE_CHECKING:
    from QHOT.lib.qhotscreen import QHOTScreen


__all__ = ['QShareWidget']


class QShareWidget(QtWidgets.QWidget):

    '''Shares the video with a group, and lets one tablet move the traps.

    **Share the video** shows the QR code for those who watch.  **Remote
    control**, while the video is shared, shows the code for the tablet
    instead; those who watch go on watching.  Both are off when the program
    starts.  They are two web screens, because their rules differ:

    - Everybody on the network can watch the video.  They see what the screen
      shows, with the traps.
    - One tablet at a time can move the traps.  It must pair, which it can only
      while its code is on the screen, and the operator is asked before it has
      control.  Its page draws the traps itself, so that they keep up with
      the fingers when the video does not.  It works without encryption, which
      a tablet would need a certificate for: the panel warns of it.

    Turning to another tab changes nothing for those who are connected.

    Parameters
    ----------
    parent : QWidget, optional
        The widget that this one belongs to.

    Attributes
    ----------
    web : QWebScreen
        Serves the video to those who watch, small and slow enough for a room
        full of phones.
    tablet : QWebScreen
        Serves the video to the tablet that moves the traps.
    touch : QTouchControl
        Moves the traps as the fingers on the tablet do.  It is there after
        :meth:`connectTo`.
    '''

    def __init__(self, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self.web = QWebScreen(access=False, maxWidth=800, framerate=10)
        self.tablet = QWebScreen(
            port=8081,
            framerate=20,
            controlOverHttp=True,
            touch='drag a trap to move it, '
                  'turn a group with two fingers, '
                  'double-tap to add or remove a trap, '
                  'draw a box around traps to group them, '
                  'and hold a trap to take it out of its group')
        self._setupUi()

    def _setupUi(self) -> None:
        self.watch = QtWidgets.QCheckBox('Share the video')
        self.control = QtWidgets.QCheckBox('Remote control')
        self.control.setToolTip('Let a tablet move the traps')
        self.control.setEnabled(False)
        self.watchPanel = QWebSharePanel(self.web)
        self.controlPanel = QWebSharePanel(self.tablet)
        # for a visitor who comes while the other code is on the screen
        self.address = QtWidgets.QLabel()
        self.address.setWordWrap(True)
        self.address.setTextInteractionFlags(
            QtCore.Qt.TextInteractionFlag.TextSelectableByMouse)
        layout = QtWidgets.QVBoxLayout(self)
        for widget in (self.watch, self.control, self.watchPanel,
                       self.controlPanel, self.address):
            layout.addWidget(widget)
        layout.addStretch()
        self._showCode()
        self.watch.toggled.connect(self._setWatch)
        self.control.toggled.connect(self._setControl)

    def _showCode(self) -> None:
        '''Show the code for the tablet if there is remote control, and
        otherwise the one for those who watch, if the video is shared.'''
        control = self.control.isChecked()
        self.watchPanel.setVisible(self.watch.isChecked() and not control)
        self.controlPanel.setVisible(control)
        self.address.setVisible(control)

    def connectTo(self, screen: QHOTScreen, source: QVideoSource) -> None:
        '''Say what is shared.

        Parameters
        ----------
        screen : QHOTScreen
            The screen that visitors see, whose traps a tablet moves.
        source : QVideoSource
            The video without the traps, for the tablet.
        '''
        self._screen = screen
        self._source = source
        # A picture of the screen takes time, so there is a source only while
        # the video is shared.
        self._pictures = QScreenSource(screen,
                                       self,
                                       framerate=self.web.framerate)
        self.touch = QTouchControl(self.tablet,
                                   screen.overlay,
                                   self._imageSize,
                                   self)

    def _imageSize(self) -> tuple[float, float]:
        '''Return the width and height of the image on the screen.'''
        rect = self._screen.image.boundingRect()
        return rect.width(), rect.height()

    def stop(self) -> None:
        '''Stop sharing, and leave the traps where they are.'''
        self.watch.setChecked(False)

    @QtCore.Slot(bool)
    def _setWatch(self, state: bool) -> None:
        '''Serve the video to those who watch, or stop.'''
        if state:
            # a stand-in for a source: it has what a sink uses
            self.web.source = cast(QVideoSource, self._pictures)
            self.web.start(fallback=True)
            self.address.setText(
                f'Visitors can still watch at {self.web.url}')
        else:
            self.control.setChecked(False)
            self.web.stop()
            self.web.source = None
            self.web.unblock()
        self.control.setEnabled(state)
        self._showCode()

    @QtCore.Slot(bool)
    def _setControl(self, state: bool) -> None:
        '''Let a tablet pair and ask for the traps, or disconnect it.'''
        if state:
            self.tablet.source = self._source
            self.tablet.start(fallback=True)
            self.touch.start()
        else:
            self.touch.stop()
            self.tablet.revoke()
            self.tablet.stop()
            self.tablet.source = None
        self._showCode()


if __name__ == '__main__':  # pragma: no cover
    app = QtWidgets.QApplication([])
    widget = QShareWidget()
    widget.show()
    app.exec()

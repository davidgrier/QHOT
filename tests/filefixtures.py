'''A file helper that works in a temporary home, and dialogs that answer.'''
import contextlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from qtpy import QtWidgets

from QHOT.lib.qsavefile import QSaveFile

app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


@contextlib.contextmanager
def saving(path=None):
    '''Type ``path`` in the dialog that asks for the file to write, and accept
    it, or cancel the dialog.

    The dialog is Qt's own, which is only not shown, and what it offered is in
    the ``offered`` of the object that this yields.
    '''
    seen = MagicMock(offered=None)

    def answer(dialog):
        seen.offered = (dialog.parent(),
                        dialog.selectedFiles()[0],
                        ';;'.join(dialog.nameFilters()))
        if path:
            name = dialog.findChild(QtWidgets.QLineEdit, 'fileNameEdit')
            name.setText(str(path))
        return bool(path)

    with patch.object(QtWidgets.QFileDialog, 'exec', answer):
        yield seen


class FileCase(unittest.TestCase):

    '''A window, a ``QSaveFile`` in a temporary home, and its data directory.'''

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.home = Path(self._tmp.name)
        self.window = QtWidgets.QMainWindow()
        with patch.object(Path, 'home', return_value=self.home):
            self.files = QSaveFile(self.window)
        self.data = self.files.datadir

    def tearDown(self):
        self.window.close()
        self._tmp.cleanup()

    def written(self):
        '''The files in the data directory.'''
        return sorted(self.data.glob('*'))

    @contextlib.contextmanager
    def answering(self, dialog: str, path=None):
        '''Answer the file dialog ``dialog`` with ``path``, or cancel it.'''
        answer = (str(path), '') if path else ('', '')
        with patch.object(
            QtWidgets.QFileDialog,
            dialog,
            return_value=answer,
        ) as mock:
            yield mock

    def saving(self, path=None):
        '''Answer the dialog of Save As with ``path``, or cancel it.'''
        return saving(path)

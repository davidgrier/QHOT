'''Unit tests for LoadTraps.'''
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from qtpy import QtWidgets

from QHOT.lib.qsavefile import QSaveFile
from QHOT.lib.tasks.qtask import QTask
from QHOT.lib.traps.qtrapoverlay import QTrapOverlay
from QHOT.tasks.loadtraps import LoadTraps
from QHOT.traps import QTweezer

try:
    from taskmanagers import attached
except ImportError:  # run from the root of the repository
    from tests.taskmanagers import attached

app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def _run(task):
    task._start()
    task._step()


def files():
    '''Return a file helper that reads files, in no directory of the user.'''
    with tempfile.TemporaryDirectory() as home, \
            patch.object(Path, 'home', return_value=Path(home)):
        return QSaveFile(QtWidgets.QMainWindow())


class TestLoadTrapsInit(unittest.TestCase):

    def test_registered_in_registry(self):
        self.assertIn('LoadTraps', QTask._registry)

    def test_duration_is_zero(self):
        self.assertEqual(LoadTraps().duration, 0)

    def test_default_filename_empty(self):
        self.assertEqual(LoadTraps().filename, '')

    def test_explicit_filename_stored(self):
        task = LoadTraps(filename='/tmp/traps.json')
        self.assertEqual(task.filename, '/tmp/traps.json')

    def test_parameters_declared(self):
        names = [p['name'] for p in LoadTraps.parameters]
        self.assertIn('filename', names)


class TestLoadTrapsExecution(unittest.TestCase):

    def setUp(self):
        self.overlay = MagicMock()
        self.save = files()
        self.trap_data = [{'type': 'QTweezer', 'x': 10., 'y': 20., 'z': 0.}]
        self.tmp = tempfile.NamedTemporaryFile(
            suffix='.json', mode='w', delete=False)
        json.dump(self.trap_data, self.tmp)
        self.tmp.close()

    def test_from_list_called_with_file_contents(self):
        task = self.attach(LoadTraps(filename=self.tmp.name))
        _run(task)
        self.overlay.fromList.assert_called_once_with(self.trap_data)

    def attach(self, task):
        return attached(task, overlay=self.overlay, save=self.save)

    def test_empty_filename_fails_and_leaves_the_traps(self):
        task = self.attach(LoadTraps(filename=''))
        _run(task)
        self.assertEqual(task.state, QTask.State.FAILED)
        self.overlay.fromList.assert_not_called()

    def test_a_file_that_is_not_there_fails_and_leaves_the_traps(self):
        task = self.attach(LoadTraps(filename=self.tmp.name + '.missing'))
        _run(task)
        self.assertEqual(task.state, QTask.State.FAILED)
        self.overlay.fromList.assert_not_called()

    def test_completes_after_one_step(self):
        task = self.attach(LoadTraps(filename=self.tmp.name))
        _run(task)
        self.assertEqual(task.state, QTask.State.COMPLETED)


class TestLoadTrapsSerialization(unittest.TestCase):

    def test_to_dict_includes_type(self):
        self.assertEqual(LoadTraps().toDict()['type'], 'LoadTraps')

    def test_round_trip(self):
        task = LoadTraps(filename='/tmp/traps.json')
        restored = QTask.fromDict(task.toDict())
        self.assertIsInstance(restored, LoadTraps)
        self.assertEqual(restored.filename, '/tmp/traps.json')


if __name__ == '__main__':  # pragma: no cover
    unittest.main()


class TestAFileThatCannotBeUsed(unittest.TestCase):

    '''The traps, and what can be undone, are left as they were.'''

    def test_the_traps_are_kept(self):
        overlay = QTrapOverlay()
        overlay.addTweezer(1., 2.)
        before = overlay.pattern()
        good = QTweezer().toDict()
        for bad in ([good, {'type': 'QTweezer', 'x': 1.}],
                    [good, {'type': 'QNothing'}],
                    {'settings': 1}):
            with self.subTest(bad=bad):
                with self.assertRaises((KeyError, TypeError)):
                    overlay.fromList(bad)
                self.assertEqual(overlay.pattern(), before)
                self.assertTrue(overlay.undoStack.canUndo())

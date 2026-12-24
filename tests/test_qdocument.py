'''Unit tests for QDocument, as QJsonDocument makes it concrete.'''
import json
import unittest
from pathlib import Path
from unittest.mock import MagicMock

from qtpy import QtCore, QtGui, QtTest, QtWidgets

from QHOT.lib.qdocument import QDocument
from QHOT.lib.qjsondocument import QJsonDocument

try:
    from filefixtures import FileCase
except ImportError:  # run from the root of the repository
    from tests.filefixtures import FileCase

app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


class DocumentCase(FileCase):

    def setUp(self):
        super().setUp()
        self.content = [{'type': 'QTweezer', 'x': 1.5}]
        self.loaded = []
        self.document = QJsonDocument(
            'traps',
            'Trap Configuration',
            dump=lambda: self.content,
            load=self.loaded.append,
            files=self.files,
            parent=self.window,
        )
        self.status = QtTest.QSignalSpy(self.document.status)

    def message(self) -> str:
        return self.status[len(self.status) - 1][0]


class TestSave(DocumentCase):

    def test_with_no_file_it_writes_one_with_a_timestamped_name(self):
        self.document.save()
        (path,) = self.written()
        self.assertTrue(path.name.startswith('traps_'))
        self.assertEqual(path.suffix, '.json')
        self.assertEqual(json.loads(path.read_text()), self.content)

    def test_the_file_is_remembered(self):
        self.document.save()
        (path,) = self.written()
        self.assertEqual(self.document.filename, str(path))

    def test_it_saves_to_the_same_file_again(self):
        self.document.save()
        self.content = [{'type': 'QTweezer', 'x': 9.}]
        self.document.save()
        (path,) = self.written()
        self.assertEqual(json.loads(path.read_text()), self.content)

    def test_what_is_saved_is_the_document_as_it_is_then(self):
        self.content = []
        self.document.save()
        self.content = ['later']
        self.document.save()
        (path,) = self.written()
        self.assertEqual(json.loads(path.read_text()), ['later'])

    def test_it_says_where_it_saved(self):
        self.document.save()
        self.assertEqual(self.message(),
                         f'Saved traps to {self.document.filename}')

    def test_a_file_that_cannot_be_written_is_reported_not_raised(self):
        self.document.filename = str(self.home / 'no' / 'such' / 'x.json')
        with self.assertLogs('QHOT.lib.qfileaction', level='ERROR'):
            self.document.save()
        self.assertTrue(self.message().startswith('Could not save traps'))
        self.assertEqual(self.document.filename,
                         str(self.home / 'no' / 'such' / 'x.json'))


class TestSaveThatFails(DocumentCase):
    '''A document that cannot be written is reported, not raised.

    The exception would leave a Qt slot, and PyQt ends the program.
    '''

    def test_data_that_cannot_be_written_is_reported(self):
        self.content = [{'type': 'QTweezer', 'x': object()}]
        self.document.save()
        self.assertIn('Could not save traps', self.message())
        self.assertIsNone(self.document.filename)
        self.assertEqual(self.written(), [])

    def test_a_dump_that_raises_is_reported(self):
        def broken():
            raise RuntimeError('the overlay is gone')

        self.document._dump = broken
        self.document.save()
        self.assertIn('the overlay is gone', self.message())


class TestSaveAs(DocumentCase):

    def test_it_writes_the_file_that_was_chosen(self):
        path = self.data / 'mine.json'
        with self.saving(path):
            self.document.saveAs()
        self.assertEqual(json.loads(path.read_text()), self.content)
        self.assertEqual(self.document.filename, str(path))
        self.assertEqual(self.message(), f'Saved traps to {path}')

    def test_save_then_goes_to_that_file(self):
        path = self.data / 'mine.json'
        with self.saving(path):
            self.document.saveAs()
        self.content = ['changed']
        self.document.save()
        self.assertEqual(self.written(), [path])
        self.assertEqual(json.loads(path.read_text()), ['changed'])

    def test_a_canceled_dialog_writes_nothing(self):
        with self.saving():
            self.document.saveAs()
        self.assertEqual(self.written(), [])
        self.assertIsNone(self.document.filename)
        self.assertEqual(self.message(), 'Save traps canceled')

    def test_the_dialog_suggests_a_timestamped_name_and_the_type(self):
        with self.saving() as dialog:
            self.document.saveAs()
        parent, name, types = dialog.offered
        self.assertIs(parent, self.window)
        self.assertEqual(Path(name).parent, self.data)
        self.assertIn('traps_', name)
        self.assertEqual(types, 'Trap Configuration (*.json)')

    def test_a_name_with_no_extension_is_given_one(self):
        with self.saving(self.data / 'mine'):
            self.document.saveAs()
        self.assertEqual(self.written(), [self.data / 'mine.json'])
        self.assertEqual(self.document.filename, str(self.data / 'mine.json'))

    def test_the_dialog_asks_before_the_name_it_completes_is_replaced(self):
        path = self.data / 'mine.json'
        path.write_text('precious')
        asked = []

        def refuse():
            box = app.activeModalWidget()
            if isinstance(box, QtWidgets.QMessageBox):
                asked.append(box.text())
                box.reject()
                app.activeModalWidget().reject()

        def answer():
            dialog = app.activeModalWidget()
            dialog.findChild(QtWidgets.QLineEdit).setText('mine')
            QtCore.QTimer.singleShot(200, refuse)
            box = dialog.findChild(QtWidgets.QDialogButtonBox)
            box.button(box.StandardButton.Save).click()

        QtCore.QTimer.singleShot(100, answer)
        self.document.saveAs()
        self.assertEqual(len(asked), 1)
        self.assertIn('mine.json', asked[0])
        self.assertEqual(path.read_text(), 'precious')


class TestOpen(DocumentCase):

    def test_it_loads_what_the_file_holds(self):
        path = self.files.writeJson(self.content, str(self.data / 'in.json'))
        with self.answering('getOpenFileName', path):
            self.document.open()
        self.assertEqual(self.loaded, [self.content])
        self.assertEqual(self.document.filename, path)
        self.assertEqual(self.message(), f'Opened traps from {path}')

    def test_save_then_goes_to_the_file_that_was_opened(self):
        path = self.files.writeJson(self.content, str(self.data / 'in.json'))
        with self.answering('getOpenFileName', path):
            self.document.open()
        self.content = ['edited']
        self.document.save()
        self.assertEqual(json.loads(Path(path).read_text()), ['edited'])

    def test_a_canceled_dialog_loads_nothing(self):
        with self.answering('getOpenFileName'):
            self.document.open()
        self.assertEqual(self.loaded, [])
        self.assertEqual(self.message(), 'Open traps canceled')

    def test_the_dialog_starts_in_the_data_directory(self):
        with self.answering('getOpenFileName') as dialog:
            self.document.open()
        self.assertEqual(dialog.call_args.args[2], str(self.data))
        self.assertEqual(dialog.call_args.args[3],
                         'Trap Configuration (*.json)')

    def test_what_a_user_chose_may_be_anything(self):
        bad = self.data / 'bad.json'
        bad.write_text('this is not json')
        for name, path in (('missing', self.data / 'missing.json'),
                           ('not json', bad)):
            with self.subTest(name):
                with self.answering('getOpenFileName', path):
                    with self.assertLogs('QHOT.lib.qfileaction',
                                         level='ERROR'):
                        self.document.open()
                self.assertTrue(
                    self.message().startswith('Could not open traps'))
                self.assertIsNone(self.document.filename)

    def test_content_that_the_program_cannot_use_is_reported(self):
        failing = QJsonDocument(
            'traps',
            'Trap Configuration',
            dump=list,
            load=MagicMock(side_effect=KeyError('Unknown trap type')),
            files=self.files,
            parent=self.window,
        )
        status = QtTest.QSignalSpy(failing.status)
        path = self.files.writeJson([{'type': 'Strange'}],
                                 str(self.data / 'in.json'))
        with self.answering('getOpenFileName', path):
            with self.assertLogs('QHOT.lib.qfileaction', level='ERROR'):
                failing.open()
        self.assertIn('Unknown trap type', status[0][0])
        self.assertIsNone(failing.filename)


class TestAsASlot(DocumentCase):

    def test_an_action_can_save_the_document(self):
        action = QtGui.QAction('Save', self.window)
        action.triggered.connect(self.document.save)
        action.trigger()
        self.assertEqual(len(self.written()), 1)

    def test_an_action_can_open_a_document(self):
        path = self.files.writeJson(self.content, str(self.data / 'in.json'))
        action = QtGui.QAction('Open', self.window)
        action.triggered.connect(self.document.open)
        with self.answering('getOpenFileName', path):
            action.trigger()
        self.assertEqual(self.loaded, [self.content])


class TestTheBase(DocumentCase):

    def test_the_format_is_the_business_of_a_subclass(self):
        bare = QDocument(
            'traps',
            'Trap Configuration',
            dump=list,
            load=list,
            files=self.files,
            parent=self.window,
        )
        with self.assertRaises(NotImplementedError):
            bare.save()

    def test_the_dialogs_offer_the_suffix_of_the_format(self):
        self.assertEqual(self.document.SUFFIX, '.json')
        self.assertEqual(self.document.types, 'Trap Configuration (*.json)')


if __name__ == '__main__':
    unittest.main()

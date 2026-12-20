'''``Q`` means a Qt object: a class has a leading ``Q`` if it is a QObject.

QVideo has the same rule.  The concrete tasks are exempt, because their
names are the task types that people write in queue files, and so are the
undo commands, which are ``QUndoCommand`` and not ``QObject``.
'''
import importlib
import inspect
import pathlib
import pkgutil
import subprocess
import unittest

from qtpy import QtCore

import QHOT

EXEMPT = ('QHOT.tasks.',)


def classes():
    for info in pkgutil.walk_packages(QHOT.__path__, 'QHOT.'):
        if info.name.startswith(EXEMPT):
            continue
        module = importlib.import_module(info.name)
        for name, cls in inspect.getmembers(module, inspect.isclass):
            if cls.__module__ == info.name and not name.startswith('_'):
                yield info.name, name, cls


class TestTheNamesOfClasses(unittest.TestCase):

    def test_a_class_is_named_q_if_and_only_if_it_is_a_qobject(self):
        for module, name, cls in classes():
            with self.subTest(cls=f'{module}.{name}'):
                self.assertEqual(name.startswith('Q'),
                                 issubclass(cls, QtCore.QObject))


class TestTheNamesOfModules(unittest.TestCase):

    def test_no_module_has_a_capital_letter(self):
        root = pathlib.Path(QHOT.__file__).parent
        tracked = subprocess.run(['git', 'ls-files', '*.py'],
                                 cwd=root,
                                 capture_output=True,
                                 text=True,
                                 check=False).stdout.split()
        if not tracked:  # pragma: no cover -- not a git checkout
            self.skipTest('not a git checkout')
        capitals = [f for f in tracked
                    if f != f.lower() and not f.startswith('docs/')]
        self.assertEqual(capitals, [])


if __name__ == '__main__':  # pragma: no cover
    unittest.main()

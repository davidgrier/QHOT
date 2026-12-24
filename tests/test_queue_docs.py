'''The documentation of the task queue is true.

A person writes a queue from what the documentation says, so the example
must open, and every task and every parameter must be in the page.
'''
import re
import tomllib
import unittest
from pathlib import Path

from qtpy import QtWidgets

import QHOT.tasks
from QHOT.lib.tasks.qtask import QTask

try:
    from taskmanagers import manager_for, program_tasks
except ImportError:  # run from the root of the repository
    from tests.taskmanagers import manager_for, program_tasks

app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / 'docs'


class Screen:
    class newFrame:
        @staticmethod
        def connect(slot):
            pass


class TestTheExample(unittest.TestCase):

    def setUp(self):
        self.table = tomllib.loads(
            (DOCS / 'examples' / 'queue.toml').read_text('utf-8'))

    def test_it_is_a_list_of_tasks(self):
        self.assertEqual(list(self.table), ['tasks'])
        self.assertGreater(len(self.table['tasks']), 5)

    def test_every_task_in_it_exists(self):
        for entry in self.table['tasks']:
            self.assertIn(entry['type'], program_tasks())

    def test_the_manager_takes_it(self):
        manager = manager_for(Screen())
        manager.load(self.table['tasks'])
        names = [type(t).__name__ for t in manager.scheduled]
        self.assertEqual(names, [e['type'] for e in self.table['tasks']])

    def test_what_it_says_is_what_the_tasks_have(self):
        manager = manager_for(Screen())
        manager.load(self.table['tasks'])
        by_type = {type(t).__name__: t for t in manager.scheduled}
        self.assertEqual(by_type['Delay'].frames, 60)
        self.assertEqual(by_type['MoveTraps'].dx, 10.0)
        self.assertEqual(by_type['Repeat'].n, 20)
        self.assertEqual(by_type['StartRecording'].filename, 'approach.mkv')


class TestTheFirstSession(unittest.TestCase):

    def test_the_manager_takes_its_queue(self):
        table = tomllib.loads(
            (DOCS / 'examples' / 'first.toml').read_text('utf-8'))
        manager = manager_for(Screen())
        manager.load(table['tasks'])
        names = [type(t).__name__ for t in manager.scheduled]
        self.assertEqual(names, [e['type'] for e in table['tasks']])

    def test_the_page_shows_it(self):
        page = (DOCS / 'first_session.rst').read_text('utf-8')
        self.assertIn('literalinclude:: examples/first.toml', page)


class TestThePage(unittest.TestCase):

    def setUp(self):
        self.page = (DOCS / 'queues.rst').read_text()

    def test_it_includes_the_example(self):
        self.assertIn('examples/queue.toml', self.page)

    def test_every_task_is_described(self):
        for name in program_tasks():
            with self.subTest(name):
                self.assertIn(f'``{name}``', self.page)

    def test_every_parameter_of_every_task_is_described(self):
        for name, cls in program_tasks().items():
            for parameter in cls.parameters:
                key = parameter['name']
                with self.subTest(f'{name}.{key}'):
                    self.assertRegex(self.page, rf'``{re.escape(key)}``')

    def test_the_page_names_no_task_that_does_not_exist(self):
        table = self.page[self.page.index('The tasks'):
                          self.page.index('When something is wrong')]
        named = set(re.findall(r'^   \* - ``(\w+)``', table, re.M))
        named.discard('type')                   # the head of the column
        self.assertEqual(named, set(program_tasks()))


class TestTheHelpPage(unittest.TestCase):
    '''The Help tab has a list of the tasks too, for those who are offline.'''

    def setUp(self):
        page = (ROOT / 'help' / 'tasklist.html').read_text('utf-8')
        self.rows = {}
        for row in re.findall(r'<tr>(.*?)</tr>', page, re.S):
            cells = re.findall(r'<td>(.*?)</td>', row, re.S)
            for name in re.findall(r'<tt>(\w+)</tt>', ''.join(cells[:1])):
                self.rows[name] = cells[-1]

    def test_it_lists_the_tasks_that_exist(self):
        self.assertEqual(set(self.rows), set(program_tasks()))

    def test_every_parameter_is_in_the_row_of_its_task(self):
        for name, cls in program_tasks().items():
            for parameter in cls.parameters:
                key = parameter['name']
                with self.subTest(f'{name}.{key}'):
                    self.assertIn(f'<tt>{key}</tt>', self.rows[name])


if __name__ == '__main__':
    unittest.main()

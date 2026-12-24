'''Unit tests for QTrapWidget.'''
import unittest
from qtpy import QtCore, QtWidgets, QtTest
from QHOT.lib.traps.qtrap import QTrap
from QHOT.lib.traps.qtrapgroup import QTrapGroup
from QHOT.lib.traps.qtrapwidget import (
    QTrapPropertyEdit, QTrapPropertyWidget, QTrapWidget)
from QHOT.traps.qtraparray import QTrapArray
from QHOT.traps.qvortex import QVortex

app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


class TestQTrapPropertyEditFieldWidth(unittest.TestCase):

    def test_returns_positive_int(self):
        self.assertIsInstance(QTrapPropertyEdit.fieldWidth(), int)
        self.assertGreater(QTrapPropertyEdit.fieldWidth(), 0)

    def test_cached(self):
        w1 = QTrapPropertyEdit.fieldWidth()
        w2 = QTrapPropertyEdit.fieldWidth()
        self.assertIs(w1, w2)

    def test_cached_per_class(self):
        class SubEdit(QTrapPropertyEdit):
            pass
        QTrapPropertyEdit.fieldWidth()
        SubEdit.fieldWidth()
        self.assertIn('_field_width', QTrapPropertyEdit.__dict__)
        self.assertIn('_field_width', SubEdit.__dict__)


class TestQTrapPropertyEditFitsItsValue(unittest.TestCase):

    '''The digits of a value are not clipped by the frame of the field.'''

    def test_a_four_digit_value_fits(self):
        edit = QTrapPropertyEdit('x', 1120.)
        edit.ensurePolished()
        room = edit.contentsRect().width() - 4      # the margin inside
        self.assertGreaterEqual(
            room, edit.fontMetrics().horizontalAdvance(edit.text()))


class TestQTrapPropertyEditInit(unittest.TestCase):

    def setUp(self):
        self.edit = QTrapPropertyEdit('x', 3.14, decimals=2)

    def test_name(self):
        self.assertEqual(self.edit.name, 'x')

    def test_decimals(self):
        self.assertEqual(self.edit.decimals, 2)

    def test_initial_value(self):
        self.assertAlmostEqual(self.edit.value, 3.14, places=2)

    def test_text_matches_value(self):
        self.assertEqual(self.edit.text(), '3.14')

    def test_fixed_width(self):
        self.assertEqual(self.edit.width(), QTrapPropertyEdit.fieldWidth())

    def test_max_length_two_decimals(self):
        # sign(1) + 5 integer digits + '.'(1) + 2 decimal places = 9
        self.assertEqual(self.edit.maxLength(), 9)

    def test_max_length_zero_decimals(self):
        edit = QTrapPropertyEdit('x', 0., decimals=0)
        # sign(1) + 5 integer digits = 6
        self.assertEqual(edit.maxLength(), 6)

    def test_max_length_four_decimals(self):
        edit = QTrapPropertyEdit('x', 0., decimals=4)
        # sign(1) + 5 integer digits + '.'(1) + 4 decimal places = 11
        self.assertEqual(edit.maxLength(), 11)

    def test_alignment(self):
        self.assertEqual(self.edit.alignment(),
                         QtCore.Qt.AlignmentFlag.AlignRight)


class TestQTrapPropertyEditFormat(unittest.TestCase):

    def test_two_decimals(self):
        edit = QTrapPropertyEdit('x', 0., decimals=2)
        self.assertEqual(edit.format(3.14159), '3.14')

    def test_four_decimals(self):
        edit = QTrapPropertyEdit('x', 0., decimals=4)
        self.assertEqual(edit.format(3.14159), '3.1416')

    def test_zero_decimals(self):
        edit = QTrapPropertyEdit('x', 0., decimals=0)
        self.assertEqual(edit.format(3.7), '4')


class TestQTrapPropertyEditValue(unittest.TestCase):

    def setUp(self):
        self.edit = QTrapPropertyEdit('x', 1.0, decimals=2)

    def test_setter_updates_value(self):
        self.edit.value = 5.5
        self.assertAlmostEqual(self.edit.value, 5.5, places=2)

    def test_setter_updates_text(self):
        self.edit.value = 5.5
        self.assertEqual(self.edit.text(), '5.50')

    def test_update_value_emits_signal(self):
        self.edit.value = 2.0
        self.edit.setText('9.99')
        spy = QtTest.QSignalSpy(self.edit.propertyChanged)
        self.edit.updateValue()
        self.assertEqual(len(spy), 1)

    def test_update_value_noop_when_unchanged(self):
        self.edit.value = 5.0
        spy = QtTest.QSignalSpy(self.edit.propertyChanged)
        self.edit.updateValue()
        self.assertEqual(len(spy), 0)

    def test_update_value_signal_carries_name_and_value(self):
        self.edit.setText('7.00')
        spy = QtTest.QSignalSpy(self.edit.propertyChanged)
        self.edit.updateValue()
        name, value = spy[0]
        self.assertEqual(name, 'x')
        self.assertAlmostEqual(value, 7.0, places=2)

    def test_update_value_stores_new_value(self):
        self.edit.setText('4.25')
        self.edit.updateValue()
        self.assertAlmostEqual(self.edit.value, 4.25, places=2)


class _TooltipTrap(QTrap):
    '''QTrap subclass that registers one property with tooltip=True.'''

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.registerProperty('x', tooltip=True)


class TestQTrapPropertyWidget(unittest.TestCase):

    def setUp(self):
        self.trap = QTrap(r=(1., 2., 3.), amplitude=0.5, phase=1.0)
        self.widget = QTrapPropertyWidget(self.trap)

    def test_has_editor_for_each_property(self):
        for name in self.trap.properties:
            self.assertIn(name, self.widget.wid)

    def test_stores_trap_reference(self):
        self.assertIs(self.widget._trap, self.trap)

    def test_editors_show_correct_values(self):
        self.assertAlmostEqual(self.widget.wid['x'].value, 1., places=2)
        self.assertAlmostEqual(self.widget.wid['y'].value, 2., places=2)
        self.assertAlmostEqual(self.widget.wid['z'].value, 3., places=2)

    def test_update_values_on_trap_changed(self):
        self.trap.x = 99.
        self.assertAlmostEqual(self.widget.wid['x'].value, 99., places=2)

    def test_leaving_a_field_that_was_not_edited_changes_nothing(self):
        trap = QTrap(r=(12.3456, 2., 3.), phase=0.)
        widget = QTrapPropertyWidget(trap)
        spy = QtTest.QSignalSpy(widget.edited)
        widget.wid['x'].updateValue()       # what leaving the field does
        self.assertEqual(len(spy), 0)
        self.assertEqual(trap.x, 12.3456)

    def test_an_edit_is_announced_and_not_made(self):
        spy = QtTest.QSignalSpy(self.widget.edited)
        self.widget.wid['x'].setText('42.00')
        self.widget.wid['x'].updateValue()
        self.assertEqual(len(spy), 1)
        trap, name, value = spy[0]
        self.assertIs(trap, self.trap)
        self.assertEqual(name, 'x')
        self.assertAlmostEqual(value, 42., places=2)
        self.assertAlmostEqual(self.trap.x, 1., places=2)

    def test_the_panel_announces_the_edits_of_every_row(self):
        panel = QTrapWidget()
        group = QTrapGroup(r=(10., 10., 0.))
        leaf = QTrap(r=(1., 2., 3.), phase=0.)
        group.addTrap(leaf)
        panel.registerTrap(group)
        spy = QtTest.QSignalSpy(panel.edited)
        for trap in (group, leaf):
            row = panel._trapWidgets[trap]
            row.wid['z'].setText('7.00')
            row.wid['z'].updateValue()
        self.assertEqual([call[0] for call in spy], [group, leaf])

    def test_cleanup_disconnects_from_trap(self):
        self.widget.cleanup()
        self.trap.x = 99.
        self.assertNotAlmostEqual(self.widget.wid['x'].value, 99., places=2)

    def test_cleanup_is_idempotent(self):
        self.widget.cleanup()
        try:
            self.widget.cleanup()
        except Exception as e:
            self.fail(f'Second cleanup raised unexpectedly: {e}')

    def test_tooltip_set_when_property_has_tooltip(self):
        trap = _TooltipTrap(phase=0.)
        widget = QTrapPropertyWidget(trap)
        self.assertEqual(widget.wid['x'].toolTip(), 'x')


class TestQTrapWidget(unittest.TestCase):

    def setUp(self):
        self.widget = QTrapWidget()
        self.trap = QTrap(phase=0.)

    def test_initial_count_is_one(self):
        # label row counts as one item
        self.assertEqual(self.widget.count(), 1)

    def test_register_increments_count(self):
        self.widget.registerTrap(self.trap)
        self.assertEqual(self.widget.count(), 2)

    def test_register_adds_to_dict(self):
        self.widget.registerTrap(self.trap)
        self.assertIn(self.trap, self.widget._trapWidgets)

    def test_register_multiple_traps(self):
        trap2 = QTrap(phase=0.)
        self.widget.registerTrap(self.trap)
        self.widget.registerTrap(trap2)
        self.assertEqual(self.widget.count(), 3)
        self.assertIn(self.trap, self.widget._trapWidgets)
        self.assertIn(trap2, self.widget._trapWidgets)

    def test_register_duplicate_logs_warning(self):
        self.widget.registerTrap(self.trap)
        with self.assertLogs('QHOT.lib.traps.qtrapwidget', level='WARNING') as cm:
            self.widget.registerTrap(self.trap)
        self.assertTrue(any('already registered' in line for line in cm.output))

    def test_register_duplicate_does_not_add_row(self):
        self.widget.registerTrap(self.trap)
        with self.assertLogs('QHOT.lib.traps.qtrapwidget', level='WARNING'):
            self.widget.registerTrap(self.trap)
        self.assertEqual(self.widget.count(), 2)

    def test_unregister_removes_from_dict(self):
        self.widget.registerTrap(self.trap)
        self.widget.unregisterTrap(self.trap)
        self.assertNotIn(self.trap, self.widget._trapWidgets)

    def test_unregister_disconnects_trap(self):
        self.widget.registerTrap(self.trap)
        row = self.widget._trapWidgets[self.trap]
        self.widget.unregisterTrap(self.trap)
        initial_x = row.wid['x'].value
        self.trap.x = initial_x + 50.
        self.assertAlmostEqual(row.wid['x'].value, initial_x, places=2)

    def test_unregister_unknown_trap_logs_warning(self):
        with self.assertLogs('QHOT.lib.traps.qtrapwidget', level='WARNING') as cm:
            self.widget.unregisterTrap(self.trap)
        self.assertTrue(any('not registered' in line for line in cm.output))

    def test_unregister_unknown_trap_does_not_raise(self):
        try:
            with self.assertLogs('QHOT.lib.traps.qtrapwidget', level='WARNING'):
                self.widget.unregisterTrap(self.trap)
        except Exception as e:
            self.fail(f'unregisterTrap raised unexpectedly: {e}')


class TestQTrapWidgetGroups(unittest.TestCase):

    def setUp(self):
        self.widget = QTrapWidget()
        self.t1 = QTrap(r=(1., 2., 3.), phase=0.)
        self.t2 = QTrap(r=(4., 5., 6.), phase=0.)
        self.grp = QTrapGroup(r=(2.5, 3.5, 4.5))
        self.grp.addTrap([self.t1, self.t2])

    def test_register_group_adds_header_row(self):
        self.widget.registerTrap(self.grp)
        self.assertIn(self.grp, self.widget._trapWidgets)

    def test_register_group_adds_leaf_rows(self):
        self.widget.registerTrap(self.grp)
        self.assertIn(self.t1, self.widget._trapWidgets)
        self.assertIn(self.t2, self.widget._trapWidgets)

    def test_register_group_count(self):
        # label + group header + 2 leaves = 4
        self.widget.registerTrap(self.grp)
        self.assertEqual(self.widget.count(), 4)

    def test_leaf_rows_are_indented(self):
        self.widget.registerTrap(self.grp)
        leaf_widget = self.widget._trapWidgets[self.t1]
        left_margin = leaf_widget.layout().contentsMargins().left()
        self.assertGreater(left_margin, 0)

    def test_group_header_not_indented(self):
        self.widget.registerTrap(self.grp)
        grp_widget = self.widget._trapWidgets[self.grp]
        left_margin = grp_widget.layout().contentsMargins().left()
        self.assertEqual(left_margin, 0)

    def test_unregister_group_removes_header(self):
        self.widget.registerTrap(self.grp)
        self.widget.unregisterTrap(self.grp)
        self.assertNotIn(self.grp, self.widget._trapWidgets)

    def test_unregister_group_removes_leaf_rows(self):
        self.widget.registerTrap(self.grp)
        self.widget.unregisterTrap(self.grp)
        self.assertNotIn(self.t1, self.widget._trapWidgets)
        self.assertNotIn(self.t2, self.widget._trapWidgets)

    def test_unregister_group_decrements_count(self):
        self.widget.registerTrap(self.grp)
        self.widget.unregisterTrap(self.grp)
        self.assertEqual(self.widget.count(), 1)  # only label row remains

    def test_leaf_editors_track_trap_changes(self):
        self.widget.registerTrap(self.grp)
        leaf_widget = self.widget._trapWidgets[self.t1]
        self.t1.x = 99.
        self.assertAlmostEqual(leaf_widget.wid['x'].value, 99., places=2)

    def test_unregister_group_disconnects_leaves(self):
        self.widget.registerTrap(self.grp)
        leaf_widget = self.widget._trapWidgets[self.t1]
        self.widget.unregisterTrap(self.grp)
        initial_x = leaf_widget.wid['x'].value
        self.t1.x = initial_x + 50.
        self.assertAlmostEqual(leaf_widget.wid['x'].value, initial_x, places=2)


class TestQTrapWidgetFollowsGroup(unittest.TestCase):

    '''The rows of a group's members show where a dragged group put them.'''

    def setUp(self):
        from QHOT.traps import QTextArray
        self.widget = QTrapWidget()
        self.group = QTextArray(text='NY', r=(300., 200., 0.))
        self.widget.registerTrap(self.group)
        self.leaf = next(self.group.leaves())

    def shown(self):
        return self.widget._trapWidgets[self.leaf].wid['x'].value

    def test_rows_follow_a_move_of_the_group(self):
        self.group.r = (400., 250., 0.)
        self.assertEqual(self.shown(), self.leaf.x)

    def test_edit_after_a_move_restores_the_moved_place(self):
        self.group.r = (400., 250., 0.)
        place = self.leaf.x
        edit = self.widget._trapWidgets[self.leaf].wid['x']
        edit.setText(f'{place + 30.:.2f}')
        edit.updateValue()
        edit.setText(f'{place:.2f}')
        edit.updateValue()
        self.assertAlmostEqual(self.leaf.x, place)

    def test_rows_follow_a_rotation_of_the_group(self):
        snapshot = self.group.snapshot()
        self.group.rotate(0.3, snapshot)
        self.assertEqual(self.shown(), self.leaf.x)

    def test_unregistered_group_no_longer_updates(self):
        row = self.widget._trapWidgets[self.leaf]
        self.widget.unregisterTrap(self.group)
        self.group.r = (400., 250., 0.)
        self.assertNotEqual(row.wid['x'].value, self.leaf.x)


class TestShowPhases(unittest.TestCase):

    '''Phases can be shown that are not those of the traps.'''

    def setUp(self):
        self.widget = QTrapWidget()
        self.trap = QTrap(r=(1., 2., 3.), phase=0.5)
        self.widget.registerTrap(self.trap)
        self.field = self.widget._trapWidgets[self.trap].wid['phase']
        self.edits = QtTest.QSignalSpy(self.widget.edited)
        self.widget.showPhases({self.trap: 2.25, QTrap(phase=0.): 1.})

    def test_the_field_shows_it_and_the_trap_keeps_its_own(self):
        self.assertAlmostEqual(self.field.value, 2.25)
        self.assertEqual(self.trap.phase, 0.5)

    def test_leaving_the_field_edits_nothing(self):
        self.field.editingFinished.emit()
        self.assertEqual(len(self.edits), 0)

    def test_it_stays_when_the_trap_moves(self):
        self.trap.r = (4., 5., 6.)
        self.assertAlmostEqual(self.field.value, 2.25)

    def test_the_trap_is_shown_again_when_its_own_phase_changes(self):
        self.trap.phase = 0.75
        self.assertAlmostEqual(self.field.value, 0.75)

    def test_what_the_user_is_typing_is_left_alone(self):
        self.field.clear()
        QtTest.QTest.keyClicks(self.field, '1.5')
        self.widget.showPhases({self.trap: 3.})
        self.assertEqual(self.field.text(), '1.5')
        self.field.editingFinished.emit()
        self.assertEqual(self.edits[0][1:], ['phase', 1.5])
        self.widget.showPhases({self.trap: 3.})
        self.assertAlmostEqual(self.field.value, 3.)


class TestQTrapWidgetDuplicateLeaf(unittest.TestCase):
    '''Cover the "leaf already registered" warning path in registerTrap.'''

    def setUp(self):
        self.widget = QTrapWidget()
        self.t1 = QTrap(r=(1., 2., 3.), phase=0.)
        self.t2 = QTrap(r=(4., 5., 6.), phase=0.)
        self.grp = QTrapGroup(r=(2.5, 3.5, 4.5))
        self.grp.addTrap([self.t1, self.t2])

    def test_duplicate_leaf_logs_warning(self):
        # Register t1 individually first, then register the group that contains it.
        self.widget.registerTrap(self.t1)
        with self.assertLogs('QHOT.lib.traps.qtrapwidget', level='WARNING') as cm:
            self.widget.registerTrap(self.grp)
        self.assertTrue(any('Leaf already registered' in line for line in cm.output))

    def test_duplicate_leaf_not_added_twice(self):
        self.widget.registerTrap(self.t1)
        with self.assertLogs('QHOT.lib.traps.qtrapwidget', level='WARNING'):
            self.widget.registerTrap(self.grp)
        # t1 should appear only once in _trapWidgets
        self.assertEqual(
            sum(1 for k in self.widget._trapWidgets if k is self.t1), 1)


class TestNumbersOfTheLocale(unittest.TestCase):

    '''A number is typed as the user's country writes it.'''

    def typed(self, text, country):
        before = QtCore.QLocale()
        QtCore.QLocale.setDefault(QtCore.QLocale(country))
        self.addCleanup(QtCore.QLocale.setDefault, before)
        edit = QTrapPropertyEdit('x', 100.)
        edited = QtTest.QSignalSpy(edit.propertyChanged)
        edit.selectAll()
        QtTest.QTest.keyClicks(edit, text)
        QtTest.QTest.keyClick(edit, QtCore.Qt.Key.Key_Return)
        self.assertEqual(len(edited), 1)
        return edited[0][1], edit.text()

    def test_a_decimal_point(self):
        self.assertEqual(self.typed('12.5', 'en_US'), (12.5, '12.50'))

    def test_a_decimal_comma(self):
        self.assertEqual(self.typed('-12,5', 'de_DE'), (-12.5, '-12,50'))

    def test_a_comma_between_the_thousands_is_not_taken(self):
        self.assertEqual(self.typed('1,234', 'en_US'), (1234., '1234.00'))


class TestTheColumns(unittest.TestCase):

    '''A number is under the heading of its own column, or under none.'''

    def setUp(self):
        self.widget = QTrapWidget()
        self.widget.resize(310, 300)        # as wide as the tab is

    def places(self, trap):
        '''Return where each number of a trap is in its row.'''
        self.widget.registerTrap(trap)
        self.widget.show()
        app.processEvents()
        row = self.widget._trapWidgets[trap]
        return {name: wid.pos() for name, wid in row.wid.items()}

    def test_what_an_array_has_of_its_own_is_beneath_under_its_name(self):
        array = QTrapArray(shape=(2, 2))
        columns, numbers = self.places(QTrap()), self.places(array)
        for name in 'xyz':
            self.assertEqual(numbers[name], columns[name])
        row = self.widget._trapWidgets[array]
        names = {label.text(): label
                 for label in row.findChildren(QtWidgets.QLabel)}
        self.assertEqual(list(names), ['nx', 'ny', 'separation', 'fuzz'])
        for name, label in names.items():
            number = row.wid[name]
            self.assertGreaterEqual(label.width(), label.sizeHint().width())
            self.assertAlmostEqual(number.geometry().center().x(),
                                   label.geometry().center().x(),
                                   delta=1)
            self.assertEqual(number.y(), label.geometry().bottom() + 1)
            self.assertGreater(number.y(), numbers['x'].y())
            self.assertFalse(number.visibleRegion().isEmpty())

    def test_what_a_vortex_has_of_its_own_follows_the_columns(self):
        numbers = self.places(QVortex())
        self.assertEqual(numbers['ell'].y(), numbers['phase'].y())
        self.assertGreater(numbers['ell'].x(), numbers['phase'].x())


if __name__ == '__main__':
    unittest.main()

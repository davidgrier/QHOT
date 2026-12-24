'''Unit tests for QTrapLattice.'''
import sys
import unittest

from qtpy import QtTest, QtWidgets

from QHOT.lib.traps.qtraplattice import QTrapLattice
from QHOT.lib.traps.qtrapoverlay import QTrapOverlay
from QHOT.traps.qtweezer import QTweezer

app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(sys.argv)


class Row(QTrapLattice):

    '''Tweezers in a row: the least that a subclass has to write.'''

    def __init__(self, *args, n: int = 3, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self._n = n
        self._populate()

    @property
    def n(self) -> int:
        '''Number of tweezers.'''
        return self._n

    @n.setter
    def n(self, n: int) -> None:
        self._n = n
        self._repopulate()

    def _populate(self) -> None:
        x, y, z = self._r
        self.addTrap([QTweezer(r=(x + i * self._separation, y, z))
                      for i in range(self._n)])


class TestSubclass(unittest.TestCase):

    def setUp(self):
        self.row = Row(separation=10., r=(5., 0., 0.))

    def xs(self):
        return [trap.x for trap in self.row]

    def test_the_traps_are_on_the_lattice(self):
        self.assertEqual(self.xs(), [5., 15., 25.])

    def test_separation_moves_the_same_traps(self):
        traps = list(self.row)
        self.row.separation = 20.
        self.assertEqual(self.xs(), [5., 25., 45.])
        self.assertEqual(list(self.row), traps)

    def test_separation_is_at_least_one_pixel(self):
        self.row.separation = 0.
        self.assertEqual(self.row.separation, 1.)
        self.assertEqual(Row(separation=0.).separation, 1.)

    def test_repopulating_is_announced_before_and_after(self):
        seen = []
        self.row.reshaping.connect(lambda: seen.append(len(self.row)))
        self.row.reshaped.connect(lambda: seen.append(len(self.row)))
        self.row.n = 5
        self.assertEqual(seen, [3, 5])

    def test_the_overlay_follows_it(self):
        overlay = QTrapOverlay()
        overlay.addTrap(self.row)
        changed = QtTest.QSignalSpy(overlay.patternChanged)
        self.row.n = 5
        self.assertEqual(len(overlay.points()), 5)
        self.assertGreater(len(changed), 0)

    def test_a_subclass_must_say_how_to_make_its_traps(self):
        with self.assertRaises(NotImplementedError):
            QTrapLattice()._populate()


if __name__ == '__main__':
    unittest.main()

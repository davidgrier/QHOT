'''The hologram engine needs no Qt, and the structure of a trap is a value.

The engine is the algorithm of ``reference.py``, the backends, ``Optics``
and ``TrapSpec``.  It runs in a script or a notebook without a
``QApplication``, so nothing that it imports may import Qt.  Each check runs
in an interpreter of its own with the Qt bindings and ``pyqtgraph`` made
unimportable, as ``test_import_cycles`` does for the first import.
'''
import os
import subprocess
import sys
import unittest
from unittest.mock import patch

import numpy as np

import QHOT
from QHOT.lib.holograms import Optics
from QHOT.lib.traps import structure
from QHOT.lib.traps.structure import structuring_field

# The checkout that is under test, and not a copy of another version of
# QHOT that the environment may hold: ``-I`` ignores the working directory.
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(QHOT.__file__)))

PATH = f'''
import sys
sys.path.insert(0, {ROOT!r})
'''

BLOCK = PATH + '''
for name in ('qtpy', 'PyQt5', 'PyQt6', 'PySide2', 'PySide6', 'pyqtgraph'):
    sys.modules[name] = None
'''

HOLOGRAM = BLOCK + '''
import numpy as np
from QHOT.lib.holograms import NumpyBackend, Optics, reference
from QHOT.lib.traps import TrapSpec

optics = Optics(shape=(48, 64), xc=32., yc=24.)
pattern = (TrapSpec(kind='QTweezer', r=(30., 20., 0.)),
           TrapSpec(kind='QVortex', r=(36., 26., 0.),
                    params=(('ell', 3),)))
fast = NumpyBackend().hologram(pattern, optics)
slow = reference.hologram(pattern, optics)
assert fast.shape == slow.shape == (48, 64)
assert np.mean(np.abs(fast.astype(int) - slow.astype(int)) <= 1) > 0.99
assert not any(m.startswith(('qtpy', 'PyQt')) for m in sys.modules
               if sys.modules[m] is not None)
'''


def run(code: str) -> subprocess.CompletedProcess:
    env = dict(os.environ, QT_QPA_PLATFORM='offscreen')
    return subprocess.run([sys.executable, '-I', '-c', code],
                          capture_output=True,
                          text=True,
                          check=False,
                          env=env)


class TestTheEngineNeedsNoQt(unittest.TestCase):

    def test_each_module_of_the_engine_imports_without_qt(self):
        for module in ('QHOT.lib.hottypes',
                       'QHOT.lib.holograms',
                       'QHOT.lib.holograms.optics',
                       'QHOT.lib.holograms.reference',
                       'QHOT.lib.holograms.backends',
                       'QHOT.lib.traps',
                       'QHOT.lib.traps.trapspec',
                       'QHOT.lib.traps.structure'):
            with self.subTest(module=module):
                result = run(BLOCK + f'import {module}')
                self.assertEqual(result.returncode, 0, result.stderr)

    def test_a_hologram_is_computed_without_qt(self):
        result = run(HOLOGRAM)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_the_qt_classes_are_still_there_when_asked_for(self):
        result = run(PATH + 'from QHOT.lib import QSLM, build_parser\n'
                     'from QHOT.lib.holograms import QCGH\n'
                     'from QHOT.lib.traps import QTrap, AddTrapCommand\n'
                     'import QHOT.lib.traps.qtrap\n'
                     'from QHOT.lib.traps import QTrap as again\n'
                     'assert isinstance(QTrap, type) and QTrap is again\n'
                     'assert isinstance(QSLM, type)\n')
        self.assertEqual(result.returncode, 0, result.stderr)


def integral(n: int, x: np.ndarray) -> np.ndarray:
    '''Return the Bessel function from the integral that defines it.'''
    count = int(abs(n) + np.abs(x).max()) + 80
    tau = 2. * np.pi * np.arange(count) / count
    return np.cos(n * tau - np.multiply.outer(x, np.sin(tau))).mean(axis=-1)


def series(n: int, x: np.ndarray) -> np.ndarray:
    '''Return the Bessel function from its power series, for small x.'''
    term = np.prod([x / 2. / k for k in range(1, n + 1)], axis=0)
    total = term.copy()
    for k in range(1, 100):
        term = -term * (x / 2.)**2 / (k * (n + k))
        total += term
    return total


class TestTheBesselFunction(unittest.TestCase):

    '''It is checked against its definition, its series and a table.'''

    #: The error that the interpolation is allowed.
    ERROR = 0.05**2 / 8.

    def test_it_has_the_values_of_the_tables(self):
        for n, x, value in ((0, 1., 0.7651976866),
                            (0, 2.4048255577, 0.),
                            (1, 1., 0.4400505857),
                            (1, 3.8317059702, 0.),
                            (10, 10., 0.2074861066)):
            with self.subTest(n=n, x=x):
                found = structure.bessel(n, np.array([0., x]))[1]
                self.assertAlmostEqual(found, value, places=9)

    def test_it_is_the_integral_that_defines_it(self):
        x = np.linspace(0., 1., 20 * 30).reshape(20, 30)
        for n in (0, 1, 2, 10, 51, 200, -1, -2, -7):
            for size in (0.5, 18., 300., -18.):
                with self.subTest(n=n, size=size):
                    np.testing.assert_allclose(structure.bessel(n, size * x),
                                               integral(n, size * x),
                                               rtol=0.,
                                               atol=self.ERROR)

    def test_it_keeps_its_shape_where_it_is_very_small(self):
        x = np.linspace(0., 1., 5000)
        for n, size in ((10, 0.1), (50, 5.), (100, 20.)):
            with self.subTest(n=n, size=size):
                expected = series(n, size * x)
                np.testing.assert_allclose(structure.bessel(n, size * x),
                                           expected,
                                           rtol=0.,
                                           atol=2e-3 * expected.max())

    def test_it_is_exact_at_zero(self):
        for n in (0, 1, 10):
            with self.subTest(n=n):
                np.testing.assert_array_equal(
                    structure.bessel(n, np.zeros((3, 4))), float(n == 0))

    def test_the_engine_does_not_import_scipy(self):
        result = run(PATH + 'import sys\n'
                     'import QHOT.lib.holograms.reference\n'
                     'import QHOT.lib.traps.structure\n'
                     'assert "scipy" not in sys.modules\n')
        self.assertEqual(result.returncode, 0, result.stderr)


class TestTheStructureOfATrap(unittest.TestCase):

    def setUp(self):
        self.geometry = Optics(shape=(48, 64), xc=32., yc=24.).geometry

    def test_a_tweezer_has_none(self):
        self.assertIsNone(structuring_field('QTweezer', self.geometry))

    def test_a_vortex_is_a_helical_phase(self):
        field = structuring_field('QVortex', self.geometry, ell=3)
        self.assertTrue(np.allclose(np.abs(field), 1.))
        self.assertTrue(np.allclose(field, structure.vortex(self.geometry,
                                                            ell=3)))

    def test_every_kind_has_as_much_light_as_a_tweezer(self):
        for kind, params in (('QVortex', dict(ell=3)),
                             ('QRingTrap', dict(ell=0., radius=5.)),
                             ('QRingTrap', dict(ell=0., radius=40.)),
                             ('QRingTrap', dict(ell=10., radius=20.)),
                             ('QRingTrap', dict(ell=10., radius=0.1))):
            with self.subTest(kind=kind, **params):
                field = structuring_field(kind, self.geometry, **params)
                self.assertAlmostEqual(np.mean(np.abs(field)**2), 1.)

    def test_a_new_kind_is_normalized_too(self):
        with patch.dict(structure._FIELDS,
                        QBright=lambda geometry: np.full(geometry.shape, 7j)):
            field = structuring_field('QBright', self.geometry)
        self.assertTrue(np.allclose(field, 1j))

    def test_a_field_without_light_stays_without(self):
        field = structuring_field('QRingTrap',
                                  self.geometry,
                                  ell=10.,
                                  radius=0.)
        self.assertTrue(np.all(field == 0.))

    def test_a_kind_that_is_not_known_is_an_error(self):
        with self.assertRaises(KeyError):
            structuring_field('QNothing', self.geometry)

    def test_every_trap_that_is_not_a_group_has_a_kind_here(self):
        from QHOT.lib.traps import QTrap, QTrapGroup
        import QHOT.traps
        for name, cls in QTrap._registry.items():
            if issubclass(cls, QTrapGroup) or name.startswith('_'):
                continue
            with self.subTest(kind=name):
                self.assertIn(name, structure._FIELDS)

    def test_a_trap_asks_for_its_own_structure_by_kind(self):
        from QHOT.traps import QVortex
        trap = QVortex(ell=2)
        params = trap.spec().parameters()
        self.assertTrue(np.allclose(
            trap.structuringField(self.geometry, **params),
            structuring_field('QVortex', self.geometry, ell=2)))


if __name__ == '__main__':  # pragma: no cover
    unittest.main()

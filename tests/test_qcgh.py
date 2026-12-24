'''Unit tests for CGH: the calibration and the pipeline.'''
import gc
import threading
import time
import unittest
from unittest.mock import patch
import importlib as _importlib

import numpy as np
from qtpy import QtCore, QtGui, QtTest, QtWidgets

from QHOT.lib.holograms import NumpyBackend, Optics
from QHOT.lib.holograms import reference as ref
from QHOT.lib.holograms.qcgh import QCGH
_cgh_mod = _importlib.import_module('QHOT.lib.holograms.qcgh')

try:
    from patterns import SHAPE, levels, optics, tweezer
except ImportError:  # run from the root of the repository
    from tests.patterns import SHAPE, levels, optics, tweezer

app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


class TestInit(unittest.TestCase):

    def test_the_calibration_is_the_fields_of_optics(self):
        from dataclasses import fields
        from QHOT.lib.holograms.optics import Optics
        self.assertEqual(QCGH._fields,
                         tuple(field.name for field in fields(Optics)))

    def test_the_defaults_are_those_of_optics(self):
        from QHOT.lib.holograms.optics import Optics
        self.assertEqual(QCGH().settings,
                         {**Optics().settings, 'iterations': 0})

    def test_a_name_that_is_not_in_the_calibration_is_refused(self):
        with self.assertRaises(TypeError):
            QCGH(wavelenth=0.532)

    def test_every_calibration_field_is_set(self):
        cgh = QCGH(wavelength=0.532, xc=7.)
        self.assertEqual(cgh.wavelength, 0.532)
        self.assertEqual(cgh.xc, 7.)
        for name in QCGH._fields:
            self.assertIn(name, vars(cgh))

    def test_default_shape(self):
        self.assertEqual(QCGH().shape, (512, 512))

    def test_default_wavelength(self):
        self.assertAlmostEqual(QCGH().wavelength, 1.064)

    def test_default_n_m(self):
        self.assertAlmostEqual(QCGH().n_m, 1.340)

    def test_default_magnification(self):
        self.assertAlmostEqual(QCGH().magnification, 100.)

    def test_default_focallength(self):
        self.assertAlmostEqual(QCGH().focallength, 200.)

    def test_default_camerapitch(self):
        self.assertAlmostEqual(QCGH().camerapitch, 4.8)

    def test_default_slmpitch(self):
        self.assertAlmostEqual(QCGH().slmpitch, 8.)

    def test_default_scale(self):
        self.assertAlmostEqual(QCGH().scale, 3.)

    def test_default_splay(self):
        self.assertAlmostEqual(QCGH().splay, 0.01)

    def test_default_xs(self):
        self.assertAlmostEqual(QCGH().xs, 255.5)

    def test_default_ys(self):
        self.assertAlmostEqual(QCGH().ys, 255.5)

    def test_default_phis(self):
        self.assertAlmostEqual(QCGH().phis, 8.)

    def test_default_xc(self):
        self.assertAlmostEqual(QCGH().xc, 320.)

    def test_default_yc(self):
        self.assertAlmostEqual(QCGH().yc, 240.)

    def test_default_zc(self):
        self.assertAlmostEqual(QCGH().zc, 0.)

    def test_default_thetac(self):
        self.assertAlmostEqual(QCGH().thetac, 0.)

    def test_custom_shape(self):
        self.assertEqual(QCGH(shape=(256, 256)).shape, (256, 256))

    def test_custom_wavelength(self):
        self.assertAlmostEqual(QCGH(wavelength=0.532).wavelength, 0.532)

    def test_custom_xc(self):
        self.assertAlmostEqual(QCGH(xc=100.).xc, 100.)

    def test_no_parent_by_default(self):
        self.assertIsNone(QCGH().parent())

    def test_building_it_emits_nothing(self):
        changes = []

        class Probe(QCGH):
            def _changed(self):
                changes.append(1)
                super()._changed()

        Probe(xc=1., wavelength=0.5)
        self.assertEqual(changes, [])

    def test_a_calibration_only_cgh_owns_no_thread(self):
        cgh = QCGH()
        self.assertIsNone(cgh._thread)
        self.assertIsNone(cgh._worker)

    def test_default_backend_is_numpy(self):
        self.assertIsInstance(QCGH().backend, NumpyBackend)

    def test_given_backend_is_used(self):
        backend = NumpyBackend()
        self.assertIs(QCGH(backend=backend).backend, backend)


class TestSetattr(unittest.TestCase):

    def setUp(self):
        self.cgh = QCGH()
        self.spy = QtTest.QSignalSpy(self.cgh.recalculate)

    def test_xc_emits_recalculate(self):
        self.cgh.xc = 100.
        self.assertEqual(len(self.spy), 1)

    def test_yc_emits_recalculate(self):
        self.cgh.yc = 100.
        self.assertEqual(len(self.spy), 1)

    def test_zc_emits_recalculate(self):
        self.cgh.zc = 10.
        self.assertEqual(len(self.spy), 1)

    def test_thetac_emits_recalculate(self):
        self.cgh.thetac = 45.
        self.assertEqual(len(self.spy), 1)

    def test_wavelength_emits_recalculate(self):
        self.cgh.wavelength = 0.532
        self.assertEqual(len(self.spy), 1)

    def test_shape_emits_recalculate(self):
        self.cgh.shape = (256, 256)
        self.assertEqual(len(self.spy), 1)

    def test_unrelated_attr_does_not_emit(self):
        self.cgh._custom = 42
        self.assertEqual(len(self.spy), 0)

    def test_same_value_does_not_emit(self):
        self.cgh.wavelength = self.cgh.wavelength
        self.assertEqual(len(self.spy), 0)

    def test_same_shape_does_not_emit(self):
        self.cgh.shape = self.cgh.shape
        self.assertEqual(len(self.spy), 0)


class TestProperties(unittest.TestCase):

    def setUp(self):
        self.cgh = QCGH()
        self.props = self.cgh.properties

    def test_returns_list(self):
        self.assertIsInstance(self.props, list)

    def test_contains_shape(self):
        self.assertIn('shape', self.props)

    def test_contains_all_calibration_attrs(self):
        for name in QCGH._fields:
            self.assertIn(name, self.props)

    def test_length(self):
        self.assertEqual(len(self.props), len(QCGH._settings))


class TestSettings(unittest.TestCase):

    def setUp(self):
        self.cgh = QCGH()

    def test_returns_dict(self):
        self.assertIsInstance(self.cgh.settings, dict)

    def test_keys_match_fields(self):
        self.assertEqual(set(self.cgh.settings.keys()),
                         {*QCGH._fields, 'iterations'})

    def test_values_match_attrs(self):
        for key, value in self.cgh.settings.items():
            self.assertEqual(value, getattr(self.cgh, key))

    def test_setter_updates_attr(self):
        self.cgh.settings = {'wavelength': 0.532}
        self.assertAlmostEqual(self.cgh.wavelength, 0.532)

    def test_setter_multiple_attrs(self):
        self.cgh.settings = {'xc': 100., 'yc': 200.}
        self.assertAlmostEqual(self.cgh.xc, 100.)
        self.assertAlmostEqual(self.cgh.yc, 200.)

    def test_setter_emits_recalculate_once(self):
        spy = QtTest.QSignalSpy(self.cgh.recalculate)
        self.cgh.settings = {'xc': 100., 'yc': 200., 'wavelength': 0.5}
        self.assertEqual(len(spy), 1)

    def test_setter_with_nothing_new_emits_nothing(self):
        spy = QtTest.QSignalSpy(self.cgh.recalculate)
        self.cgh.settings = self.cgh.settings
        self.assertEqual(len(spy), 0)

    def test_setter_unknown_key_does_not_raise(self):
        try:
            with self.assertLogs('QHOT.lib.holograms.qcgh', level='WARNING'):
                self.cgh.settings = {'nonexistent': 42}
        except Exception as e:
            self.fail(f'settings setter raised unexpectedly: {e}')

    def test_setter_unknown_key_logs_warning(self):
        with patch.object(_cgh_mod, 'logger') as mock_logger:
            self.cgh.settings = {'nonexistent': 42}
            mock_logger.warning.assert_called_once()


class TestDerivedProperties(unittest.TestCase):

    def setUp(self):
        self.cgh = QCGH(shape=(480, 640))

    def test_height(self):
        self.assertEqual(self.cgh.height, 480)

    def test_width(self):
        self.assertEqual(self.cgh.width, 640)

    def test_wavenumber(self):
        cgh = QCGH(wavelength=1.0, n_m=1.0)
        self.assertAlmostEqual(cgh.wavenumber, 2.*np.pi)

    def test_wavenumber_scales_with_n_m(self):
        cgh1 = QCGH(n_m=1.0)
        cgh2 = QCGH(n_m=2.0)
        self.assertAlmostEqual(cgh2.wavenumber, 2.*cgh1.wavenumber)

    def test_qprp_positive(self):
        self.assertGreater(QCGH().qprp, 0.)

    def test_qpar_positive(self):
        self.assertGreater(QCGH().qpar, 0.)

    def test_qpar_less_than_qprp(self):
        cgh = QCGH()
        self.assertLess(cgh.qpar, cgh.qprp)

    def test_follow_the_calibration(self):
        before = self.cgh.qprp
        self.cgh.magnification = 50.
        self.assertAlmostEqual(self.cgh.qprp, 2. * before)


class TestOptics(unittest.TestCase):

    def test_is_the_optics_of_the_calibration(self):
        cgh = QCGH(thetac=12., xc=33.)
        self.assertIsInstance(cgh.optics, Optics)
        self.assertEqual({**cgh.optics.settings, 'iterations': 0},
                         cgh.settings)

    def test_is_the_same_value_until_the_calibration_changes(self):
        cgh = QCGH()
        first = cgh.optics
        self.assertIs(cgh.optics, first)
        cgh.xc = 99.
        self.assertIsNot(cgh.optics, first)
        self.assertEqual(cgh.optics.xc, 99.)

    def test_a_taken_snapshot_does_not_change(self):
        cgh = QCGH(xc=10.)
        snapshot = cgh.optics
        cgh.xc = 20.
        cgh.settings = {'wavelength': 0.5}
        self.assertEqual(snapshot.xc, 10.)
        self.assertAlmostEqual(snapshot.wavelength, 1.064)


class SlowBackend(NumpyBackend):

    '''A backend that takes its time and says what it did.'''

    def __init__(self, delay=0.15, fail=0):
        super().__init__()
        self.delay, self.fail = delay, int(fail)
        self.threads, self.patterns, self.optics = [], [], []
        self.running = self.most_running = 0
        self.lock = threading.Lock()

    def hologram(self, pattern, optics, *args):
        with self.lock:
            self.running += 1
            self.most_running = max(self.most_running, self.running)
        try:
            self.threads.append(threading.current_thread())
            self.patterns.append(pattern)
            self.optics.append(optics)
            time.sleep(self.delay)
            if self.fail > 0:
                self.fail -= 1
                raise RuntimeError('no hologram today')
            return super().hologram(pattern, optics, *args)
        finally:
            with self.lock:
                self.running -= 1


def wait_for(spy, count, timeout=5000):
    '''Run the event loop until the spy has caught ``count`` signals.'''
    waited = 0
    while len(spy) < count and waited < timeout:
        QtTest.QTest.qWait(10)
        waited += 10
    return len(spy) >= count


class PipelineCase(unittest.TestCase):

    def make(self, backend=None, **kwargs):
        cgh = QCGH(**{**dict(shape=SHAPE, xc=32., yc=24.), **kwargs},
                  backend=backend)
        self.addCleanup(cgh.stop)
        self.ready = QtTest.QSignalSpy(cgh.hologramReady)
        self.failed = QtTest.QSignalSpy(cgh.computeFailed)
        return cgh

    def pattern(self, *xs):
        return tuple(tweezer(x, 20 + x % 7).spec() for x in xs)


class TestPipeline(PipelineCase):

    def test_computes_the_hologram_of_a_pattern(self):
        cgh = self.make().start()
        pattern = self.pattern(10, 30, 50)
        cgh.compute(pattern)
        self.assertTrue(wait_for(self.ready, 1))
        h = np.array(self.ready[0][0])
        self.assertEqual(h.dtype, np.uint8)
        expected = ref.hologram(pattern, cgh.optics)
        self.assertLessEqual(levels(h, expected).max(), 1)

    def test_an_empty_pattern(self):
        cgh = self.make().start()
        cgh.compute(())
        self.assertTrue(wait_for(self.ready, 1))
        self.assertTrue((np.array(self.ready[0][0]) == 127).all())

    def test_computes_in_a_thread_of_its_own(self):
        backend = SlowBackend(delay=0.01)
        cgh = self.make(backend).start()
        cgh.compute(self.pattern(10))
        self.assertTrue(wait_for(self.ready, 1))
        self.assertIsNot(backend.threads[0], threading.main_thread())

    def test_returns_before_the_hologram_is_done(self):
        cgh = self.make(SlowBackend(delay=0.3)).start()
        t0 = time.perf_counter()
        cgh.compute(self.pattern(10))
        self.assertLess(time.perf_counter() - t0, 0.1)
        self.assertEqual(len(self.ready), 0)
        self.assertTrue(wait_for(self.ready, 1))

    def test_holograms_arrive_in_the_thread_that_asked(self):
        cgh = self.make().start()
        where = []
        cgh.hologramReady.connect(
            lambda *_: where.append(threading.current_thread()))
        cgh.compute(self.pattern(10))
        wait_for(self.ready, 1)
        self.assertIs(where[0], threading.main_thread())

    def test_requests_before_start_wait_for_it(self):
        cgh = self.make()
        cgh.compute(self.pattern(10))
        QtTest.QTest.qWait(100)
        self.assertEqual(len(self.ready), 0)
        cgh.start()
        self.assertTrue(wait_for(self.ready, 1))

    def test_can_be_restarted(self):
        cgh = self.make().start()
        cgh.compute(self.pattern(10))
        wait_for(self.ready, 1)
        cgh.stop()
        cgh.stop()
        cgh.start()
        cgh.compute(self.pattern(20))
        self.assertTrue(wait_for(self.ready, 2))

    def test_start_returns_itself_and_emits_recalculate_once(self):
        cgh = self.make()
        spy = QtTest.QSignalSpy(cgh.recalculate)
        self.assertIs(cgh.start(), cgh)
        self.assertEqual(len(spy), 1)

    def test_stop_does_not_raise_without_start(self):
        QCGH().stop()


class TestLatestWins(PipelineCase):

    def test_one_hologram_at_a_time(self):
        backend = SlowBackend(delay=0.05)
        cgh = self.make(backend).start()
        for n in range(6):
            cgh.compute(self.pattern(10 + n))
            QtTest.QTest.qWait(5)
        wait_for(self.ready, 2)
        QtTest.QTest.qWait(200)
        self.assertEqual(backend.most_running, 1)

    def test_only_the_newest_of_the_waiting_requests_is_computed(self):
        backend = SlowBackend(delay=0.2)
        cgh = self.make(backend).start()
        patterns = [self.pattern(10 + n) for n in range(6)]
        for pattern in patterns:
            cgh.compute(pattern)
        self.assertTrue(wait_for(self.ready, 2))
        QtTest.QTest.qWait(300)
        self.assertEqual(len(self.ready), 2)
        self.assertEqual(backend.patterns, [patterns[0], patterns[-1]])

    def test_the_last_hologram_is_of_the_last_pattern(self):
        cgh = self.make(SlowBackend(delay=0.1)).start()
        patterns = [self.pattern(10 + 8 * n) for n in range(4)]
        for pattern in patterns:
            cgh.compute(pattern)
        wait_for(self.ready, 2)
        QtTest.QTest.qWait(300)
        last = np.array(self.ready[len(self.ready) - 1][0])
        self.assertLessEqual(
            levels(last, ref.hologram(patterns[-1], cgh.optics)).max(), 1)

    def test_a_request_while_idle_is_computed_at_once(self):
        backend = SlowBackend(delay=0.01)
        cgh = self.make(backend).start()
        for n in range(3):
            cgh.compute(self.pattern(10 + n))
            self.assertTrue(wait_for(self.ready, n + 1))
        self.assertEqual(len(backend.patterns), 3)


class TestSnapshots(PipelineCase):

    def test_the_calibration_is_captured_when_it_is_asked_for(self):
        backend = SlowBackend(delay=0.2)
        cgh = self.make(backend).start()
        pattern = self.pattern(10, 30)
        old = cgh.optics
        cgh.compute(pattern)
        cgh.xc = 20.
        cgh.thetac = 15.
        self.assertTrue(wait_for(self.ready, 1))
        self.assertIs(backend.optics[0], old)
        self.assertEqual(backend.optics[0].xc, 32.)

    def test_a_waiting_request_keeps_the_calibration_it_was_made_with(self):
        backend = SlowBackend(delay=0.2)
        cgh = self.make(backend).start()
        cgh.compute(self.pattern(10))
        QtTest.QTest.qWait(30)
        cgh.xc = 40.
        cgh.compute(self.pattern(20))
        cgh.xc = 50.
        wait_for(self.ready, 2)
        self.assertEqual(backend.optics[1].xc, 40.)

    def test_the_new_calibration_reaches_the_next_hologram(self):
        cgh = self.make(SlowBackend(delay=0.01)).start()
        pattern = self.pattern(10, 30)
        cgh.compute(pattern)
        wait_for(self.ready, 1)
        cgh.thetac = 20.
        cgh.compute(pattern)
        wait_for(self.ready, 2)
        a, b = (np.array(self.ready[n][0]) for n in (0, 1))
        self.assertGreater(levels(a, b).max(), 1)
        self.assertLessEqual(
            levels(b, ref.hologram(pattern, cgh.optics)).max(), 1)


class TestIterations(PipelineCase):

    '''One iteration for each hologram, as many as there should be.'''

    def settle(self, count):
        self.assertTrue(wait_for(self.ready, count))
        QtTest.QTest.qWait(60)
        self.assertEqual(len(self.ready), count)

    def test_none_makes_one_hologram(self):
        self.make().start().compute(self.pattern(10, 30, 50))
        self.settle(1)

    def test_each_makes_the_hologram_better(self):
        cgh = self.make(iterations=4).start()
        pattern = self.pattern(10, 32, 57)
        cgh.compute(pattern)
        self.settle(4)
        for n in range(4):
            with self.subTest(iteration=n + 1):
                d = levels(np.array(self.ready[n][0]),
                           ref.hologram(pattern, cgh.optics, n + 1))
                self.assertLess(np.count_nonzero(d > 1), 0.01 * d.size)

    def test_a_new_pattern_does_not_wait_for_the_old_one(self):
        backend = SlowBackend(delay=0.05)
        cgh = self.make(backend, iterations=100).start()
        old, new = self.pattern(10, 30), self.pattern(20, 40)
        cgh.compute(old)
        self.assertTrue(wait_for(self.ready, 2))
        count = len(backend.patterns)       # one may be under way
        cgh.compute(new)
        self.assertTrue(wait_for(self.ready, count + 2))
        self.assertEqual(backend.patterns[count], new)

    def test_changing_the_number_makes_a_new_hologram(self):
        cgh = self.make().start()
        cgh.follow(Source(10, 30), interval=5)
        self.settle(1)
        cgh.iterations = 3
        self.settle(4)

    def test_a_failure_is_reported_once(self):
        cgh = self.make(SlowBackend(delay=0.01, fail=100), iterations=5)
        cgh.start().compute(self.pattern(10))
        self.assertTrue(wait_for(self.failed, 1))
        QtTest.QTest.qWait(100)
        self.assertEqual(len(self.failed), 1)

    def test_the_phases_are_those_of_the_hologram(self):
        cgh = self.make(iterations=3).start()
        pattern = self.pattern(10, 32, 57)
        design = [spec.phase for spec in pattern]
        self.assertEqual(cgh.phases(pattern), design)       # none was made
        cgh.compute(pattern)
        self.settle(3)
        found = np.exp(1j * np.array(cgh.phases(pattern)))
        a = ref.optimize(pattern, cgh.optics, 3)
        np.testing.assert_allclose(found, a / np.abs(a), atol=1e-3)
        cgh.iterations = 0
        cgh.compute(pattern)
        self.settle(4)
        self.assertEqual(cgh.phases(pattern), design)

    def test_it_is_a_setting_but_not_a_part_of_the_optics(self):
        cgh = self.make()
        optics = cgh.optics.settings
        cgh.settings = {'iterations': 7}
        self.assertEqual(cgh.iterations, 7)
        self.assertEqual(cgh.settings['iterations'], 7)
        self.assertEqual(cgh.optics.settings, optics)


class Source(QtCore.QObject):

    '''A source of patterns, as the overlay of traps is.'''

    patternChanged = QtCore.Signal()

    def __init__(self, *xs):
        super().__init__()
        self.xs = xs

    def pattern(self):
        return tuple(tweezer(x, 20 + x % 7).spec() for x in self.xs)

    def change(self, *xs):
        self.xs = xs
        self.patternChanged.emit()


class TestFollow(PipelineCase):

    INTERVAL = 5

    def follow(self, source, **kwargs):
        cgh = self.make(**kwargs)
        self.assertIs(cgh.follow(source, interval=self.INTERVAL), cgh)
        return cgh

    def hologram(self, n=-1):
        return np.array(self.ready[n][0])

    def test_the_first_hologram_comes_when_the_pipeline_starts(self):
        cgh = self.follow(Source(10, 30))
        QtTest.QTest.qWait(50)
        self.assertEqual(len(self.ready), 0)        # not running yet
        cgh.start()
        self.assertTrue(wait_for(self.ready, 1))
        expected = ref.hologram(Source(10, 30).pattern(), cgh.optics)
        self.assertLessEqual(levels(self.hologram(), expected).max(), 1)

    def test_a_change_of_the_pattern_brings_a_hologram(self):
        source = Source(10)
        cgh = self.follow(source).start()
        self.assertTrue(wait_for(self.ready, 1))
        source.change(10, 40, 50)
        self.assertTrue(wait_for(self.ready, 2))
        expected = ref.hologram(source.pattern(), cgh.optics)
        self.assertLessEqual(levels(self.hologram(), expected).max(), 1)

    def test_a_change_of_the_calibration_brings_a_hologram(self):
        cgh = self.follow(Source(10, 30)).start()
        self.assertTrue(wait_for(self.ready, 1))
        before = self.hologram()
        cgh.wavelength = 0.8
        self.assertTrue(wait_for(self.ready, 2))
        self.assertFalse(np.array_equal(self.hologram(), before))

    def test_nothing_is_computed_when_nothing_changes(self):
        self.follow(Source(10)).start()
        self.assertTrue(wait_for(self.ready, 1))
        QtTest.QTest.qWait(100)
        self.assertEqual(len(self.ready), 1)

    def test_changes_in_one_interval_make_one_request(self):
        calls = []
        source = Source(10)
        cgh = self.follow(source)
        cgh.compute = calls.append
        cgh.start()
        QtTest.QTest.qWait(30)
        calls.clear()
        for x in range(20, 60):
            source.change(x)
        QtTest.QTest.qWait(30)
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0], source.pattern())      # the newest

    def test_the_hologram_is_of_the_last_pattern(self):
        source = Source(10)
        cgh = self.follow(source).start()
        wait_for(self.ready, 1)
        for x in range(20, 40):
            source.change(x)
        QtTest.QTest.qWait(200)
        expected = ref.hologram(source.pattern(), cgh.optics)
        self.assertLessEqual(levels(self.hologram(), expected).max(), 1)

    def test_nothing_is_requested_after_stop(self):
        source = Source(10)
        cgh = self.follow(source).start()
        wait_for(self.ready, 1)
        cgh.stop()
        count = len(self.ready)
        source.change(33)
        QtTest.QTest.qWait(100)
        self.assertEqual(len(self.ready), count)

    def test_it_follows_again_after_a_restart(self):
        source = Source(10)
        cgh = self.follow(source).start()
        wait_for(self.ready, 1)
        cgh.stop()
        source.change(44)
        cgh.start()
        self.assertTrue(wait_for(self.ready, 2))
        expected = ref.hologram(source.pattern(), cgh.optics)
        self.assertLessEqual(levels(self.hologram(), expected).max(), 1)

    def test_a_new_source_replaces_the_old_one(self):
        old, new = Source(10), Source(30)
        cgh = self.follow(old).start()
        wait_for(self.ready, 1)
        cgh.follow(new, interval=self.INTERVAL)
        self.assertTrue(wait_for(self.ready, 2))
        count = len(self.ready)
        old.change(55)                              # no longer followed
        QtTest.QTest.qWait(100)
        self.assertEqual(len(self.ready), count)
        new.change(56)
        self.assertTrue(wait_for(self.ready, count + 1))

    def test_a_cgh_that_follows_nothing_requests_nothing(self):
        cgh = self.make().start()
        QtTest.QTest.qWait(100)
        self.assertEqual(len(self.ready), 0)

    def test_the_default_interval(self):
        self.assertEqual(QCGH.INTERVAL, 15)


class TestShutdown(unittest.TestCase):

    '''A pipeline must not leave its thread running when it is gone.

    A thread that is still running while Python shuts down made the
    process abort now and then, so a program that forgets ``stop()`` must
    still end cleanly.
    '''

    def started(self):
        return QCGH(shape=SHAPE, xc=32., yc=24.).start()

    def test_the_finalizer_stops_the_thread(self):
        cgh = self.started()
        thread = cgh._thread
        self.assertTrue(thread.isRunning())
        cgh._finalizer()    # what runs when Python exits
        self.assertFalse(thread.isRunning())

    def test_a_dropped_pipeline_stops_its_thread(self):
        cgh = self.started()
        thread = cgh._thread
        del cgh
        gc.collect()
        self.assertFalse(thread.isRunning())

    def test_stopping_it_retires_the_finalizer(self):
        cgh = self.started()
        finalizer = cgh._finalizer
        cgh.stop()
        self.assertFalse(finalizer.alive)

    def test_a_restarted_pipeline_is_finalized_too(self):
        cgh = self.started()
        cgh.stop()
        cgh.start()
        thread = cgh._thread
        self.assertTrue(cgh._finalizer.alive)
        cgh._finalizer()
        self.assertFalse(thread.isRunning())


class TestFailure(PipelineCase):

    def test_the_reason_is_reported(self):
        cgh = self.make(SlowBackend(delay=0.01, fail=1)).start()
        cgh.compute(self.pattern(10))
        self.assertTrue(wait_for(self.failed, 1))
        self.assertEqual(self.failed[0][0], 'no hologram today')
        self.assertEqual(len(self.ready), 0)

    def test_the_traceback_of_a_failure_is_logged(self):
        cgh = self.make(SlowBackend(delay=0.01, fail=1)).start()
        with self.assertLogs('QHOT.lib.holograms.qhologramworker',
                             level='ERROR') as logs:
            cgh.compute(self.pattern(10))
            wait_for(self.failed, 1)
        self.assertIsNotNone(logs.records[0].exc_info)
        self.assertIn('no hologram today', str(logs.records[0].exc_info[1]))

    def test_a_failure_does_not_block_the_next_request(self):
        cgh = self.make(SlowBackend(delay=0.01, fail=1)).start()
        cgh.compute(self.pattern(10))
        wait_for(self.failed, 1)
        cgh.compute(self.pattern(20))
        self.assertTrue(wait_for(self.ready, 1))

    def test_a_waiting_request_is_computed_after_a_failure(self):
        cgh = self.make(SlowBackend(delay=0.1, fail=1)).start()
        cgh.compute(self.pattern(10))
        cgh.compute(self.pattern(20))
        self.assertTrue(wait_for(self.ready, 1))
        self.assertEqual(len(self.failed), 1)

    def test_an_unknown_kind_is_reported_not_raised(self):
        from QHOT.lib.traps import TrapSpec
        cgh = self.make().start()
        cgh.compute((TrapSpec(kind='NoSuchTrap', r=(0., 0., 0.)),))
        self.assertTrue(wait_for(self.failed, 1))
        self.assertIn('NoSuchTrap', self.failed[0][0])


if __name__ == '__main__':
    unittest.main()

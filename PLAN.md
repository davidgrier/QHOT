# QHOT Roadmap: Recreating and Surpassing pyfab

Written 2026-10-27 after a review of pyfab (`~/python/pyfab`), QInstrument
3.0.2, QVideo 4.9 and QHOT 1.5.0.  Code-level claims come from reading
source; pyfab was not run.  Items marked "unverified" need confirmation.

Status updated 2026-11-14: Phase 0 is done (see section 4), and sections 2
and 3 say where it changed what they describe.

Status of 2026-12-20: nothing of Phase 1 to 3 is built in this repository
(items 4 to 14 are open; the Hardware tab of items 8 to 11 is not here).
Since 2026-11-14 QHOT has the Uniformity tab (QVideo's
`QUniformityWidget`, which is not the histogram of item 7), a file beside
each video (`lib/qsidecar.py`), a hologram engine that needs no Qt (a script
or a notebook computes a hologram without a `QApplication`), the naming and
layout rules of QVideo (`CLAUDE.md`, "Naming conventions"), and a CI of four
test legs a push.  Items 4 and 5 are the next ones that the code is ready
for: a new kind of trap is a `QTrap` subclass in `traps/` and a function in
`lib/traps/structure.py` (`traps/README`).

## 1. What pyfab does

| Capability | pyfab implementation |
|---|---|
| Live video | `QCamera` (OpenCV, Spinnaker), filter chain, histogram tab |
| Recording | `QDVR` (AVI, HDF5), player |
| Trap overlay | `QTrappingPattern` (pyqtgraph `ScatterPlotItem`): add, delete, group, move, wheel-for-z |
| Trap types | Tweezer, vortex, ring, tilted ring, Bessel, Bessel-IPH, line, trefoil, ultra, custom (CPU and CUDA) |
| CGH | numba CPU, CUDA, cupy; background field for aberration correction |
| Hardware | IPG laser and Prior Proscan stage on a Hardware tab (hidden if absent) |
| Tasks | About 35: Assemble (A*), AutoTrap, Circle, Lattice, Overlap, SwitchPlaces, Sedimentation, MoveRecordZ, RecordBackground, ...; experiments saved as JSON |
| Vision | pylorenzmie and CNNLorenzMie: real-time localizer and estimator, post-hoc trajectories (`toVision`, `doVision`, `AutoTrap`) |
| Config | Ad hoc JSON; Qt resource-compiled help |

Debt: PyQt5 only, hard-coded paths, 2020-era pinned dependencies,
`obsolete/` code, compiled `.ui` files, hardware wired in directly.

## 2. Where QHOT stands

Ahead of pyfab:

- Trap model: `QTrap`, `QTrapGroup` and `QTrapOverlay` are separate; undo/redo,
  locking, group rotation and JSON round-trip.
- CGH: NumPy, numba, PyTorch (Apple GPU, CUDA, CPU) and CuPy backends with
  automatic selection, each tested against a plain reference implementation
  (CuPy only against a NumPy stand-in until it is tried on a GPU).  A
  hologram is computed from an immutable pattern, with no cache to
  invalidate.
- Tasks: `QTask` state machine, `QTaskManager` with blocking and background
  tasks, saved and reorderable queue, parameter tree.
- Calibration: ParameterTree backed by TOML.
- Hygiene: `qtpy`, PyPI, Zenodo, CI with lint, type checking and a coverage
  floor, about 1,900 tests, docs.

Missing relative to pyfab:

- Trap types: Bessel, line, trefoil, custom, tilted ring.
- CGH background (aberration) field.
- All hardware control (no QInstrument integration).
- Vision and AutoTrap.
- Most of the task library (Circle, Assemble, Lattice, Overlap, SwitchPlaces,
  Sedimentation, MoveRecordZ).
- Histogram tab.

## 3. Assessment of QHOT's divergences from pyfab

| Choice | Verdict | Reasoning |
|---|---|---|
| Delegate video, DVR, filters, histogram to QVideo | Positive | Removes about 40% of pyfab's code; QVideo 4.9 has recorder and player, filter rack, histogram, ROI, YOLO and trackpy overlays |
| `qtpy` instead of PyQt5 | Positive | PyQt6 is production on macOS; future-proof |
| `QTrapOverlay` for the traps, `Gestures` and `grouping` for what the mouse does to them | Positive | Much cleaner than `ScatterPlotItem` plus raw mouse signals |
| Trap tree with groups, `toDict`, class registry | Positive | Makes tasks and files serializable |
| Per-trap field cache | Replaced | The 2.0 redesign computes a hologram from a flat pattern with a separable matrix product, measured about 100 times faster, so there is no cache |
| Torch CGH | Positive | Portable replacement for CUDA-only code |
| TOML and ParameterTree for calibration | Mostly positive | Declarative and editable; TOML suits instrument profiles |
| `QUndoStack` | Positive | Accidental moves are common |
| Compute driven by `screen.newFrame` | Fixed | It coupled hologram latency to the display rate (capped at 30 fps); Phase 0, item 2 |
| CGH on a `QThread` reading live trap objects | Fixed | The worker read trap attributes while the main thread changed them; it now computes from an immutable snapshot; Phase 0, item 1 |
| One monolithic window and `.ui` | Mixed | Fine now; unwieldy once hardware and vision arrive |
| Tasks call `animateClick()` on `QDVRWidget` buttons | Fixed | They drive the headless recorder and player; Phase 0, item 3 |
| `QHOT.__init__` reaches into `dvr.source` and `playback` | Neutral | Ties it to QDVRWidget internals |

Net: QHOT is a clear improvement.  The two things to change were the
frame-coupled compute and the thread-safety model, and both are done.

## 4. Plan

### Phase 0: foundations (QHOT)

1. **Done (2026-10-29).** Make CGH thread-safe.  `compute()` takes an immutable snapshot (position,
   amplitude, phase and structure parameters per leaf) built on the main
   thread; the worker owns the cache.
2. **Done (2026-10-29).** Decouple compute from display: a coalescing, latest-wins compute loop with
   its own rate limit.  `newFrame` stays for tasks.
3. **Done (2026-10-29).** Tasks drive `dvr.recorder` and `dvr.playback` instead of clicking buttons.

### Phase 1: parity with pyfab's core

4. Trap types as plugins on `QTrap.__init_subclass__`: Bessel, line, trefoil,
   custom, tilted ring.
5. CGH background field, for the flatness of the SLM.  The aberrations of the
   optics are corrected for each trap (`lib/holograms/aberrations.py`).
6. Port high-value tasks: Circle, Lattice, Overlap, SwitchPlaces, Assemble,
   Sedimentation.
7. Histogram tab using QVideo's `QVideo.widgets.QHistogramWidget`.

### Phase 2: hardware through QInstrument

8. Hardware tab built on `QInstrumentRack`.  QInstrument already has
   IPGLaser, Proscan and Novanta Opus, each with widget, tree, fake and
   instrument classes; the fakes make the tab testable without hardware.
9. Optional instrument interface in the profile file so tasks can use
   `laser.power` and `stage.z`; add a `MoveStage` task for 3D experiments.
10. Add missing devices to QInstrument as needed (shutters, etc.).
11. Per-rig TOML profiles: camera, SLM geometry, CGH parameters, instrument
    list.  Replaces `parameters.toml` and `~/.QInstrument` JSON.

### Phase 3: vision and automation

12. Detection as a QVideo capability.  QVideo already has trackpy and YOLO
    overlays and a `blob` filter; add a `QDetector` that emits particle
    positions per frame.
13. QHOT `AutoTrap` (detect, then trap) and closed-loop tracking tasks;
    pylorenzmie as an optional backend.
14. Experiment log of trap events and timestamps, with trajectory export.

### Changes needed in the sibling projects

- QVideo: detection pipeline (item 12); hardware ROI and binning (already in
  its `TODO.md`); documented headless recording API (largely done).
- QInstrument: composing instruments into a profile; a thread-model note for
  use from tasks.  The 3.0.x threading fixes suggest it is still settling.

## 5. Recommended order

Items 1 and 2 came first, because everything later depends on a reliable
compute loop, and they are done.  Next is the QInstrument Hardware tab (items
8 to 11), the largest gap relative to pyfab and built on code that already
exists.

# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

```bash
# Run all tests
python -m pytest --tb=short -q

# Run a single test file
python -m pytest tests/test_qhotscreen.py

# Run a single test
python -m pytest tests/test_qhotscreen.py::ClassName::test_method

# Run with coverage report
python -m pytest --cov=QHOT --cov-report=term-missing

# Build HTML documentation  (output: docs/_build/html/index.html)
sphinx-build -b html docs docs/_build/html
```

**Install for development:**
```bash
pip install -e ".[dev,pyqt6]"  # or pyqt5
pip install -e ".[docs]"  # for documentation builds
```

**Launch the application:**
```bash
qhot            # or python -m QHOT
```

**Before a commit:** `pre-commit install` (with `pip install pre-commit ruff`) runs ruff and the style, import-order, docstring and import-cycle tests, about seven seconds, which are the checks that otherwise fail late in CI.

## Releasing

`pyproject.toml` is the single source of truth for the version.  `CITATION.cff`
is updated by CI on a tag push: never edit it by hand.

1. Write the section of `CHANGELOG.md` for the version, bump `version` in
   `pyproject.toml`, and refresh the editable install (`pip install -e .
   --no-deps` in the development environment).
2. Commit and push `main`, and wait for the `Tests` workflow to pass on
   every job (Python 3.11, 3.12 and 3.14, PyQt5 and PyQt6, the wheel, lint,
   types).  Then run the weekly workflow on the same commit, which has the
   macOS job, and wait for it to pass: `gh workflow run experimental.yml`.
3. Tag and push the tag:

```bash
git tag vX.Y.Z && git push origin vX.Y.Z
```

The tag push triggers the workflows by itself: `Publish` builds the package,
publishes it to PyPI and **creates the GitHub Release** (which fires the
Zenodo webhook that mints a DOI), and `Update CITATION.cff` commits the new
version back to `main`.  Do not run `gh release create`: it conflicts with the
workflow.  Pull `main` afterward to get the citation commit.

**Clean up the `qh` environment** (`~/python/venvs/qh`) after refreshing the
editable install of QHOT or of QVideo for a new version: pip leaves the files
of the old versions in `site-packages`.  Delete by hand `qhot-*.dist-info`,
`__editable__.qhot-*.pth` and `__editable___qhot_*_finder.py`, and the same
three for `qvideo`, and keep those of the current versions.  The `.pth` and
`_finder.py` files run whenever Python starts, and can make a module that was
moved or deleted seem to exist.  Refresh the install after changing the
dependencies too.

The requirement on QVideo (`QVideo[dvr,stream]>=`) in `pyproject.toml` and in the
README names the oldest release that has what QHOT uses: raise it only after
that release of QVideo is on PyPI.

## Architecture

**Layout, as in QVideo:** `lib/` is the framework (the pipeline, the document and file classes, the base classes `QTrap` and `QTask`, the overlay, the managers and widgets), and the top-level packages that are families of implementations stand beside it: `traps/` (one module for each kind of trap) and `tasks/` (one for each kind of task), as `cameras/` and `filters/` do in QVideo. `lib/traps` and `lib/tasks` hold what a family shares; `QHOT.traps` and `QHOT.tasks` hold the members, and importing them registers the members. `traps/README` and `tasks/README` say how to write a member.

QHOT is a holographic optical trapping system. It uses a spatial light modulator (SLM) to display computer-generated holograms (CGH) that focus laser light into configurable optical traps. The main window (`qhot.py`) orchestrates several subsystems connected via Qt signals:

```
qhot.py (QHOTWindow)
  ├── QHOTScreen      — live video display with interactive trap overlay
  ├── QSLM            — SLM display window (secondary screen, shows phase pattern)
  ├── QCGH            — calibration and hologram pipeline (computes in a QThread)
  ├── QCGHTree        — Qt parameter tree for CGH calibration
  ├── QSaveFile       — names and writes the files: images, JSON, TOML config
  ├── QDocument       — a file that is opened and saved, with messages: QJsonDocument (traps), QTomlDocument (queue: people write it by hand)
  └── QImageFile      — image and hologram files: save, save as
```

**Signal flow:** a trap, or a group of traps, changes (`changed`, which a change of structure also emits) or the traps are added or removed → `QTrapOverlay.patternChanged`; or the calibration changes → `QCGH.recalculate`. `QCGH.follow(overlay)` notes that the hologram is stale, and a timer of the CGH (`QCGH.INTERVAL`, independent of the video) calls `QCGH.compute(overlay.pattern())` → the worker thread computes with a `Backend` → `QCGH.hologramReady` → `QSLM.setData()` updates SLM display. `QHOT` only makes the connections.

**Starting up:** `main()` reads the command line, shows the splash screen and starts QVideo's `QCameraOpener`, which opens the camera in a thread, while it makes the SLM and the hologram engine on the main thread. If either fails, `main()` stops the opener and exits with the message; otherwise it waits for the camera, builds the tree and the window, and sets `opener.camera = None` (the interface has it now).

**Threading rule:** the compute thread must never touch anything the interface edits. `QCGH.compute` captures two plain values at the request: the pattern (`QTrapOverlay.pattern()`, a tuple of immutable `TrapSpec`) and the calibration (`QCGH.optics`, an immutable `Optics`). Anything a hologram depends on must therefore be in the `TrapSpec` or the `Optics`. There are no locks and no caches to invalidate: a hologram is computed from scratch, and the only things kept between holograms are the structuring fields, keyed by value, and, if `iterations` is not 0, the weight and phase that the optimizer found for each trap (the worker's `_memory`, keyed by the design of the trap, not its position), where the next iteration begins.

**The algorithm** is stated in `lib/holograms/reference.py` (slow, literal, float64). Backends are tested against it, so change the reference and its tests first, then make a backend agree. A trap's field is `amplitude * exp(i phase) * D(r) * S`, where `D` is the displacement and `S` the structuring field (`structuring_field(kind, geometry, **params)` in `lib/traps/structure.py`, a function of values, given only a `Geometry`; `QTrap.structuringField` calls it, and a new kind of trap with a structure adds its function there). A group's structure is the superposition of its members', recursively. A plain group has no amplitude of its own; a composite (`QTrapGroup.composite = True`) does.

**Trap hierarchy:**
- `lib/traps/qtrap.py` — base class; all traps have a 3D position and phase profile
- `lib/traps/qtrapgroup.py` — recursive grouping of traps
- `lib/traps/qtrapoverlay.py` — a `pyqtgraph.ScatterPlotItem` that keeps the traps, their spots and brushes, the marks and the undo stack
- `lib/traps/gestures.py` — what the mouse does (`Gestures`, owned by the overlay as `overlay.gestures`: the state of a drag, a rotation and a rubber band) and `lib/traps/grouping.py` — grouping and breaking (`group_within`, `break_group`)
- **The Qt hierarchy is the truth; the spots follow from it.**  Traps and groups are Qt children of the overlay and of one another.  The overlay keeps no list of its own: `overlay.refresh()` makes the spots, and the connections that keep them where the traps are, from the hierarchy, and anything that changes which traps are there or how they are grouped calls it (adding, removing, clearing, reshaping an array, `group_within`, `break_group`).  A spot holds its trap (`spot.data()`), and `overlay.leaves()` and `overlay.spotOf(trap)` are how to ask.
- **A trap is a top-level item or a member of a group, and a group holds two traps or more.**  A group left with one dissolves, and its trap takes its place (at the top level or in the group above); a group with none goes.  Observers of the overlay (the Traps tab) know the top-level items: a change of structure emits `trapRemoved` for the top-level item that changes and `trapAdded` for what is at the top level afterwards.  Arrays and a file may hold a group of one; breaking its trap dissolves it.
- **A group keeps its own center.** Move a group as a whole (`group.r = ...`, which `QTrapOverlay.markedGroups` and iterating the overlay give you), never the traps of a group one by one: an array makes its traps again around its center when it is saved, loaded or reshaped. Removing a group from the overlay detaches only the group, so that undo restores all of it.
- `traps/` — concrete trap types: `QTweezer`, `QVortex`, `QRingTrap`, `QTrapArray`, `QLetterArray`, `QTextArray`

**The window's size is Qt's and QVideo's.**  `QVideoScreen` fits the window to the video (when it first has a shape, when it is first shown, and 300 ms after the shape stops changing) from the `sizeHint()` of the window, which is Qt's own: do not override it, and do not measure the height of the menu bar and the status bar from live geometry, which is wrong until the layout has run (it made the window a fraction of the video on a laptop display).  A resize by the user is left alone, as in QCamcorder, and the video is shown whole with bars; `tests/test_qhot.py::TestTheWindowSize` checks both.

**A video has a file beside it** (`lib/qsidecar.py`): `video_<time>.toml`, written when a recording starts and again when it ends, with the camera settings (what the tree shows, after `flush()`: the camera cannot change while the recorder records), the calibration, the traps at the start and the times and frame count.  It is TOML, as the queue is.  It is not the place for per-frame data (the times of the frames, the positions of the traps as they move): those are separate files, not written yet.  A new key goes in with the `FORMAT` of the layout in mind, and a file that cannot be written is reported, and does not stop the recording.  A `run.toml` that does not describe `run.mkv` (a queue) is left alone, and the description is `run.mkv.toml`.

**A recording is of the camera, unless a task asks for the screen** (`source='screen'`): `lib/qscreensource.py` takes a picture of the screen for each frame that it shows, only while the recorder listens.  Do not use `QVideoScreen.composite` for it: that changes `newFrame` for everybody, and the Uniformity tab would plot the markers.  The window gives the recorder its camera back when a recording ends.

**The Share tab** (`lib/qsharewidget.py`) has two `QWebScreen`s of QVideo, each with a `QWebSharePanel`, because their rules differ. Share the video starts the first; Remote control, which needs it, starts the second and shows its code in place of the first, while visitors go on watching. Both are off when the program starts, and the title of the tab has a dot while the video is shared, since the operator may be in another tab.

- `web` is for groups of visitors who watch on their own phones. It is view only and needs no pairing. It shows what the screen shows, with the traps: its source is a `QScreenSource`, limited to the rate that is sent, because a picture takes the time of the interface (about 9 ms at 1280 x 1024), and connected only while the video is shared.
- `tablet` is for one tablet that moves the traps: it is paired, which works only while the tab is in front, the operator allows it, and one tablet has control. Its source is the filter pipeline and not the screen: the page draws the traps itself, from the marks that `lib/traps/qtouchcontrol.py` sends, so that they keep up with the fingers when the video does not. `QTouchControl` moves the traps in short steps at a limited `speed` (a trap that jumps loses its particle), pushes one step to undo for each drag, and gives way to the mouse. It is allowed on plain http for now, with a warning. Turning Remote control off, or losing the camera, ends it and leaves the traps where they are.

**A lock is a guard for the mouse and the fingers.**  A locked trap or group is not dragged, scrolled or rotated by the mouse (`Gestures`), nor moved or removed from a tablet (`QTouchControl`), and nothing else: the Traps tab, the tasks and code still move it, and the lock of a group is not a lock of its members.  That is how it is meant (decided 2026-11-14); do not extend it without asking.

**Hardware decisions.**  The SLM is the second screen, always: it is hardware, and nothing needs to choose (with one screen it opens on the primary, `-s`).  There is no correction of the phase response of the SLM, because there is no way to calibrate it yet; add it when there is.

**The two flips in y cancel.**  The SLM window shows row 0 of a hologram at the bottom (pyqtgraph's default), and `Optics.phasors` has a minus sign in y.  They were set to suit the first instrument, and were reviewed on 2026-12-24 and kept: the traps are the same without both, drawing costs about 1 ms more, and no pixel is blurred.  To remove them, change the window, the preview and the sign together, turn `ys` of every saved calibration into `height - 1 - ys`, and change the sign of `Geometry.theta`, or vortices and ring traps reverse their handedness.  An instrument with an odd number of extra mirrors needs no change: `phis` of 180° minus the tilt mirrors x.

**The engine needs no Qt.**  `Optics`, `Geometry`, the backends, `reference`, `TrapSpec`, `structure` and `hottypes` import without any Qt binding or pyqtgraph, so a script or a notebook computes a hologram with no `QApplication`; `tests/test_engine.py` checks it in an interpreter that cannot import Qt. Keep it so: nothing of the engine imports `qtpy`, a trap class, or a package `__init__` that does. For that, `QHOT.lib`, `QHOT.lib.holograms` and `QHOT.lib.traps` import their Qt classes when they are asked for (`lib/lazy.py`): `from QHOT.lib.traps import QTrap` works as before, and a new class goes into the `names` of the package's `lazy(...)` call and its `TYPE_CHECKING` block.

**Hologram computation** (`lib/holograms/`):
- `qcgh.py` — calibration parameters (pixel pitch, wavelength, focal length, etc.) and the pipeline: `compute(pattern)`, `hologramReady`, `computeFailed`
- `optics.py` — the calibration as an immutable value (`Optics`); `Geometry` is all a trap is given
- `aberrations.py` — the phase that corrects a trap for the aberrations of the optics, the same function for the reference and all backends. A pixel is the momentum p of its light, and q is where the *ray* crosses the focal plane, not where the trap is: coma, astigmatism, field curvature and distortion therefore depend on z, and spherical aberration does not. `Optics.place` says which traps share a correction. Both switches (`exactlens`, `correct`) are off by default, and then the holograms must stay exactly as they were
- `reference.py` — the algorithm stated plainly; the standard for the backends
- `backends/` — compute holograms from a pattern. `_base.py` is the shared algorithm (`Backend`); `_numpy.py` (CPU, always available), `_numba.py` (CPU, compiled kernels in parallel), `_torch.py` (Apple GPU, CUDA or CPU) and `_cupy.py` (NVIDIA GPU; tested only with a NumPy stand-in until tried on CUDA) each supply a few array operations and are tested against `reference.py`. numba, torch and cupy are optional: `backends/__init__.py` imports them only when a name is asked for, and their tests skip when the library is absent. Import the classes from the package (`from QHOT.lib.holograms.backends import NumbaBackend`), not from the private modules. Choose with `-t`, `-j`, `-n`, `-u`; the automatic choice is torch, then numba, then NumPy, and never cupy.

## A product, not a library

QHOT is a finished program, and the framework in `qhot.py` is not for users to take apart. This is unlike QVideo and QInstrument, which are building blocks that are meant to be used alone and together. It follows that:

- **Contracts are enforced when the code is written, not when it runs.** A developer who breaks the contract of a component finds out from the tests, from the types, or from a `TypeError` at construction. Do not add run-time cross-checks, `requires` declarations or `if x is None` fallbacks for a part that the program always has.
- **No options for the sake of options.** A resource that the program always provides is a required argument, not `x: X | None = None`. `QTaskManager` takes its `overlay`, `cgh`, `dvr`, `save`, `image` and `screen`, all of them, and gives each task the ones that the task lacks.
- **Run-time checks are for what comes from outside:** files that a user may have edited (traps, queues, the configuration), and hardware that may or may not be present.
- **A save never destroys, and nothing but a bug leaves a slot.** Make the text of a file before opening it (`json.dumps`, then write), so that data that cannot be written leaves the old file alone. `QDocument` reports any failure of a save in the status bar; an exception that leaves a Qt slot ends the program under PyQt.
- **A task fails the queue when it cannot do what it was asked** (`LoadTraps` with no file, a recording that cannot start): an unattended run must not go on with the wrong traps. What can be known before it runs is checked while the user is there: `check` in the spec of a parameter refuses a value as it is entered, and `QTask.check()` is called when the user presses Play, with a dialog. A queue that runs never opens one.
- **So the tests must cross the seams.** `tests/test_task_contract.py` takes every registered task through the path of a user (menu, manager, parameter tree, queue file), and `tests/test_qhot.py` builds the real window. A new task or component that does not fit fails there.
- **`qhot.py` shows the wiring.** Components are written so that connecting them is one clear line; the window should not reach into them.

## Testing

- Framework: `pytest` with `pytest-cov`; test files use `unittest.TestCase`
- Tests live in `tests/` and mirror the `lib/` and `traps/` structure
- Qt widgets require a `QApplication` instance; tests use `QApplication.instance() or QApplication(sys.argv)`
- Qt signals are tested with `QtTest.QSignalSpy`
- The tests are headless by default: `tests/conftest.py` sets `QT_QPA_PLATFORM=offscreen` unless it is set, so a local run opens no windows (`QT_QPA_PLATFORM=cocoa python -m pytest` shows them). CI sets it too.
- CI: each push runs Lint, Types, the wheel and three test legs: Python 3.11 with PyQt5, 3.12 with PyQt6 and numba (the only leg that measures coverage and uploads it), and 3.14 with PyQt6; `experimental.yml` runs 3.11, 3.12 and 3.13 with PyQt6, 3.14 with PyQt5, and macOS with 3.12 and PyQt6, weekly and before a release (a push often waited longer for a Mac than its tests take). Coverage is configured only in `pyproject.toml` (a `.coveragerc` would shadow it, and did until 2026-12-20). The torch backend is tested only locally
- Coverage config in `pyproject.toml` under `[tool.coverage.*]`; CI measures it, and a leg fails below `fail_under` (95; the legs without torch and numba reach 96)
- Use `# pragma: no cover` for example/main blocks and GPU-only code paths
- `QVideo` (camera library) is a dependency from PyPI (`QVideo[dvr,stream]>=4.38.0`); its camera opener (`QVideo.lib.QCameraOpener`) is used here, not copied
- The help pages (`help/*.html`, shown in the Help tab) are a manual for users: they describe the program as it is, by what the user sees and does. When a control, a gesture, a menu or a shortcut changes, change its page; `tests/test_help.py` checks that every link leads to a page and every page is reachable from `index.html`
- Tests import Qt from `qtpy`, not from `pyqtgraph.Qt`; `tests/test_import_order.py` checks the order of imports and `tests/test_import_cycles.py` imports each package first, in an interpreter of its own, as a script would

## Style

- Prefer single quotes over double quotes for strings, including docstrings.
- Docstrings use NumPy style.
- Use split-string style for `__all__`: `__all__ = 'Foo Bar Baz'.split()`
- Keep all lines within 79 columns, including comments and docstrings. `ruff check .` (pyflakes, bugbear, the line length, single quotes, class attributes, quoted annotations, stale `noqa`, names that hide a builtin, parent imports and a few simplifications, configured in `pyproject.toml`) runs in CI as the `Lint` job: fix what it reports rather than silencing it.
- Layout of arguments, as in QVideo. In a definition, either everything fits on one line, or the parameters are aligned under the first, one to a line, with `self` or `cls` beside the first parameter or alone on the line of the name: `def phasors(self,` / `c,` / `positions) -> tuple:`. In a call, either everything fits on one line, or the arguments are aligned under the first, one to a line, or they hang, one to a line with a trailing comma and the closing parenthesis on a line of its own (good for a call with keywords, such as a table). Never several arguments on a line of a wrapped list. `tests/test_style.py` enforces it.
- A table is written `dict(name='x', type='int')` (ruff `C408` is not selected), a nested `with` stays nested (`SIM117`), and `__all__ = 'A B'.split()` stays (`SIM905`).  A signature that is wide on purpose is a keyword-only wiring (`QDocument`, `QTomlDocument`, `QTaskManager`) or a numba kernel (`_phasors`): ruff `PLR0913` is not selected.
- Logging uses f-strings, `logger.info(f'Using {name}')`, as QVideo, QInstrument and pylorenzmie do (lazy `%s` arguments save the formatting of a message that is not emitted, which does not matter here), and `logger.exception(...)` in an `except` block, so the traceback is kept.
- A class attribute that is shared is annotated `ClassVar`; a declarative table, such as a task's `parameters`, is a tuple (ruff `RUF012`).
- Annotations are never quoted: a module that needs a forward reference has `from __future__ import annotations` (ruff `UP037`). A `# noqa` says why, and ruff `RUF100` removes one that is stale. Run it with all the rules selected, or it will remove a `noqa` for a rule that it was not checking.
- Every public class, function, method and property has a NumPy-style docstring. Sphinx publishes only what has one, and `tests/test_docstrings.py` fails when one is missing (an override inherits the docstring of the method it overrides; Qt signals are documented with `#:` comments or in the class docstring).
- Put the physics in the docstring. Equations go in `.. math::` blocks or `:math:` roles, and a docstring that has a backslash is a raw string (`r'''`). Build the docs with `python -m sphinx -b html -E docs docs/_build/html`; the build should have no warnings.
- Name things in the physicist's words where they are physics (`psi`, `phasors`, `superpose`, `structuringField`, `amplitude`, `toSLM`) so that the code reads as the equation, and in plain engineering words where they are plumbing (`upload`, `cache`, `device`).

## Qt bindings

QHOT supports PyQt6 (production) and PyQt5, and both are tested.  It does not support PySide: it is a program for dedicated equipment, and QVideo, which is general-purpose, is where PySide support belongs (it is still settling there).  The package has no `pyside6` extra, and nothing tests it; QHOT is not written to break under PySide (`super().__setattr__` in subclasses of Qt classes, as QVideo does), but a leg for it comes back when QVideo's has settled.

## Imports

Import `qtpy` (or QVideo, which imports it first) before `pyqtgraph` in every module, script and example: `qtpy` honors `QT_API`, and `pyqtgraph` imported first chooses a binding of its own. `import QHOT` does not import `qtpy`. Any package can be the first one that a script imports, so `lib/traps/commands.py` imports `QTweezer` inside `AddTrapCommand`, where it makes one, and not at the top (`QHOT.traps` imports `QHOT.lib.traps`).

A module's imports come in blocks with a blank line between them, in this order: the standard library, the third-party libraries (`qtpy` first), QVideo, QHOT, and the siblings of a package (`from .QTrap import QTrap`) or of a test (`taskmanagers`).  A parent is never imported with dots: `from QHOT.lib.holograms.optics import Optics`, not `from ..optics import Optics` (ruff `TID252`).  `tests/test_import_order.py` checks the order of the blocks.  Use no formatter that sorts imports (isort): it puts `numpy` before `qtpy` and rewraps the lists that the layout of arguments aligns.

The task types of the program register themselves when `QHOT.tasks` is imported, and `QHOT.tasks` imports the generic machinery, so `QTask.registry()` imports it lazily: ask it for the types, and do not `import QHOT.tasks` for its side effect anywhere else.

Traps do not import the hologram pipeline: they are given a `Geometry`. `reference.py` and `backends/_base.py` import `QHOT.traps` lazily, inside the function that needs it, to register the trap classes without a cycle.

## Naming conventions

Names follow Qt for Qt and Python for the rest, as in QVideo:
- **`Q` means a Qt object**, as in QVideo: a class that is a `QObject` (a widget, a thread, a trap, a document) has a leading `Q`, and a class of pure Python has none (`Optics`, `Geometry`, `TrapSpec`, `Gestures`, `Backend`). Two groups are exempt on purpose: the concrete tasks (`Delay`, `AddTweezer`, ...), whose names are the task types that people write by hand in queue files, and the undo commands, which are `QUndoCommand`s and not `QObject`s. `tests/test_naming.py` checks the rule.
- **A module is named for its main class, in lowercase, with the `Q` if the class has one**, as in QVideo: `qtrap.py` holds `QTrap`, `optics.py` holds `Optics`, `addtweezer.py` holds `AddTweezer`, `chooser.py` holds the functions that choose. No file name has a capital letter, so a module is never the same name as its class (a package that re-exports `QTrap` does not hide `qtrap`), and the file of a class is found by lowercasing its name. `tests/test_naming.py` checks it.
- A family of implementations is a package of private modules, `_name.py`, whose package `__init__.py` exports the public classes: `backends/_numba.py` holds `NumbaBackend`, and you import it from `QHOT.lib.holograms.backends`. The underscore says "import from the package", and the class can have the name of its module's topic without shadowing it. A private module may still be imported by a test, to patch it.
- Use `camelCase` for everything a Qt class has, public or private: methods, properties and attributes (`toDict`, `fromDict`, `queueSize`, `self._isOpen`, `self._rotationAngle`). Qt calls its own `setEnabled`, so the class should read the same.
- Use `snake_case` for a pure-Python class (`Optics.from_settings`) and for module functions (`choose_cgh`, `build_parser`), as QVideo does. The names of a task's `parameters` are data that is saved in files, and keep their Python spelling (`selected_only`).
- When renaming, update both the source file and all corresponding test files, and list a new package in `pyproject.toml` (`tests/test_packaging.py` checks).

## Patching a module

A module's name is its class's, lowercased, so a package that re-exports `QFoo` from `qfoo.py` does not hide the module: `mock.patch('QHOT.lib.qfoo.some_name')` and `import QHOT.lib.qfoo as _mod` work. The packages `QHOT.lib`, `QHOT.lib.holograms` and `QHOT.lib.traps` import their Qt classes lazily (`lib/lazy.py`), so import the module that you patch before you patch it.

# Changelog

## [2.10.0] — 2026-12-27

### Added

- `python -m QHOT` starts the application, as `qhot` does.
- **Correction of aberrations**, in the CGH tab.  `correct` makes up for
  spherical aberration, coma, astigmatism, field curvature and distortion, each
  with a coefficient, by the operators of Gronert et al.  `exactlens` moves
  traps along z with the exact phase of a lens, which keeps traps far from the
  focal plane sharp.  Both are off by default, and holograms are then exactly
  what they were.

### Changed

- **Ring traps no longer hold up the hologram.**  A new ring, or a ring whose
  radius or charge changes, took about 3 s on an SLM of 1920 x 1080 pixels,
  and takes less than 0.1 s.  The charge of a ring is a whole number: a
  fraction, which the Traps tab never showed, is rounded.
- QHOT no longer needs SciPy.
- The camera options of the command line are those of QVideo, so a camera can
  be chosen by a part of its name: `qhot -c C920`.

### Fixed

- **A ring trap of large charge no longer leaves a blank disk in the middle of
  the hologram.**  The field there was too small for single precision and lost
  its phase, so that part of the light was not sent to the ring.

## [2.9.0] — 2026-12-24

### Added

- **A Share tab**, in place of File > Share Video.  *Share the video* shows the
  video to a group, as before.  The visitors now see the traps too;
  Edit > Toggle Overlay hides them.  The name of the tab has a dot while
  the video is shared.
- **Move the traps from a tablet.**  *Remote control*, in the Share tab, pairs a
  tablet with a QR code.  Once you allow it, a finger drags a trap or a group,
  several fingers drag several, and two fingers on one group turn it.  A double
  tap adds a trap or removes one.  Draw a box around traps to group them, and
  hold one to take it out.  The traps follow at a limited speed, and Undo
  works.  You can take control back at any time.  It needs QVideo 4.38.

## [2.8.0] — 2026-12-24

Before you update: the default position of the optical axis on the SLM (`xs`
and `ys` in the CGH tab) is now the center of the SLM, not its corner.  QHOT
keeps the calibration that it saved, so an instrument that is in use does not
change.  If yours has `xs` and `ys` at 0 because nobody set them, right-click
each and choose Default.  The same goes for the position of the axis in the
camera image (`xc` and `yc`), which is now the middle of the image and was
(320, 240) for every camera.

Ring traps are now much brighter beside other traps, because equal amplitudes
mean equal light.  In a saved pattern that has both, divide the amplitude of a
ring by about 5 for a radius of 10 pixels, 7 for 20 and 10 for 40 (with the
default calibration) to give it the light that it had.  A pattern of one ring
is not affected.

### Added

- **Optimized holograms.**  With `iterations` in the CGH tab, QHOT adjusts the
  weights and phases of the traps until each gets the light that its amplitude
  asks for: the weighted algorithm of Gerchberg and Saxton, for every kind of
  trap.  The light in the traps of a 20 by 20 array varies by about 40% without
  it, 4% after 10 iterations and 1% after 30.  The traps still follow the
  mouse.  It is 0, off, by default.
- The Traps tab shows the phases that the traps have in the optimized
  hologram, as they change.  The traps keep the phases that they were given.
- `Backend.hologram` takes `iterations`, and `reference.light` measures the
  light in each trap, for scripts.

### Fixed

- **Changing the spacing of an array, a letter or text keeps what was done to
  it**: its rotation, the amplitudes and phases of its traps, and the traps
  that were taken out.  The whole pattern is stretched, so the random
  displacements of an array (`fuzz`) change in proportion.

### Changed

- **The optical axis is at the center of the SLM by default**, for an SLM of
  any shape.  It was at the corner, so with a beam that is centered on the
  SLM a trap moved sideways when its `z` changed, and vortices and ring traps
  were centered on the corner.
- **The optical axis is in the middle of the camera image by default**,
  whatever the size of the image.  In the CGH tab, Default (right-click) gives
  the values that suit the SLM and the camera of the instrument.
- **Traps of equal amplitude get equal amounts of light, whatever their
  kind.**  A `QRingTrap` got a few percent of the light of a tweezer, and less
  the larger it was, because its Bessel profile was not normalized.
  `structuring_field` now normalizes the field of every kind of trap; those of
  tweezers and vortices are as before.
- `QTrapArray`, `QLetterArray` and `QTextArray` share a base class,
  `QTrapLattice`, for a group that makes its own traps, evenly spaced.  A
  `QLetterArray` is no longer a `QTrapArray`, so it has no `nx`, `ny`,
  `fuzz` or `mask`, which could turn it into something that was not a letter.
  Files of older versions load as before.

### Removed

- `QTrap.structureChanged`: a trap emits `changed` when its structure
  changes, as it did.
- `QTrapOverlay._addTrap`, which nothing called.

## [2.7.0] — 2026-12-23

Before you update: a file name without a full path is now in `~/data`, and
not in the folder where QHOT was started.  QHOT 2.6 cannot read what this
version saves if it has arrays, letters or text (trap files), or a
`StartRecording` or `Record` task (queues).

### Added

- **File > Share Video** shows the live video on phones and tablets: a group
  of visitors scans one QR code and watches in a browser.  It is view only,
  and ends when the window with the code is closed.
- **`StartRecording` and `Record` can record the screen**, with the traps as
  they move: `source = "screen"`.  The file beside the video says so.
  QHOT 2.6 cannot read a queue that has this setting.

### Changed

- **The camera flags `-b`, `-i`, `-m` and `-v` go away with QVideo 4.34**,
  which has no backends of their own for Basler, IDS, MATRIX VISION and Allied
  Vision cameras.  Use `-g`, which is for any GenICam camera.
- **A file name with no folder is in the data directory**, in every task, and
  not in the folder where QHOT was started.  A video with no extension is
  `.mkv`.
- **The file names of the recording tasks are checked before a queue runs**: a
  message says what is wrong when the name is entered or Play is pressed.

### Fixed

- **A video is played whole** when its frames have another size than those of
  the camera (QVideo 4.36.1), where a larger one was cropped.
- **The file beside a video has the right number of frames**, where the last
  ones were missing from the count.
- **The tasks `StartRecording` and `Record` work.**  They failed with "a
  recording is already running", because a frame that arrived while the
  recording started made the task start twice.  The Record button was not
  affected.
- **Undo works after traps are grouped or taken out of a group**, which are
  steps that can be undone now.  Undoing the addition of a trap that had been
  grouped deleted the whole group.
- **A saved array comes back as it was**: rotated, with the amplitudes and
  phases of its traps, and without a trap that was taken out.  Older files
  are read as before, but QHOT 2.6 cannot read the new ones that hold
  arrays, letters or text.
- **A trap file that cannot be read leaves the traps alone**, and what can be
  undone.
- **A recording does not write over a queue file of the same name.**  The
  file beside `run.mkv` is `run.mkv.toml` if `run.toml` is something else.
- **Recording from a queue does not log a warning for every feature of a
  GenICam camera**, and stopping a queue is not logged as a failure.
- **The status bar says why a queue failed**, and Play is disabled until Stop
  has gone back to the first task.
- **The program no longer ends** when a trap is cleared or undone while the
  mouse holds it, when a number with a comma is typed in the Traps tab
  (decimal commas are read where they are used), when a rotation is undone or
  redone after an array was reshaped, or when the window of the SLM changes
  size, which the status bar reports.
- **Adding a trap from the menu can be undone**, as the manual says.
- **In the Traps tab, the numbers of an array are under their own names**, and
  not under the headings A and ϕ.
- **A command-line flag that does not exist is an error**, and not ignored.
- **Save As adds the extension** to a name that has none, and the file names of
  tasks can begin with `~`.
- **The manual says what `focallength` is**: the focal length of the objective,
  not of the tube lens.  Holograms are as before.
- **`QHOT[pyqt5]` no longer installs PyQt5 5.15.12**, which crashes when the
  program starts.

## [2.6.0] — 2026-12-20

The program is organized as QVideo is: a module is named for its class, `Q`
means a Qt object, and the hologram engine does not need Qt.  Two changes
can break a script that reaches into QHOT; the classes that a program
imports from the packages are not among them.

### Changed

- **Breaking: `CGH` is `QCGH`**, and its module is
  `QHOT.lib.holograms.qcgh`.  The class is a `QObject`, and `Q` means a Qt
  object in QHOT as in QVideo.  The tasks keep their names, which are data
  in queue files, and `tests/test_naming.py` checks the rule.

- **Breaking: modules are named for their class, in lowercase.**
  `QHOT.lib.traps.QTrap` is `QHOT.lib.traps.qtrap`, `QHOT.traps.QTweezer` is
  `QHOT.traps.qtweezer`, `QHOT.tasks.AddTweezer` is `QHOT.tasks.addtweezer`,
  and so on for the 42 modules that had a capital letter, as in QVideo.  The
  classes keep their names, and `from QHOT.lib.traps import QTrap` and
  `from QHOT.traps import QTweezer` are unchanged; only a script that
  imports a module by its path needs the new name.  A module is no longer
  the same name as its class, which ends the `mock.patch` workaround.

- **The hologram engine needs no Qt.**  `Optics`, `Geometry`, the backends,
  `reference` and `TrapSpec` import and run without a Qt binding, so a script
  or a notebook can compute a hologram without a `QApplication`.  The
  structuring field of each kind of trap is a function in
  `QHOT.lib.traps.structure`, and `QTrap.structuringField` calls it (the
  overrides of `QVortex` and `QRingTrap` are gone; a new kind of trap with
  a structure adds its function there).  `QHOT.lib`, `QHOT.lib.holograms`
  and `QHOT.lib.traps` import their Qt classes when they are asked for.
  `tests/test_engine.py` computes a hologram in an interpreter that cannot
  import Qt.

- **QHOT requires `QVideo>=4.32.0`**, which reorganized its modules.  QHOT
  imports `QVideoScreen` from `QVideo.screens` and `save_image` from
  `QVideo.lib.imagefile`, names the module `QVideo.dvr.qdvrwidget` in
  `QHOT.ui`, and uses the lowercase module paths in the documentation.  The
  tests pass with `DeprecationWarning` as an error.  (QHOT 2.5.0 does not
  start with QVideo 4.32.0: its `QHOT.ui` names a module that moved.)

- **The layout is written down, and the READMEs are true.**  `lib/` is the
  framework and `traps/` and `tasks/` are families of implementations, as
  `cameras/` and `filters/` are in QVideo (`CLAUDE.md`); `traps/README` and
  `tasks/README` said `QFab` and named methods that no longer exist, and now
  say how to write a trap and a task.

- **Tests run on the `offscreen` platform** unless `QT_QPA_PLATFORM` says
  otherwise (`tests/conftest.py`), so a local run opens no windows.

- **Fewer jobs in the CI.**  A push runs four test legs (Python 3.11 with
  PyQt5, 3.12 with PyQt6 and numba, 3.14 with PyQt6, macOS 3.12) and a newer
  push cancels the run of an older one; the other combinations run weekly
  (`experimental.yml`).  Only the numba leg measures coverage.

### Fixed

- **The coverage gate was not in force.**  A stale `.coveragerc` shadowed
  `[tool.coverage]` in `pyproject.toml`, so that `fail_under` was 0 and
  `qhot.py` and `tasks/` were not measured.  It is removed, and the gate of
  95 % is real (96.4 % now).

## [2.5.1] — 2026-12-20

### Changed

- QHOT requires `QVideo>=4.32.0`, which reorganized its modules.  QHOT now
  imports `QVideoScreen` from `QVideo.screens` and `save_image` from
  `QVideo.lib.imagefile`, names the module `QVideo.dvr.qdvrwidget` in
  `QHOT.ui`, and uses the lowercase module paths in the documentation.  The
  tests pass with `DeprecationWarning` as an error.

## [2.5.0] — 2026-11-23

An aid for adjusting the illumination.

### Added
- **A Uniformity tab** shows the mean intensity of the video along x and
  along y, one plot above the other, for every frame that the screen shows.
  Flat lines are uniform illumination, and a slope, a dip or a peak shows
  where it is not.  A gray camera has one trace in each plot and a color
  camera has three, red, green and blue, so that a color cast shows.  The
  plots are QVideo's `QUniformityWidget`, which is connected to the screen
  as `QHOTWindow.uniformity`.  The Help tab has a page for it, and the
  architecture page of the documentation describes it.

### Changed
- **QVideo 4.30.0 or later is required**, for the red, green and blue traces
  of `QUniformityWidget`.

## [2.4.0] — 2026-11-14

A review of the whole program, from the checks that run on it to what the
mouse does.  A video is named for its time and has a file beside it that
says how it was made, a lost camera stops the queue, a marked trap is easy
to tell from one that is being dragged, the window opens at the size of the
video on a laptop, and the program is checked on more platforms.

### Added
- **A file beside each video says how it was made** (`QSidecar`):
  `video_<time>.toml` has the settings of the camera (as the tree shows them,
  after `flush()`), its class, name and model, the calibration of the
  hologram and its backend, the traps at the start, the versions of QHOT and
  QVideo, when the recording began and ended, how long it was, how many
  frames were written, and why the recorder stopped if it stopped itself.
  It is written when the recording starts, so a recording that is cut short
  has one.  Per-frame data (the times of the frames, the positions of the
  traps as they move) is not in it.
- **A lost camera, or a recording that stops by itself, stops the queue** and
  says why in the status bar.  A queue that ran unattended carried on without
  the camera (no frame came to step it, so it hung) or without the recording.
  `QTaskManager.fail(reason)` does it; the window connects
  `QVideoSource.lost` and `QDVRWidget.stopped` to it.

### Changed
- **A video is named for the time, in `data`.**  The recorder offered
  `~/default.mkv`, so a second recording asked to replace the first, and
  `Record` or `StartRecording` with no file name failed the second time (an
  existing file is an error, by design).  QHOT now puts
  `video_<date>_<time>.mkv` in the recorder, and another when a recording to
  that name is over.  A name that the user chose, or that a task was given, is
  left alone, and a task that names the file now shows the name in the
  recorder.
- **A marked trap is blue, and stays blue.**  It was violet, which looks like
  the pink of a trap that is being dragged, and it turned green after a drag,
  a rotation, a rubber band around it or the removal of another trap while it
  was still marked, so `selected_only` moved a trap that looked unmarked.
- **The window is sized by Qt and QVideo, as QCamcorder's is.**  It opens at
  the size of the video on a display of any height (its size hint added the
  height of the menu bar and the status bar, measured before the layout had
  run, so on a display less than about 1050 pixels tall the window shrank to
  a fraction of the video: 854 by 430 for a 640 by 480 camera on 1440 by 875).
  A resize by the user is left alone and the video is shown whole, with bars
  where the screen is not its shape; the window no longer takes the height of
  the image after the user has resized it.  Settings that were saved with a
  small window are still restored: clear the saved `geometry`.
- **Breaking a group follows one rule:** a trap is at the top level or in a
  group, and a group holds two traps or more.  A group left with one trap
  dissolves, whether the trap or its subgroup was taken out, and the trap
  that is left takes its place.  The Traps tab is told about the top-level
  item that changed, however deep the change was.
- **What leaves a locked group is shown as it is** (a trap that is left is not
  locked); it was shown as locked and could be dragged.  The help page and the
  docstring now say what a lock is: a guard for the mouse, which the Traps tab
  and the tasks do not respect, and the lock of a group is not a lock of its
  members.
- QHOT requires `QVideo>=4.28.0` (`QVideoSource.lost` and `save_image`, both
  4.18, and `QVideoScreen.example`, 4.28).

### Fixed
- **Save Image saves the pixels of the image, not the screen's rendering of
  them.**  The file had the size of the screen widget, so it changed with the
  window, and a camera of more than 8 bits lost its depth.  It is written by
  QVideo's `save_image`: the size of the image, and 16 bits for a gray
  `uint16` image (between the levels on the screen).
- **Marks are cleared when they are no longer true.**  `clearTraps()` (and
  so the `ClearTraps` task and opening a trap file), and grouping or breaking
  a group, left traps in `markedGroups` that were gone or were inside a group,
  so a task that moved the marked groups moved traps that were not on the
  overlay, or a trap on its own and not its group.
- `python lib/QHOTScreen.py` ended at startup: `lib/types.py` shadowed the
  standard library's `types` (it is `lib/hottypes.py` now).
- The test suite crashed at random in one job, because a test let the tasks
  of its list items be collected.

### Removed
- **PySide6 is not supported**, and the `pyside6` extra is gone.  QHOT is a
  program for dedicated equipment (PyQt6 in production, PyQt5 tested); PySide
  support belongs to QVideo, which is general-purpose, until it settles
  there.
- For a program, not a library, what nothing used: `QTrapOverlay.trapsIn`,
  `clearMarked`, `marked` and its `parent` and `descriptions` arguments, the
  standalone mouse events of the overlay and its `example`, and `CGH.rc`.  The
  `devel/` directory of diagnostic scripts for FLIR cameras (the problem that
  `QRemoteCamera` solved) is in the history.

### Development
- **The overlay is split.**  `QTrapOverlay` keeps the traps (from 1,116 lines
  to 520); what the mouse does is `Gestures` (`lib/traps/gestures.py`, owned
  by the overlay as `overlay.gestures`), and grouping and breaking are
  `lib/traps/grouping.py`.  The overlay is the model: `addTrap` and
  `removeTrap` take traps, and the undoable add at a position is
  `addTweezer(x, y)`.  The spots are made from the Qt hierarchy by one
  `refresh()`, where the overlay kept a list, an index in each trap and
  connections in step by hand (adding a 20 by 20 array takes 4 ms, not 44).
  `Move` is `MoveTraps` for the marked groups.
- **Checks.**  Pyright checks the whole program, as a job that blocks the
  workflow; ruff selects 25 rules where it selected 7; the tests run on
  Python 3.11 to 3.14, PyQt5 and PyQt6, and macOS, with a coverage floor of
  95%.  The imports of a module are in blocks, in an order that a test
  checks.  A pre-commit configuration runs ruff and the style tests.
- **The mouse is tested on the real screen** (`TestTheMouseOnTheScreen`): Qt
  mouse and wheel events go through the window, the overlay, the traps and
  the hologram on the SLM, for every gesture; breaking the mapping, a binding
  or the forwarding fails them.  A random test breaks traps of random
  structures.
- The actions of the workflows are current and Dependabot watches them.
  `CLAUDE.md` records the decisions: the hierarchy and `refresh()`, the rule
  for groups, what a lock is, the size of the window, the SLM, no PySide.

## [2.3.0] — 2026-11-06

Edits in the Traps tab can be undone, the command line has `--version` and
`--log-level`, and the fixes of a review of the whole program.

### Added
- **Edits in the Traps tab can be undone** (Edit, Undo; Ctrl-Z), a group
  and a reshaped array included: undoing a change of `nx` or `ny` gives
  the mask of the array back.  The panel no longer changes the traps by
  itself: it announces the edit (`QTrapWidget.edited`), and
  `QTrapOverlay.editTrap` makes it as a `PropertyCommand`.
- **`QTrapArray` takes a `seed` for the displacements of `fuzz`**, so that
  an array can be made again with the same displacements.  Without one a
  seed is drawn when the array first has any, kept and saved with the
  array: a saved and loaded array, one that was reshaped and reshaped back,
  and one whose edit is undone have the displacements that they had.  A
  position of the grid keeps its displacement when the mask changes, and
  the pattern keeps its shape as `fuzz` changes.  Before, every population
  drew new numbers.
- **`qhot --log-level LEVEL`** (`DEBUG`, `INFO`, `WARNING`, `ERROR`,
  `CRITICAL`, in either case) shows the log messages of QHOT and QVideo at
  that level and above, on the standard error stream.  The level is set on
  the two packages and not on the root logger, so that `DEBUG` does not turn
  on every library.  The option is QVideo's (`--log-level` of
  `camera_parser`, new in 4.17.0), and QHOT now requires `QVideo>=4.17.0`.
- **`qhot --version`** prints the versions of QHOT and QVideo and ends the
  program.  Before, the option was ignored, like any that the parser does
  not know, and the window opened.
- **The marker of a trap grows with its height above the focal plane**,
  as the hologram of a sphere does: it is twice as large 100 pixels from the
  plane, in either direction (`QTrapOverlay.ZSCALE`).  The markers followed
  the x and y of a trap and ignored its z.  The help page on traps says so.

### Fixed
- **Leaving a field of the Traps tab without editing it rounded the value
  of the trap** to the digits that the field shows (12.3456 became 12.35
  when the Tab key passed through the field).
- **The calibration tree takes its defaults from `Optics`**, as the
  calibration does.  The tree had a table of its own, which had drifted: it
  restored `xs` and `ys` to 256 phixels (right-click, Default), where the
  calibration starts at 0.
- **The calibration cannot be set to zero or less where it divides:** the
  wavelength, the index of the medium, the magnification, the focal length,
  the pixel pitches and the scale have a positive lower limit in the tree.
  Before, a zero typed there made every hologram fail with a division by
  zero.
- **Save Image As and Save Hologram As with a name that has no extension**
  write a PNG.  Qt chooses the format from the extension, so the save failed
  with "could not write" and the name that was typed.
- **A file that cannot be written whole leaves the old file as it was.**
  Saving traps, a queue or the configuration emptied the file before it
  wrote, so a full disk or a stopped program left half a file (or none) in
  place of a good one.  `QSaveFile` now writes beside the file and replaces
  it in one step.
- **A configuration file that has been edited into a value that the
  calibration refuses** (`wavelength = "abc"`) is reported in the log and
  the defaults are used, as for a file that is not TOML.  The error left
  `restoreSettings` and ended the program at start-up.
- **A camera whose controls cannot be made ends QHOT with a message.**  A
  camera that opened but gave the controls trouble (a feature that it
  reports and will not read, say) ended the program with a traceback; the
  SLM, the hologram engine and the camera itself had a line, `Error: ...`,
  and a status of 1.  All four do now, and are tested through the program.
- **A window closes when the file system will not take its configuration.**
  `saveSettings` raised, from `closeEvent`, when the configuration could
  not be written (a full disk, a file system that is read-only), so that
  the SLM window stayed open and the thread of the CGH kept running.  The
  failure is logged, with its traceback, and shown in the status bar.
- **The fields of the Traps tab no longer clip the digits.**  A field was as
  wide as the text of a value and no wider, so that the frame and the margin
  of the line edit took the left digit of a value of four digits, such as an
  `x` of 1120 pixels on a camera of 1280.  The width is now that of the text
  with what the style puts around it.
- **Editing x, y or z of a group in the Traps tab moves the whole group.**
  It changed only the center of the group and left its members where they
  were, until the group was reshaped and they jumped to the new center.
- **The rows of the members of a group follow the group** when it is
  dragged or moved.  They kept showing the old positions, so
  setting a trap and then resetting it put the trap where it would have
  been had the group never moved.
- **A `QTextArray` is saved and loaded once, with its text.**  It saved
  its letters as members and not its text, so loading it made the letters
  again beside the saved ones: 31 traps came back as 73, and the text was
  always `NYU`.  A `QLetterArray` also saves its character now.
- **A `Repeat` that has no `BeginRepeat` fails the queue** when it is to
  repeat, where it logged a warning and went on, so that the block ran
  once and not `n` times.  A `Repeat` of one pass does not look for one.

### Changed
- QHOT needs QVideo 4.17.0 (`QVideo[dvr]>=4.17.0`), which provides
  `--log-level` and `--version` for its own programs.
- **Images are saved only in formats that keep every pixel: PNG and TIFF.**
  Save Image As and Save Hologram As no longer offer JPEG, and a name that
  ends in anything else (`.jpg`, or no extension through `QSaveFile.image`
  and the `Snapshot` task) is refused with a message, where the file would
  have been written lossy.
- The quantizer is described as it is: the phase in levels of π/128 with
  the fraction dropped (`trunc`), not the floor.  The two differ only for
  the phases within one level of −π.
- The documentation of `QSLM.setData`
  says why a hologram of the wrong shape raises.
- **The video screen of the window is `QHOT.videoScreen`, not `QHOT.screen`.**
  A widget called `screen` hid `QWidget.screen()`, which the window, being a
  widget, has.  A script that reaches into the window, as
  `window.screen.overlay`, must say `window.videoScreen.overlay`.  A test
  checks that no attribute of the window hides a method of Qt.
- Rotating a group is a change of the group, like moving it: the positions
  change silently and the group emits `changed` once, where every trap of
  it emitted its own.  Rotating 900 traps takes 14 ms, not 60 ms.
- The tasks take keywords only, as `QTask` does.  `StartRecording` took
  positional arguments and ignored them; the others raised a `TypeError`
  from the base class.  `MoveTraps` makes its duration in one place.
- **`QHOTScreen.rendered` is gone.**  It was the `newFrame` of
  `QVideoScreen` without its arguments, and the window now connects
  `screen.newFrame` to the task manager, whose `step()` takes none.

### Documented
- README: the screenshot is the real window on a frame of simulated
  holograms, made by `devel/screenshot.py`, with traps at several heights.
  It shows the Video tab, with the controls of the fake camera of
  viva-genicam.
- README: QHOT has been demonstrated to work correctly on hardware, with a
  Holoeye Pluto SLM on the secondary display of an Ubuntu system with an
  NVIDIA graphics card.

## [2.2.0] — 2026-11-03

### Changed
- QHOT needs QVideo 4.13.0 (`QVideo[dvr]>=4.13.0`).  The camera opener is
  `QVideo.lib.QCameraOpener`, which that release provides; QHOT's copy,
  `QHOT.lib.QCameraOpener`, is gone.  QVideo 4.13.0 also opens the
  Harvesters backends in a process of their own, which QHOT relies on in
  place of the thread-switch stopgap that it removed.
- **`LoadTraps` fails, and with it the queue, if it has no file name or the
  file cannot be read**, where it logged an error and went on with the
  wrong traps.  This is the policy of the recording tasks.
- **A double-click on the preview of the hologram (SLM tab) shows the
  whole hologram again** after it was zoomed or panned.
- The help pages (Help tab) describe the program as it is: the recorder
  and its playback, the camera panel, the display filters, the traps and
  their gestures (including marking), the Tasks tab, the calibration, the
  menus and the keyboard shortcuts.  `tests/test_help.py` checks that every
  link leads to a page.
- The tests import Qt from `qtpy`, not from `pyqtgraph.Qt`, and a test
  checks that `qtpy` (or QVideo) comes before `pyqtgraph` in every file, so
  that `QT_API` selects the Qt binding.
- American spelling throughout the code and documentation (serialize,
  synchronize, initialize, normalize).
- QHOT no longer shortens the thread-switch interval of Python when a
  GenICam camera is opened (`SWITCH_INTERVAL`, added in 2.1.1).  Use the
  Viva backend (`qhot -g`), which holds no interpreter lock, or a camera
  that uses Harvesters, which QVideo (after 4.12.0) opens in a process of
  its own on macOS and Linux (`qhot -f`; the `-r` flag is gone).  With a
  Flir the event loop waits a median of 4.6 ms and 9.9 holograms a second
  are made in a process of its own, and 4.9 ms and 9.8 with Viva; a Flir
  read by Harvesters inside the program, at Python's own interval, waits
  23.5 ms and makes 5.2 holograms a second.  This needs that QVideo: with
  4.12.0, `qhot -f` lags.

### Fixed
- The window resized itself thousands of times a second, and the interface
  did nothing else, when the frame of the camera made the window, with its
  title bar, taller than the display: macOS shrank the window and QHOT
  asked for the height again.  The height now allows for the title bar.
- **Undoing the removal of a group brought back an empty group.**
  Removing a group detached its traps from it, so Ctrl+Z restored a group
  with nothing in it, and the traps were lost.
- **`Move` and `MoveTraps` moved the traps of a group one by one** and left
  the center of the group where it was.  An array makes its traps again
  around its center when it is saved and loaded, so a moved array went
  back to where it had been.  The tasks move a group as a whole
  (`QTrapOverlay.markedGroups`).
- **`Repeat` repeated the old version of a task that the user had changed**
  in its block, and kept a copy of the block, which a queue saved after a
  run then held.  The block is looked for each time; nested blocks still
  work, to any depth.
- **A task that called `finish()` or `abort()` in a hook went on**: with a
  duration it completed twice, and `finish()` in `initialize()` was
  followed by `process()`.
- **A failed save no longer destroys the file** that was there: the text of
  a JSON or TOML file is made before the file is opened, and a save that
  fails for any reason is reported in the status bar and not raised out of
  the slot, which ends the program under PyQt.
- **A configuration file that is not TOML, or has no `settings`, kept QHOT
  from starting**; it is reported and the defaults are used.  The first
  launch, which has none, is no longer a warning.
- **A locked trap array stays locked** when it is saved (and so does a
  `QLetterArray`).
- **A trap that the Tasks > Add Trap menu adds is on the optical axis as
  it is calibrated**, and not at the place that the axis had when QHOT
  started.
- **A script that began with `from QHOT.traps import ...` failed** with an
  import cycle with `QHOT.lib.traps`.
- **The window of the SLM on the primary screen has a fixed size**, as its
  documentation said.  The shape of a hologram is the shape of that
  window, and a window that could be resized made every later hologram
  fail to match.
- **Dragging a task in the queue raised on PyQt5** (`event.position()` is
  Qt6 only).
- If the SLM or the hologram engine cannot be made while the camera opens,
  QHOT stops the camera thread and ends with the message.

## [2.1.2] — 2026-10-31

A fix for `qhot -h`, which crashed.

### Fixed
- `qhot -h` aborted the program, and a bad value such as `qhot -c abc`
  crashed it.  The command line was read after the camera thread had
  started, and argparse ends the program by raising `SystemExit`, which Qt
  turns into an abort while a thread is running.  The command line is now
  read first, so `-h` prints the options of the camera and of the hologram
  backends and ends, and a bad value ends with a message.

## [2.1.1] — 2026-10-30

A fix for the lag of the traps with a GenICam camera such as the Flir.

### Fixed
- The traps responded slowly with a GenICam camera such as the Flir: 3.4
  holograms a second and a median wait of 28 ms for the interface, against
  9.8 and 5 ms with an OpenCV camera.  The `genicam` binding that reads
  these cameras holds the interpreter while it waits for a frame, so every
  small step of the interface waits for a whole 5 ms turn.  When a GenICam
  camera is opened, the threads now take turns every 0.5 ms
  (`SWITCH_INTERVAL`): with a Flir the holograms are made 9.7 times a second
  and the interface waits 6 ms.  Other cameras keep Python's interval.  This
  is a stopgap until QVideo reads GenICam cameras without holding the
  interpreter (genicam/harvesters issue 508).

## [2.1.0] — 2026-10-30

What matters if you use QHOT:

* **A task queue is a TOML file**, which you can write by hand, with
  comments (see "Writing a task queue" in the documentation).  Queue files
  that 2.0.0 saved as JSON are not read.  The traps are still JSON.
* **Save Hologram works.**  It wrote nothing before, and the error appeared
  only in the terminal.  Files saved in the same second no longer replace
  each other, and a file that cannot be read or written is reported in the
  status bar with the reason.
* **The image has no bars at any window size**: the panels of controls
  scroll.
* **The API that Qt classes have is `camelCase`**, as in QVideo (see the
  breaking changes below), and the task manager gives each task the
  resources that it works with.

### Breaking
- Public methods and properties of Qt classes are `camelCase`, as in QVideo
  and as Qt names its own: `to_dict`, `from_dict`, `to_list`, `from_list`,
  `active_raw`, `queue_size` and `wait_for_camera` are now `toDict`,
  `fromDict`, `toList`, `fromList`, `activeRaw`, `queueSize` and
  `waitForCamera`.  The files that QHOT saves are unchanged.
- `QTaskManager` takes the resources that tasks work with, all of them
  required: `overlay`, `cgh`, `dvr`, `save` and `image` (the live video
  image).  QHOT is a program that has them all, and not a library that
  may lack any.  The manager gives each task that it takes the ones that
  the task lacks.  It no longer takes the screen: its clock is the public
  slot `step()`, and the window connects `screen.rendered` to it.
- A task queue is a TOML file (`queue_<time>.toml`), which a person can write
  by hand, with comments, and not a JSON file: each task is a `[[tasks]]`
  table with its `type` and parameters (see "Writing a task queue" in the
  documentation).  Queue files that 2.0.0 saved as JSON are not read; the
  traps are still JSON.
- `QueueMenu` no longer has `overlay`, `cgh` and `dvr`: it needs only the
  manager.
- A task no longer takes `overlay`, `cgh`, `dvr`, `save` or `image` when it
  is made: it has them when the manager takes it, and not before.
  `QHOT` takes its `slm` and `cgh`, both required, as `main()` gives them,
  and `startRecording` no longer checks for a missing recorder.
- The `parameters` of a task, and the tables of a trap overlay, are
  immutable (a tuple) or annotated `ClassVar`.

### Changed
- The overlay of traps says when its pattern changes: `QTrapOverlay.patternChanged`
  is emitted when a trap or a group changes, or traps are added or removed
  (tests check that it is, for every operation, whenever `pattern()` differs).
  A subgroup reports its changes through the group above it, so a change
  at any depth reaches the top, and a change of structure (`structureChanged`,
  now declared by every trap) is also `changed`.
- `CGH.follow(source)` keeps the hologram of a source of patterns up to date:
  it requests one when the pattern or the calibration changed, no more often
  than `CGH.INTERVAL` (15 ms), while the pipeline runs.  The window no longer
  watches every trap, nor owns the timer (`QHOT.COMPUTE_INTERVAL` is
  `CGH.INTERVAL`): it connects the overlay to the CGH.
- `QTaskManager.enqueue(tasks)` adds what the user has chosen, and pauses a
  manager that was idle so that it can be looked at before it runs.  The
  Queue menu and `load()` use it: the window used to repeat that rule for
  opening a queue file, in a slightly different form.  `toList()` is the
  queue that `load()` reads, as the overlay's is for traps.
- The panels of controls scroll (each tab of `QHOT.ui` is a scroll area), so
  they no longer set a minimum height for the window, and the image has no
  bars at any size of the window: the smallest window went from 646 x 651
  to 461 x 282 pixels.  The code that kept the window tall enough for the
  panels is gone.
- The files of the File menu are objects of their own: `QDocument` for the
  traps and the queue, `QImageFile` for the image and the hologram.  The
  window makes them and connects the ten actions to them in `_setupFiles()`
  (the connections are no longer in `QHOT.ui`), and its ten wrapper methods
  and the file names that it kept are gone.  `QSaveFile` only names and
  writes files, with `toJson()` and `fromJson()`; its methods for traps,
  queues and Save As are gone.
- A queue that is written by hand is checked as it is opened, and QHOT says
  what is wrong, such as `unknown task type: 'Dely'`, a misspelled parameter,
  a table with no `type`, or the line where the TOML is at fault.  Nothing of
  the queue is taken if any of it is wrong.
- A file that cannot be read or written is reported in the status bar, with
  the reason, and logged, and the program goes on.  An error in a menu action
  used to appear only in the terminal.
- `Snapshot` no longer needs an `image`: it saves the live image that the
  manager provides.  It was offered in the Queue menu although it could not
  be queued.
- Failures of a task or of the hologram computation are logged with their
  traceback.
- `QTrapOverlay.undoStack` is public, and `Repeat` uses
  `QTaskManager.scheduled`, so neither reaches into private attributes.
- `ruff` also enforces single quotes, class attributes, quoted annotations
  and stale `noqa` comments.

### Fixed
- Two files saved in the same second, such as the frames of a `Snapshot` in a
  `Repeat`, had the same name, and the later replaced the earlier.  A name
  that is taken now has a counter.
- Save Hologram and Save Hologram As wrote nothing: the conversion of the
  hologram to an image failed, and the error appeared nowhere but in the
  terminal.  An array of 8-bit pixels is now written as it is, and a file
  that cannot be written is an `OSError`.  Tests save through every item of
  the File menu and read the files back.
- A task that was queued from the Queue menu was not given the file helper,
  so `SaveTraps` had nothing to save with.  The manager now gives every
  task that it takes (`register`, `load` and `inject`) the resources that
  the task lacks, in one place, and a resource that a task was given
  explicitly is its own.
- A `CGH` that was running when the program ended without an event loop
  (a script or notebook that did not call `stop()`) could abort the
  process while Python shut down, in about one run in fifty.  The thread
  of a pipeline is now stopped when the pipeline is dropped or the
  interpreter exits.

## [2.0.0] — 2026-10-29

**Every wheel published from 1.4.2 to 1.5.0 is missing most of the package**
(`lib`, `traps` and `tasks`), so `pip install QHOT` gave a program that
could not be imported.  2.0.0 is the first release that installs and runs
from PyPI; do not use 1.4.2 to 1.5.0.

This release changes the hologram pipeline and the names of modules.
`TorchCGH`, `cupyCGH` and `QTrapSync` are removed, `CGH.compute` takes a
pattern, and QHOT needs QVideo 4.11 or later and Python 3.11 or later.
The CuPy backend is experimental: it has not yet been run on a CUDA machine.

### Added
- `reference.hologram(pattern, optics)` (`lib/holograms/reference.py`):
  the algorithm of linear superposition stated as plainly as possible,
  in double precision, with no caching.  A trap's field is its complex
  amplitude times its displacement `D(r)` times its structuring field;
  a group's structuring field is the superposition of its members',
  recursively.  It is the standard that the engines are tested against.
- `Optics` and `Geometry` (`lib/holograms/optics.py`): the calibration as
  an immutable value, with the map to the SLM plane (`toSLM`) and the
  phasors that move a focus (`phasors`); `Geometry` (the angle and radial wavenumber of the
  SLM plane) is all that a trap is given to make its structure.
- `TrapSpec` (`lib/traps/trapspec.py`) and `QTrap.spec()`: a snapshot of a
  trap, or of a group with all its members, as a plain, hashable value.
- Plain groups and composites.  A plain group is a way to handle traps
  together: a member has the same amplitude in it as alone, so that its
  traps mix with others on an equal footing, and the group has no
  amplitude or phase of its own.  Its trap panel no longer offers them and
  its saved form no longer contains them (older files still load).  A
  composite, a group that is used as a single trap, has an amplitude and a
  phase of its own, to mix it with other traps: a class of composites sets
  `composite = True`.  No class does yet, and the old engine does not apply
  a composite's weight; the reference does.
- Backends that compute holograms from a pattern (`Backend`,
  `NumpyBackend`, `TorchBackend`, in `lib/holograms/backends/`), tested against the
  reference.  The fields of plain tweezers are summed as one matrix
  product of phasors; traps with the same structure are summed first and
  the structure applied once; groups are flattened by their amplitudes.
  Nothing is cached between holograms but the structuring fields, kept by
  value (kind of trap and parameters), so nothing can go stale.
  `TorchBackend` computes everything on the device, quantization included,
  and works on Apple GPUs (MPS), CUDA and the CPU.
- `NumbaBackend` (`-j`): CPU backend with compiled, parallel kernels that
  add a few traps to the field and take the phase in one pass over memory
  each; the matrix product of many traps is left to BLAS.  About four times
  faster than NumPy at 1920x1080 and as accurate.  `pip install
  "QHOT[numba]"`.
- `CupyBackend` (`-u`): the same computation on an NVIDIA GPU with CuPy.
  It has been tested against the reference only with a NumPy stand-in for
  CuPy, which checks its logic but not CUDA, and so is never chosen
  automatically.
- `QTrapOverlay.pattern()`: a snapshot of the traps as a tuple of specs,
  safe to hand to another thread.  `TrapSpec.components()` yields the
  traps of a spec with their complex amplitudes, and `Optics.toSLM`
  accepts an array of positions.
- `QTrap.structuringField(geometry, **params)`: a trap makes its own
  structuring field from the geometry and its parameters
  (`structureParams`), as a function of values.  `QVortex` and
  `QRingTrap` define it; their `structure(cgh)` now defers to it.

- A splash screen (`lib/splash.py`): the fringes of a particle's hologram,
  the name and the version, and a message that says what is happening.
  Copied and adapted from QVideo, where it is private.
- `QCameraOpener` (`lib/QCameraOpener.py`): opens the camera in a thread, so
  that a slow camera does not freeze the splash screen.  The SLM and the
  hologram engine are made while the camera opens, so a slow camera costs
  less of the start-up time.  If no camera opens, the program says why and
  exits.

### Changed
- **The hologram pipeline is rebuilt.**  `CGH` now holds the calibration
  and runs the compute thread itself; the computing is done by a
  `Backend`.  `CGH.compute(pattern)` returns at once and takes the
  pattern of an overlay (`QTrapOverlay.pattern()`); the hologram arrives
  as `hologramReady`, or the reason there is none as `computeFailed`.
  One hologram is computed at a time and only the newest waiting request
  is kept.  The pattern and the calibration (`CGH.optics`) are plain
  values captured at the request, so the thread that computes never reads
  anything that the interface edits: there are no locks, no replicas of
  the traps and no caches to invalidate.  A hologram is computed from
  scratch each time, which the matrix-product backends do faster than the
  old engine summed its caches.
- Holograms are requested by a timer of their own
  (`QHOT.COMPUTE_INTERVAL`, 15 ms), not by the video.  A trap now takes
  effect at once however slowly the camera delivers frames, and with the
  video stopped.  `QHOTScreen.rendered` still drives the tasks.
- `choose_cgh` and the command line choose a backend: `-t` PyTorch, `-j`
  numba, `-n` NumPy, `-u` CuPy.  An unavailable one falls back with a
  warning.  By default PyTorch is used if it is installed, even without a
  GPU, then numba, and NumPy otherwise.  `choose_backend` returns just the
  backend.
- A hologram that cannot be computed no longer stops all later holograms:
  the status bar shows the reason, and the next change asks again.

- The public API of the library is documented, and a test keeps it so
  (`tests/test_docstrings.py`).  The docstrings carry the physics, with the
  equations in `.. math::` blocks, and the documentation builds without
  warnings.

- A lint job in CI, `ruff check` with pyflakes, bugbear and the 79-column
  limit, as in QVideo.  The 8 findings are fixed, and `main()` no longer
  describes the hologram backends that were removed.
- Arguments of definitions and calls are laid out either all on one line or
  one to a line, throughout the code, and a test (`tests/test_style.py`)
  keeps them so.  As in QVideo, a definition aligns its parameters under
  the first; a call aligns them or hangs them with a trailing comma.

- **Modules are named as in QVideo**: a module that holds a Qt class keeps the
  name of the class, and every other module has a short lowercase name.  The
  backends are the package `QHOT.lib.holograms.backends`, whose private
  modules (`_numpy.py`, `_numba.py`, `_torch.py`, `_cupy.py`, `_base.py`)
  are imported through the package, and the optional ones only when they
  are asked for, so that importing QHOT does not import torch, numba or
  cupy.  `QHOT.lib.holograms.Optics` is now `...optics`,
  `QHOT.lib.traps.TrapSpec` is `...trapspec`, and `QHOT.lib.letterSymbol` is
  `...lettersymbol`.  The names of the classes are the same, and
  `from QHOT.lib.holograms import Optics, Backend, NumpyBackend` still works.

### Removed
- `TorchCGH` and `cupyCGH` (replaced by `TorchBackend` and
  `CupyBackend`), `QTrapSync` and the replicas, the per-trap caches and
  their invalidation, and `CGH.compute(traps)` on live traps, `fieldOf`,
  `transform`, `window`, `quantize`, `bless` and the geometry arrays.
- `QVortex.structure(cgh)` and `QRingTrap.structure(cgh)`: use
  `structuringField(geometry, **params)`.

- `Record`, `StartRecording` and `StopRecording` drive the recorder of the
  DVR widget (`dvr.recorder`) instead of clicking its buttons.  A click
  takes effect a moment later, does nothing when the button is disabled,
  and could open a dialog that stopped an unattended run.  Now a
  recording that cannot start fails the task, and with it the queue, with
  the reason in the status bar: there is no camera, a video is playing, a
  recording is already running, the extension of the file cannot be
  written, or the file exists.  The new parameter `overwrite` (default
  `False`) allows replacing a file; before, the widget asked.
- The tasks keep `filename`, `nframes` and `nskip` themselves; they no
  longer write them into the DVR widget, which only shows the name of the
  file being recorded.  A saved queue therefore keeps a blank file name
  as blank, meaning the name that the widget shows when the task runs.
- A `Record` task that is aborted, for example by stopping the queue,
  stops its recording.

### Fixed
- **The wheel was missing most of the program.**  Since 1.4.2 the package
  list in `pyproject.toml` named only `QHOT`, so `pip install QHOT` installed
  a package without `lib`, `traps` and `tasks`, and the program could not
  import its own library (`No module named 'QHOT.lib'`).  Every release from
  1.4.2 to 1.5.0 is affected.  All the packages are listed, a test
  (`tests/test_packaging.py`) fails when a package directory is not in the
  list, and a CI job builds the wheel, installs it in a clean environment and
  imports the program from outside the checkout.
- The splay correction counted `zc` twice: it grew with the depth from
  the focal plane minus `zc` again.  It now follows the depth from the
  focal plane, in `CGH.transform` and in `Optics.toSLM`.  Nothing
  changes while `zc` is 0, its default.
- A saved queue that contains a `StartRecording` task could not be
  loaded: the task wrote into the DVR widget before the queue gave it one.
- Detaching a trap from a group left the cached structure of the group
  stale, so that the hologram was wrong over nearly all of the SLM.
- Moving a group and then changing one of its members (or a nested
  group) recomputed the structure of the group from cached fields of the
  other members at their old places, giving phase errors of tens of
  levels.  Both are gone with the caches: nothing can go stale.

## [1.5.0] — 2026-10-27

### Changed
- Require QVideo >= 4.9.0.  The filter rack now owns a pipeline that the
  screen displays, and DVR playback switches the rack's source.
- Require Python >= 3.11 (a QVideo 4.9 requirement); Python 3.10 is no
  longer supported.

### Fixed
- `QHOTScreen.setImage` accepts the `FrameInfo` passed by `QVideoScreen`,
  fixing a `TypeError` when a throttled frame was displayed.

## [1.4.2] — 2026-04-15

### Fixed
- `pyproject.toml`: replaced `packages.find` with `where = [".."]` (which
  registered the package at the parent directory and polluted `sys.path` with
  all sibling projects) with the explicit `package-dir = {"QHOT" = "."}` /
  `packages = ["QHOT"]` form used by QInstrument.  Corrected `package-data`
  glob from the literal `"QHOT.ui"` to `"*.ui"`.

## [1.4.0] — 2026-03-22

### Added
- Trap locking: hold **Ctrl+Alt** (Control+Option on macOS) and left-click
  a trap to lock it in place.  Click again to unlock.
- `QTrap.locked` property (default ``False``).  Locked traps display with
  the ``STATIC`` (white) brush and cannot be moved, scrolled, or rotated
  via mouse gestures.  The lock state is serialized in saved JSON files.
- `LockCommand`: undoable toggle in `lib/traps/commands.py`; undo and redo
  both toggle the locked state, so Ctrl+Z restores the previous lock state.
- ``QTrapGroup.to_dict()`` now delegates to ``super().to_dict()`` so any
  future additions to ``QTrap.to_dict()`` are automatically inherited.

### Changed
- `selectGroup`, `startRotation`, and `wheel` all skip locked traps/groups
  without consuming the event, so clicks on locked traps still return
  ``True`` (no rubber-band fallback).
- `_addTrap` and `_rebuildSpots` use the ``STATIC`` brush for locked
  traps so the visual state survives remove/add undo cycles.

## [1.3.0] — 2026-03-22

### Added
- Undo/redo support for all interactive trap operations.  Ctrl+Z / Ctrl+Y
  (or ⌘Z / ⇧⌘Z on macOS) now undo and redo the most recent action.
- `lib/traps/commands.py`: five `QUndoCommand` subclasses that implement
  the undo/redo logic:
    - `AddTrapCommand` — add a `QTweezer` at a given position.
    - `RemoveTrapCommand` — remove a top-level trap or group.
    - `MoveCommand` — move a trap group (pre-executed; first redo is a no-op).
    - `RotateCommand` — rotate a trap group (pre-executed; stores
      before/after snapshots and uses `QTrapGroup.rotate(0., snapshot)` to
      restore positions exactly).
    - `WheelCommand` — scroll a trap's z-coordinate; consecutive wheel
      events on the same group are merged into a single undo entry.
- `QTrapOverlay._undoStack`: a `QUndoStack` owned by each overlay.
- `QTrapOverlay._addTrap()` / `QTrapOverlay._removeTrap()`: private helpers
  that perform the actual registration / deregistration logic; the public
  `addTrap` and `removeTrap` methods now delegate to these when called
  programmatically, and push undo commands when called interactively.
- `QTrapOverlay._move_origin` / `QTrapOverlay._rotation_angle`: new state
  variables used to detect actual movement before pushing an undo command.
- Edit menu in the main window with **Undo** and **Redo** actions wired to
  the overlay's undo stack; inserted between the File and Tasks menus.
- `_onTrapRemoved` in `QHOT` now disconnects `_scheduleCompute` from removed
  traps' signals to prevent duplicate connections during undo/redo cycles.

## [1.2.0] — 2026-03-22

### Added
- Interactive group rotation: hold **Alt** and left-drag any trap in a group
  to rotate the entire outermost group around its center.  The rotation angle
  is determined by the angle from the group center to the cursor, computed
  absolutely from a snapshot of child positions taken at press time (no
  floating-point drift).  Sub-group centers are updated recursively.  Traps
  display the *selected* (pink) visual state during the drag.
- `QTrapGroup._snapshot()`: records `{id(child): _r.copy()}` for all
  descendants, used to seed rotation without cumulative drift.
- `QTrapGroup._rotateSilently()`: applies an in-place rotation to all
  descendants without emitting any signals.
- `QTrapGroup._broadcastChanged()`: emits `changed` from every descendant
  (leaves first, then sub-groups, then self) so that the CGH displacement-
  field caches are correctly invalidated after rotation.
- `QTrapGroup.rotate(angle, snapshot)`: public method combining the above;
  called by `QTrapOverlay` on every mouse-move event during a rotation drag.
- `QTrapOverlay.startRotation()`: begins rotation mode and is registered as
  the handler for the **Alt + left drag** gesture.

### Fixed
- Group rotation now correctly updates the hologram on the SLM.  Previously,
  `rotate()` only emitted `group.changed`, which cleared `_field_cache[group]`
  but left `_structure_cache[group]` and every `_field_cache[leaf]` stale.
  The CGH reused the old cached values and produced an unchanged hologram.
  `_broadcastChanged()` ensures all relevant cache entries are invalidated.

---

## [1.1.0] — 2026-03-22

### Added
- `TorchCGH`: PyTorch-accelerated CGH backend.  Automatically selects the
  best available device — Apple Silicon MPS, NVIDIA/AMD CUDA/ROCm, or CPU
  fallback.  Install with `pip install QHOT[torch]`.
- `lib/chooser.py`: `choose_cgh()` auto-detects and instantiates the best
  available CGH backend; `cgh_parser()` registers `-t` (TorchCGH) and `-u`
  (cupyCGH) CLI flags; `build_parser()` combines CGH and camera backend
  flags into titled argument groups compatible with `QVideo.lib.chooser`.
- `__version__` is now sourced from installed package metadata via
  `importlib.metadata`, keeping `pyproject.toml` as the single source of
  truth.

### Fixed
- Trap spots in a group now translate correctly when the group is dragged.
  `_onGroupChanged` was only connected in `addTrap`; groups created by
  rubber-band selection (`_finalizeSelection`) and by `breakGroup` (inner
  group promotion) were missing the connection.

### Changed
- `CGH._connectTrap()` extracted as a shared helper so `TorchCGH.fieldOf`
  no longer duplicates the weakref+partial signal-wiring block.
- `@classmethod` removed from `coverage.exclude_lines`; `example()` methods
  removed from all CGH modules, eliminating the need for that broad exclusion.

---

## [1.0.0] — 2026-03-15

### Added
- Initial public release on PyPI under the name **QHOT**
  (renamed from the internal project name QFab).
- GPLv3 license.
- Sphinx documentation published to ReadTheDocs.

---

## [0.1.0] — 2026-03-14

### Added
- `QTrapArray`: rectangular grid of optical tweezers with optional boolean mask
  and per-trap Gaussian position jitter (`fuzz` parameter)
- `QLetterArray`: single dot-matrix character (A-Z, a-z, 0-9, space) rendered
  as an array of tweezers using a 5×7 bitmap font
- `QTextArray`: multi-character text string composed of `QLetterArray` instances
- Lowercase glyph set for `QLetterArray` (distinct from uppercase)
- `reshaping` / `reshaped` signals on `QTrapArray` and `QTextArray` to bracket
  trap-population changes
- Pre-push git hook running the full unit-test suite before every `git push`
- `pyproject.toml` packaging metadata and `qhot` entry-point script
- Comprehensive unit-test suite (~700 tests) covering all trap classes,
  overlay, CGH, SLM, save/restore, and UI widgets

### Changed
- `QTrapOverlay.removeTrap` now iterates `group.leaves()` instead of direct
  children, correctly handling nested trap groups such as `QTextArray`

### Fixed
- Mask shape validation in `QTrapArray.__init__` now raises `ValueError`
  immediately rather than deferring to the setter
- `QHOTScreen._overlayPos` now works across PyQt5 builds where `pos()` is
  absent from `QWheelEvent` or `position()` is absent from `QMouseEvent`;
  wheel-scroll z-axis movement restored
- Five broken `traptab.html` links in `traphowto.html` corrected to
  `trapstab.html`
- `recordhowto.html` link typo `videotab.htm` → `videotab.html`
- Trap creation gesture documented as Shift+left-click (was incorrectly
  stated as right-click)
- Selected-trap marker color documented as pink (was incorrectly stated
  as red)
- `index.html` dead link to non-existent SLM tab removed

### Added
- `QSLMWidget`: in-app preview of the hologram currently displayed on the
  physical SLM, with white background, interactive zoom and pan, and
  visibility-gated rendering (skips updates while the tab is hidden,
  renders the cached frame when the tab is first shown)
- `slmtab.html` help page documenting the SLM preview and its mouse controls
- `videofilters.html` help page documenting the four display filters
- `videocamera.html` cross-reference to the display-filters panel
- `trapstab.html` descriptions of all six trap types and their properties

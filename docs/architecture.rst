Architecture
============

QHOT is organized into four layers.  Each layer depends only on the
layers below it.

.. code-block:: text

   ┌──────────────────────────────────────────────────┐
   │  QHOT  (main window, QHOT.ui)                    │  application layer
   ├──────────────────┬───────────────────────────────┤
   │  QCGHTree        │  QHOTScreen  QSLMWidget        │  UI layer
   │                  │  QSaveFile   QSLM              │
   ├──────────────────┴───────────────────────────────┤
   │  QCGH (calibration, thread)  Backend             │  computation layer
   ├──────────────────────────────────────────────────┤
   │  QTrap / QTrapGroup / QTrapOverlay               │  trap layer
   └──────────────────────────────────────────────────┘

Trap layer — ``QHOT.lib.traps``
--------------------------------

:class:`~QHOT.lib.traps.qtrap.QTrap` is the abstract base for all optical
traps.  Each trap holds a 3D position ``r``, an ``amplitude``, a ``phase``,
and a ``locked`` flag.  It emits ``changed`` whenever a positional or
structural property is updated.  When ``locked`` is ``True`` the overlay
silently ignores move, scroll, and rotate gestures on that trap.

:class:`~QHOT.lib.traps.qtrapgroup.QTrapGroup` provides recursive grouping.
Translating a group moves all contained traps together and emits ``changed``
once on the group.  Rotating a group updates every child position in place and
emits ``changed`` once, on the group, like a translation.  A group keeps its
own center: move it as a whole (``group.r = ...``), not trap by trap.

A group is a way to handle traps together, not a trap with an amplitude of its
own: a member means the same in a group as alone.  A *composite*, a group that
is used as a single trap, sets ``composite = True`` and has an amplitude and a
phase of its own.

:class:`~QHOT.lib.traps.qtraplattice.QTrapLattice` is a group that makes its
own traps, evenly spaced: the base class of arrays, letters and text.  Changing
its ``separation`` moves the traps that it has.  Any change that makes them
again is announced by ``reshaping`` and ``reshaped``, which the overlay
follows.

:class:`~QHOT.lib.traps.trapspec.TrapSpec` is a snapshot of a trap, or of a
group with all it contains, as a plain, hashable value.
``QTrapOverlay.pattern()`` returns the specs of all the traps.  Every hologram
is computed from such a pattern, never from the live traps.

:class:`~QHOT.lib.traps.qtrapoverlay.QTrapOverlay` is a
``pyqtgraph.ScatterPlotItem`` that renders each trap as a colored spot and
keeps the traps.  What the mouse does to them (add, remove, select, drag,
group, rotate, lock, and break traps) is the business of the
:class:`~QHOT.lib.traps.gestures.Gestures` that it owns, which keeps the
state of a gesture while it lasts.  Every interactive gesture pushes an undoable
command onto an embedded ``QUndoStack`` so that all operations can be reversed
with Ctrl+Z / Cmd+Z; so is an edit in the Traps tab
(:meth:`~QHOT.lib.traps.qtrapoverlay.QTrapOverlay.editTrap`).

**Serialization.**  Every trap class implements ``toDict()``, which returns a
plain ``dict`` containing a ``'type'`` key (the class name), all registered
properties, and ``'locked': True`` when the trap is locked (omitted otherwise
to keep JSON compact).  :class:`~QHOT.lib.traps.qtrapgroup.QTrapGroup` adds a
``'children'`` list; :class:`~QHOT.traps.qtraparray.QTrapArray` adds the
``mask`` and, if it has random displacements (``fuzz``), their ``seed``, with
which it makes its traps again when it is reshaped.  The children of an array
are saved as well, because it may have been rotated, or a trap changed or
taken out, so that a loaded array is the array that was saved.  ``QTrapOverlay.toList()`` and
``fromList()`` make and read the list of these dicts, which
:class:`~QHOT.lib.qjsondocument.QJsonDocument` writes and reads as a JSON
array.

**Undo/redo commands** (``QHOT.lib.traps.commands``).
Each interactive gesture is wrapped in a ``QUndoCommand`` subclass and pushed
onto the overlay's ``QUndoStack``:

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Command
     - Action
   * - ``AddTrapCommand``
     - Add a trap, or a group such as an array.
   * - ``RemoveTrapCommand``
     - Remove a top-level trap or group.  A group keeps its members when
       it is removed, so that undo restores all of it.
   * - ``MoveCommand``
     - Move a trap or group (pre-executed; first redo is a no-op).
   * - ``RegroupCommand``
     - Gather traps into a group, or break one (pre-executed).  The same
       groups come back, not copies, so that the other commands still find
       them.
   * - ``RotateCommand``
     - Rotate a group (pre-executed; stores before/after position snapshots).
   * - ``WheelCommand``
     - Scroll a trap's z-coordinate; consecutive scrolls on the same group
       are merged into a single undo entry.
   * - ``LockCommand``
     - Toggle the locked state of a trap or group; undo and redo are both
       a toggle.
   * - ``PropertyCommand``
     - Set a registered property of a trap or group: an edit in the Traps
       tab.  Not pre-executed.  Undoing a reshape of an array gives it
       back its mask and the same traps.

New trap types are registered automatically via
:meth:`QTrap.__init_subclass__ <QHOT.lib.traps.qtrap.QTrap.__init_subclass__>`,
which inserts every subclass into ``QTrap._registry`` at class-definition time.
``load()`` dispatches on the ``'type'`` key using this registry, so custom trap
classes are supported without any changes to the overlay — they just need to be
imported before ``load()`` is called.

Computation layer — ``QHOT.lib.holograms``
--------------------------------------------

The hologram is the phase of the sum of the fields of the traps (linear
superposition).  The field of a trap is its complex amplitude times its
*displacement*, the phase ramp that moves the focus to the trap's position,
times its *structuring field*, which shapes the focus and does not depend on
where the trap is: 1 for a tweezer, a helical phase for a vortex.  Its mean
square over the SLM is 1 for every kind of trap, so that equal amplitudes mean
equal amounts of light.  The
structuring field of a group is the superposition of those of its members,
recursively.  :mod:`QHOT.lib.holograms.reference` states this as plainly as
possible, and every faster implementation is tested against it.

The structuring field of each kind of trap is a function in
:mod:`QHOT.lib.traps.structure`, of a
:class:`~QHOT.lib.holograms.optics.Geometry` (the coordinates of the SLM plane)
and the parameters of the trap, and nothing else;
:meth:`~QHOT.lib.traps.qtrap.QTrap.structuringField` calls it.  The functions
are in a module of their own because the engine (``Optics``, the backends,
``reference``, ``TrapSpec``) needs no Qt: a script or a notebook computes a
hologram without a ``QApplication``, and ``tests/test_engine.py`` checks that
it imports with the Qt bindings made unavailable.

:class:`~QHOT.lib.holograms.optics.Optics` is the calibration as an immutable
value.  :class:`~QHOT.lib.holograms.backends.Backend` computes holograms from
a pattern and the optics.  The displacement is the outer product of a factor
for each row and a factor for each column, so the fields of ``n`` plain
tweezers add up to one matrix product.  Traps that share a structure are
summed first and the structure applied once; structuring fields are kept by
value (kind of trap and parameters), so a cache cannot go stale.  Asked for a
number of ``iterations``, a backend also adjusts the amplitudes so that each
trap gets the light that it should have
(:func:`~QHOT.lib.holograms.reference.optimize`): each iteration is a
superposition and its reverse, the overlap of every trap with the phase of the
sum, which is a matrix product too.  The worker thread keeps the amplitudes
that the last iteration found, and the next hologram begins with them.  There
is a backend for each kind of hardware, and all are tested against the
reference.  The result is the phase of the field in levels of :math:`\pi/128`,
as 8-bit integers with the fraction dropped
(:func:`~QHOT.lib.holograms.reference.quantize`).  ``NumpyBackend`` computes
on the CPU and needs nothing else.  ``NumbaBackend`` does the parts that NumPy
does in several passes over memory in one parallel pass each, on all the
cores. ``TorchBackend`` computes on an Apple GPU, CUDA or the CPU, quantizing
on the device.  ``CupyBackend`` does the same on an NVIDIA GPU.  The
accelerators are optional: ``pip install "QHOT[torch]"`` or ``"QHOT[numba]"``.
By default QHOT uses PyTorch if it is installed, then numba, then NumPy.

:class:`~QHOT.lib.holograms.qcgh.QCGH` holds the calibration (assigning an
attribute emits ``recalculate``) and runs a worker thread with a backend.
``QCGH.compute(pattern)`` returns at once.  It captures the pattern and the
current ``QCGH.optics``, both plain values, so the worker never reads anything
that the interface is editing.  One hologram is computed at a time and only the
newest waiting request is kept.  The result arrives as ``hologramReady``.

UI layer
--------

:class:`~QHOT.lib.qhotscreen.QHOTScreen` subclasses
``QVideo.screens.QVideoScreen`` to add a
:class:`~QHOT.lib.traps.qtrapoverlay.QTrapOverlay` rendered on top of the
live camera feed.  It translates Qt mouse and wheel events into the overlay's
coordinate system and forwards them for trap interaction.

:class:`~QHOT.lib.holograms.qcghtree.QCGHTree` is a
``pyqtgraph.ParameterTree`` widget that exposes every CGH calibration
attribute as an editable spin box.  Writing to any parameter directly updates
the corresponding ``QCGH`` attribute.  The defaults are the values that the
CGH has when the program starts, which suit the shape of the SLM and the size
of the camera image, and what the calibration divides by (the wavelength, the
magnification, the focal length, the pixel pitches, the scale) must be
positive.

:class:`~QHOT.lib.traps.qtrapwidget.QTrapWidget` is the Traps tab: a table
with a row for each trap and, beneath a group, a row for each of its members.
It shows positions in screen coordinates.  It does not change the traps
itself: an edit is announced (``edited``), and the window connects it to
``QTrapOverlay.editTrap``, which makes it so that it can be undone.

:class:`~QHOT.lib.qslm.QSLM` manages the SLM display window on a secondary
screen and exposes a ``setData`` slot that accepts a uint8 phase array.
The shape of a hologram is the shape of that window.  With no secondary
screen, or with ``-s``, the window is opened on the primary screen with a
fixed size (640 × 480), so that the shape cannot change under the engine
that makes the holograms.
:class:`~QHOT.lib.qslmwidget.QSLMWidget` shows a preview of the current
hologram inside the main window.

Task framework — ``QHOT.lib.tasks`` / ``QHOT.tasks``
-----------------------------------------------------

The task framework provides a frame-synchronized automation layer that
sits alongside the trapping system.  Tasks are Python objects that run
one step per video frame, driven by the ``newFrame`` signal of
``QHOTScreen``.

**QTask** is the abstract base for all tasks.  Each subclass overrides
up to three lifecycle hooks:

.. list-table::
   :header-rows: 1
   :widths: 20 80

   * - Hook
     - When called
   * - ``initialize()``
     - Once on the first active frame (after any optional delay).
       Use it to set up trajectories, start recordings, or perform
       a one-shot action.  The previously completed blocking task is
       available via ``self.previous``.
   * - ``process(frame)``
     - Once per frame while the task is running.  ``frame`` is a
       zero-based counter.  Call ``self.finish()`` to end early.
       Never called when ``duration == 0``.  A hook that ends the task
       (``finish()`` or ``abort()``) stops it: no hook is called after
       it.
   * - ``complete()``
     - Once after the last ``process()`` call, or immediately after
       ``initialize()`` when ``duration == 0``.  Use it to store
       results for the next task.

The user's mistakes are found earlier.  ``check()`` is called for each
task when the user presses Play, before any of them runs, and a task
overrides it to raise if it could not do its work: the recording tasks look
for a file that exists or a folder that does not.

Every task progresses through four states — ``PENDING``, ``RUNNING``,
``COMPLETED``, ``FAILED`` — and emits ``started``, ``finished``, or
``failed`` at each transition.

**QTaskManager** schedules and dispatches tasks.  It maintains two
separate execution channels:

* **Blocking queue** — tasks run one at a time in registration order.
  When a blocking task finishes, the completed task object is passed to
  the next task's ``initialize()`` via ``task.previous``, allowing
  results to flow down the queue.  The full ordered list
  (``scheduled``) is retained even after tasks complete so the
  sequence can be inspected and re-run; call ``clear()`` to discard it
  or ``restart()`` to rerun it from fresh instances.

* **Background tasks** — non-blocking tasks start immediately and run
  in parallel with the blocking queue until they finish or are stopped.
  Register with ``blocking=False``::

      manager.register(Record(nframes=300), blocking=False)
      manager.register(Move(x=320., y=240.))

If a blocking task fails, the remaining pending tasks are cleared and
logged.  Background tasks fail independently without affecting the
queue.

**Loop control.**  ``BeginRepeat`` and ``Repeat`` are bracket tasks
that repeat an arbitrary sub-sequence of the blocking queue a
configurable number of times::

    manager.register(BeginRepeat())
    manager.register(Move(x=320., y=240.))
    manager.register(SaveTraps(filename='frame.json'))
    manager.register(Repeat(n=10))

When ``Repeat`` runs, it scans the schedule backwards to find its
matching ``BeginRepeat`` (handling nesting via a depth counter),
serializes the intervening tasks, and prepends ``n − 1`` fresh copies
to the front of the queue via ``manager.inject()``.  It looks for the
block each time it runs, so a task that was changed since the last run
is the one that repeats, and a queue that is saved after a run holds
only what the user made.  A copy is not in the schedule, so each
``Repeat`` in it is told its own block from the specs, which is what
makes nested blocks work at any depth.  Injected tasks are ephemeral:
they are not added to ``scheduled``, so they do not persist across
``stop()`` / ``restart()`` calls.

**Serialization.**  ``QTask.toDict()`` returns a plain dict with a
``'type'`` key (the class name), ``'delay'``, and all declared
parameter values.  ``QTask.fromDict()`` looks up the class name in
``QTask._registry`` and reconstructs the task.  New subclasses are
registered automatically via ``__init_subclass__``.  ``QTaskManager``
uses this for ``load()``, ``restart()``, and loop injection.

**UI widgets.**

* :class:`~QHOT.lib.tasks.qtaskmanagerwidget.QTaskManagerWidget` — the
  main control panel.  Shows the blocking queue (active task in bold
  with a violet tint; completed tasks grayed; failed tasks in red) and
  a separate background-task list.  Clicking any task reveals its
  editable parameters in a
  :class:`~QHOT.lib.tasks.qtasktree.QTaskTree` below.  Pending tasks
  can be reordered by dragging and removed via right-click or
  Delete / Backspace.  Provides Play / Pause, Stop, and Clear buttons.

* :class:`~QHOT.lib.tasks.queuemenu.QueueMenu` — a submenu that
  populates itself from ``QTask._registry`` and calls
  ``manager.register()`` when the user picks a task type.

**Concrete task types** (``QHOT.tasks``):

.. list-table::
   :header-rows: 1
   :widths: 20 80

   * - Class
     - Description
   * - :class:`~QHOT.tasks.delay.Delay`
     - Wait a fixed number of frames before the next task starts.
   * - :class:`~QHOT.tasks.beginrepeat.BeginRepeat`
     - Marks the start of a repeating block; paired with ``Repeat``.
   * - :class:`~QHOT.tasks.repeat.Repeat`
     - Closes a ``BeginRepeat`` block and repeats it ``n`` times.
   * - :class:`~QHOT.tasks.addtweezer.AddTweezer`
     - Add a tweezer at a specified position.
   * - :class:`~QHOT.tasks.cleartraps.ClearTraps`
     - Remove all traps from the overlay.
   * - :class:`~QHOT.tasks.loadtraps.LoadTraps`
     - Load a trap configuration from a JSON file.  It fails, and with it
       the queue, if there is no file name or the file cannot be read.
   * - :class:`~QHOT.tasks.savetraps.SaveTraps`
     - Save the current trap configuration to a JSON file.
   * - :class:`~QHOT.tasks.move.Move`
     - Move the marked traps and groups, each as a whole, so that their
       centroid reaches a place, over a number of frames.
   * - :class:`~QHOT.tasks.movetraps.MoveTraps`
     - Move all traps and groups in the overlay, each as a whole, by a
       common displacement.
   * - :class:`~QHOT.tasks.snapshot.Snapshot`
     - Capture a single camera frame to a file (PNG or TIFF).
   * - :class:`~QHOT.tasks.record.Record`
     - Record for a fixed number of frames as a background task, on the
       recorder of the DVR.
   * - :class:`~QHOT.tasks.startrecording.StartRecording`
     - Start the recorder of the DVR as a blocking task; pairs with
       ``StopRecording``.
   * - :class:`~QHOT.tasks.stoprecording.StopRecording`
     - Stop the recorder of the DVR; ends a recording started by
       ``StartRecording``.

Application layer — ``QHOT.qhot``
----------------------------------

:class:`~QHOT.qhot.QHOT` loads ``QHOT.ui`` and wires all subsystems
together via Qt signals.

**Starting up.**  ``main()`` reads the command line (so that ``-h`` and a
bad value end the program before there is a window), shows a splash screen
that says what is happening, and starts a
:class:`~QVideo.lib.qcameraopener.QCameraOpener`, which opens the camera in
a thread of its own: opening one can take seconds.  Meanwhile it opens the
SLM and makes the hologram engine, then waits for the camera with the event
loop running and builds the window.  If the SLM or the engine cannot be
made, the camera thread is stopped, the splash screen closes and the
program ends with the message.  So does a camera whose controls cannot be
made.

**The command line.**  The options of the camera backend come from QVideo
(``-g``, ``-c``, ``-f``, ``-p``), those of the hologram backend from
:func:`~QHOT.lib.chooser.cgh_parser` (``-t``, ``-j``, ``-n``, ``-u``), and
:func:`~QHOT.lib.chooser.build_parser` puts them in one parser, so that
``-h`` shows all of them.  ``--version`` prints the versions of QHOT and
QVideo.  ``--log-level LEVEL`` (``DEBUG`` to ``CRITICAL``) shows the log
messages of QHOT and QVideo at that level and above
(:func:`~QHOT.lib.chooser.configure_logging`); the level is set on those two
loggers and not on the root, so ``DEBUG`` does not turn on every library.

**File menu.**  The File menu is organized into three groups:

* **Open / Save / Save As** — the traps (JSON, a
  :class:`~QHOT.lib.qjsondocument.QJsonDocument`) and the task queue (TOML, a
  :class:`~QHOT.lib.qtomldocument.QTomlDocument`, which a person can write
  by hand: see :doc:`queues`).  Save writes to the file that the
  document was opened from or last saved to, or to a new file with a
  timestamped name if there is none; Save As asks for a file.  The window
  connects each action to its document, and shows what the document says
  in the status bar, including why a file could not be read or written.
* **Export** submenu — the camera image and the SLM hologram, each a
  :class:`~QHOT.lib.qimagefile.QImageFile`.  The files are named and
  written by :class:`~QHOT.lib.qsavefile.QSaveFile`, which knows nothing
  of dialogs: a name that is taken gets a counter, so a save never replaces
  an earlier one.  An image is saved as PNG or TIFF, which keep every pixel;
  any other extension is refused.
* **Preferences** submenu — CGH calibration settings (saved to
  ``~/.qhot/QCGHTree.toml``).  A configuration file that cannot be used
  (it is not TOML, or has no ``settings``) is reported and the defaults
  are used; the first launch has none, which is not an error.

A save that fails, for any reason, is reported in the status bar and leaves
the file that was there as it was: the text of a file is made first, written
beside the file, and then replaces it in one step.  Nothing but a bug of the program leaves a Qt slot, because
PyQt ends the program.

**Edit menu.**  Added programmatically by ``_setupEditMenu()`` and inserted
between the File and Tasks menus.  Contains **Undo** (Ctrl+Z / Cmd+Z),
**Redo** (Ctrl+Y / Shift+Cmd+Z), wired to the overlay's ``QUndoStack``,
and **Toggle Overlay** (Ctrl+\\ / Cmd+\\) which shows or hides the trap
overlay without removing any traps.

**Tasks menu.**  Defined in ``QHOT.ui`` and extended at runtime by
``_setupShortcuts()``:

* **Add Trap** submenu — choose a trap type to place via
  :class:`~QHOT.lib.traps.qtrapmenu.QTrapMenu`.
* **Add Tweezer** (Ctrl+T / Cmd+T) — immediately adds a
  :class:`~QHOT.traps.qtweezer.QTweezer` at the optical axis
  (``QCGH.xc``, ``QCGH.yc``).
* **Clear Traps** (Ctrl+Backspace / Cmd+Backspace) — removes all traps
  and clears the undo stack.

**Video tab.**  The video tab contains the camera tree and a
:class:`~QVideo.lib.qfilterrack.QFilterRack` widget (``QHOT.filter``), whose
``pipeline`` is the source of the screen.
``_addFilters()`` populates the rack at startup with four filters in
pipeline order: *Color Channel*, *Smoothing*, *Sample and Hold*, and
*Canny*.  Because ``QFilterRack`` is editable by default, users can add
further filters from the full QVideo catalog via the **Add filter…**
button, remove any filter with its × button, and drag filters to reorder
the pipeline.  The **Export…** button saves the current enabled pipeline
as a standalone Python module.

**Uniformity tab.**  The uniformity tab is for adjusting the illumination.
It holds one :class:`~QVideo.widgets.quniformitywidget.QUniformityWidget`
(``QHOT.uniformity``), which is connected to the video screen and
nothing else: ``qhot.py`` only makes the connection, and the widget is
QVideo's.  On every frame that the screen shows, the widget plots the mean
intensity along :math:`x`, averaged over :math:`y`, and the mean intensity
along :math:`y`, averaged over :math:`x`, as two plots, one above the other:

.. math::

   I_x(x) = \frac{1}{N_y} \sum_y I(x, y), \qquad
   I_y(y) = \frac{1}{N_x} \sum_x I(x, y).

A gray frame has one trace in each plot, and a color frame has three, for
red, green and blue, so that a color cast in the illumination shows as traces
that differ.  Flat traces are uniform illumination, and a slope, a dip or a
peak shows where it is not.  The traces are of the frame that the screen
displays, that is, after the filters of the Video tab.  The user's page for
the tab is ``help/uniformitytab.html``.

**Keyboard shortcuts** are assigned by ``_setupShortcuts()`` on the
existing File and Tasks actions:

.. list-table::
   :header-rows: 1
   :widths: 40 30 30

   * - Action
     - Mac
     - Other
   * - Open traps
     - Cmd+O
     - Ctrl+O
   * - Save traps
     - Cmd+S
     - Ctrl+S
   * - Save traps as
     - Shift+Cmd+S
     - Ctrl+Shift+S
   * - Add tweezer at center
     - Cmd+T
     - Ctrl+T
   * - Clear all traps
     - Cmd+Backspace
     - Ctrl+Backspace
   * - Toggle overlay
     - Cmd+\\
     - Ctrl+\\
   * - Undo
     - Cmd+Z
     - Ctrl+Z
   * - Redo
     - Shift+Cmd+Z
     - Ctrl+Y

**Central signal flow:**

1. A trap changes (``changed``, which a change of structure also emits),
   a group changes (a subgroup reports through the group above it), or
   traps are added or removed: the overlay emits ``patternChanged``.  Or
   the calibration changes: the CGH emits ``recalculate``.
2. The CGH follows the overlay (:meth:`~QHOT.lib.holograms.qcgh.QCGH.follow`):
   it notes that the hologram is out of date, and a timer of its own
   (:attr:`~QHOT.lib.holograms.qcgh.QCGH.INTERVAL`, 15 ms), independent of
   the video, calls ``QCGH.compute(overlay.pattern())`` if something
   changed.  The hologram therefore keeps up with the traps however
   slowly the camera delivers frames.
3. The worker thread computes the hologram with the backend.  If the CGH has
   ``iterations``, it asks again for the same pattern until it has had them
   all, one for each hologram, or until the pattern changes.  Each begins
   where the last one ended.
4. ``hologramReady`` updates ``QSLM`` and the ``QSLMWidget`` preview, and no
   more than ten times a second the phases on the Traps tab, which are those
   in the hologram (``QCGH.phases``); the optimizer does not change the
   traps.  A
   failure arrives as ``computeFailed`` and appears in the status bar.

Tasks are still driven by the video: ``QTaskManager`` advances once for
each ``QHOTScreen.newFrame``.

Concrete trap types
-------------------

The :mod:`QHOT.traps` package provides ready-to-use trap classes:

.. list-table::
   :header-rows: 1
   :widths: 20 80

   * - Class
     - Description
   * - :class:`~QHOT.traps.qtweezer.QTweezer`
     - Single Gaussian tweezer
   * - :class:`~QHOT.traps.qvortex.QVortex`
     - Laguerre-Gaussian vortex beam
   * - :class:`~QHOT.traps.qringtrap.QRingTrap`
     - Ring-shaped optical trap
   * - :class:`~QHOT.traps.qtraparray.QTrapArray`
     - Rectangular grid of tweezers with optional mask and position jitter,
       which a ``seed`` makes reproducible
   * - :class:`~QHOT.traps.qletterarray.QLetterArray`
     - Single dot-matrix character rendered as tweezers
   * - :class:`~QHOT.traps.qtextarray.QTextArray`
     - String of ``QLetterArray`` characters

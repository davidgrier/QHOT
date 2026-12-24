First session
=============

This page takes you from installation to a pattern of traps that moves by
itself.  It uses a simulated camera and shows the hologram in a window, so
you need no camera, no spatial light modulator (SLM) and no laser: only a
computer, and about twenty minutes.

Install QHOT
------------

QHOT needs Python 3.11 or later.  Install it in an environment of its own:

.. code-block:: bash

   python3 -m venv qhot-env
   source qhot-env/bin/activate      # on Windows: qhot-env\Scripts\activate
   pip install "QHOT[pyqt6]"

This computes holograms with NumPy, which is fast enough for this page.  For
an instrument, add one of the faster backends, ``"QHOT[pyqt6,torch]"`` or
``"QHOT[pyqt6,numba]"``.

Start it
--------

.. code-block:: bash

   qhot -s

With no flag for a camera, QHOT shows a simulated one, whose video is only
noise.  The flag ``-s`` puts the hologram in a small window on your main
screen.  Without it, QHOT takes a second screen for the SLM and covers it.

Two windows open.  The small one, all one shade of gray, stands for the SLM;
drag the main window away from it if they overlap.  The main window has the
video on the left, and on the right the tabs with the controls.  (If you
cannot see all of the tabs, the arrows beside them show the rest.)  The last
tab, Help, is the manual, which has every detail that this page leaves out.

Trap something
--------------

Hold **Shift** and click on the video.  A green marker appears: this is an
*optical tweezer*, a spot of light that would hold a particle.  At the same
moment stripes appear in the SLM window.  They are the hologram that sends
the light to that spot.

Now see what the hologram does as you move the trap:

* **Drag the marker** away from the center of the video, and the stripes get
  finer.  The hologram works like a prism: the finer the stripes, the more
  the light is deflected.  Near the center they are so broad that they
  disappear, because the light goes straight ahead.
* **Turn the mouse wheel** over the marker, and the stripes curve.  The trap
  moves along the optical axis, for which the hologram works like a lens.
  The marker grows as the trap leaves the focal plane.

.. figure:: _static/holograms.png
   :alt: Two holograms: straight vertical stripes, and rings around the center
         that get finer toward the edge.
   :width: 100%

   The hologram of a trap to the right of the center (left), and of one at the
   center that is out of the focal plane (right).

The **Traps** tab has a row of numbers for the trap, which follow it.  You can
also type them: click ``x``, type a new value and press Return.

If something goes wrong, **Edit > Undo** takes back the last step.

Work with several traps
-----------------------

Shift-click in two or three more places.  Each new trap changes the whole
hologram, because every part of the SLM sends some light to every trap.

Drag a box around the traps, starting on an empty part of the video.  They are
now a *group*:

* Drag one, and all of them move.
* Hold **Alt** (Option on a Mac) and drag one, and the group turns about its
  center.

Even out an array
-----------------

Start again with **Tasks > Clear Traps**, which cannot be undone, and choose
**Tasks > Add Trap > QTrapArray**.  A grid of tweezers appears at the center.

The traps of a regular grid do not all get the same amount of light.
QHOT can correct this.  In the **CGH** tab, under Optimization, set
``iterations`` to 10, and drag the array.  In the Traps tab the phases of the
tweezers (φ) change as QHOT looks for a hologram that treats them alike.
You would see the difference in the brightness of real traps;
:doc:`background` explains how it works.

Save your work
--------------

Choose **File > Save Traps**.  The traps go to a file in the folder ``data``
of your home folder, and the status bar at the bottom says which.  **File >
Open Traps** brings them back, in this session or another.

Let QHOT do it
--------------

A *task queue* moves the traps while you watch.  This one moves them to the
right and back, twice, and records what the screen shows:

.. literalinclude:: examples/first.toml
   :language: toml

#. Save it as a file, :download:`first.toml <examples/first.toml>`.
#. Choose **File > Open Queue** and open the file.  Its tasks are listed in the
   **Tasks** tab.
#. Press **Play**.

To see the recording, go to the **Video** tab, click the file name, and choose
the newest video in the ``data`` folder.  Press the play button of the
recorder, and Stop to return to the live video.  The video takes about 90 MB,
because noise cannot be compressed, so delete it when you are done.

You can also build a queue in the program, with **Tasks > Queue**.
:doc:`queues` describes all of the tasks.

Where to go next
----------------

Close the main window to quit.  QHOT saves the settings of the CGH tab, so
``iterations`` will still be 10 when you come back.

With an instrument, connect the SLM as the second screen, leave out ``-s``,
and choose the camera:

.. code-block:: bash

   qhot -g         # any GenICam camera
   qhot -c         # a webcam or another OpenCV camera
   qhot -h         # all of the flags

QHOT must then be told about the optics, so that the traps are where the
markers are: the CGH tab has these numbers, and its page in the Help tab
says what each one means.

* :doc:`background` explains how holograms make traps.
* :doc:`queues` is the guide to automation.
* :doc:`architecture` is for people who want to change or extend QHOT.

from QHOT.lib.tasks.qtask import QTask
from QHOT.lib.tasks.recording import (
    FILENAME,
    OVERWRITE,
    SOURCE,
    checkRecording,
    checkSource,
    startRecording,
)


class StartRecording(QTask):

    '''Start recording video.

    Starts the recorder of ``dvr`` in ``initialize()``, without a click on
    the record button of the DVR widget.  Does not stop recording; use a
    separate ``StopRecording`` task for that.  Set ``nframes`` to record up
    to a fixed number of frames.

    The task fails, and with it the queue, if the recording cannot start:
    there is no camera, a video is playing, a recording is already running,
    the file name has an extension that cannot be written, or the file
    exists and ``overwrite`` is ``False``.  No dialog interrupts the run;
    what can be known before it is checked when the user presses Play.

    Typically registered as a blocking task that returns immediately.

        manager.register(StartRecording(nframes=300))
        manager.register(Move(overlay, trap, target))

    Parameters
    ----------
    filename : str
        File to record to.  If empty (default), the file name that the DVR
        widget shows is used.  A name with no extension is given ``.mkv``,
        and a relative path is in the data directory.
    source : str
        What to record: ``'camera'`` (default), the frames of the camera,
        or ``'screen'``, what the video screen shows, with the filters and
        the markers of the traps.
    nframes : int
        Maximum number of frames to record.
    nskip : int
        Number of frames between recorded frames.  ``1`` records every
        frame.
    overwrite : bool
        Replace the file if it exists.  Default: ``False``.
    '''

    parameters = (
        FILENAME,
        SOURCE,
        dict(name='nframes', type='int', value=10_000, default=10_000, min=10),
        dict(name='nskip', type='int', value=1, default=1, min=1),
        OVERWRITE,
    )

    def __init__(self,
                 *,
                 filename: str = '',
                 source: str = 'camera',
                 nframes: int = 10_000,
                 nskip: int = 1,
                 overwrite: bool = False,
                 **kwargs) -> None:
        super().__init__(duration=0, **kwargs)
        self.filename = str(filename)
        self.source = checkSource(source)
        self.nframes = int(nframes)
        self.nskip = int(nskip)
        self.overwrite = bool(overwrite)

    def check(self) -> None:
        checkRecording(self.dvr, self.save, self.filename, self.overwrite)

    def initialize(self) -> None:
        startRecording(
            self.dvr,
            self.save,
            self.filename,
            self.nframes,
            self.nskip,
            overwrite=self.overwrite,
            screen=self.screen if self.source == 'screen' else None,
        )

'''Start a recording on the recorder of a DVR widget, for the tasks.

The tasks that record video call the recorder of the
:class:`~QVideo.dvr.qdvrwidget.QDVRWidget` directly.  Clicking its record
button instead would be unreliable in an experiment that runs unattended:
the click takes effect a moment later, and the button does nothing at all
when it is disabled.  The widget would also stop the experiment to ask
what to do about a file that exists or a name that it does not accept.
Here every one of these is an error, which fails the task and with it the
queue, and the reason appears in the status bar.

What can be known before the queue runs is checked then
(:func:`checkRecording`), while the user is there to mend it.
'''
from __future__ import annotations

from pathlib import Path
from typing import Any

from QVideo.dvr import QDVRWidget, formats

from QHOT.lib.qsavefile import QSaveFile
from QHOT.lib.qscreensource import QScreenSource

__all__ = '''
SOURCES FILENAME SOURCE OVERWRITE
videoName checkSource checkRecording startRecording
'''.split()

#: What can be recorded: the frames of the camera, or what the screen shows.
SOURCES = ('camera', 'screen')


def videoName(filename: str) -> str:
    '''Return the name of a video, ending in ``.mkv`` if it has no ending.

    Raises
    ------
    ValueError
        If the name has the ending of a format that cannot be written.
    '''
    if filename and not Path(filename).suffix:
        filename = f'{filename}.mkv'
    if filename:
        formats.writerClass(filename)
    return filename


#: The parameters that the tasks that record have in common.
FILENAME = dict(
    name='filename',
    type='filename',
    value='',
    default='',
    check=videoName,
    placeholder='as in the Video tab',
    tip='Empty: the file that the Video tab names, which is a new one in '
        'your data folder for each recording',
)
SOURCE = dict(
    name='source',
    type='list',
    limits=list(SOURCES),
    value='camera',
    default='camera',
    tip='camera: the frames of the camera.  screen: what you see, with the '
        'filters and the traps',
)
OVERWRITE = dict(name='overwrite', type='bool', value=False, default=False)


def checkSource(source: str) -> str:
    '''Return the name of a source, or raise ``ValueError`` if it is none.'''
    if source not in SOURCES:
        raise ValueError(f'source is {" or ".join(SOURCES)}, not {source!r}')
    return source


def _path(dvr: QDVRWidget, files: QSaveFile, filename: str) -> str:
    '''Return the file that a task records to.'''
    return files.path(videoName(filename) or dvr.filename)


def checkRecording(dvr: QDVRWidget,
                   files: QSaveFile,
                   filename: str,
                   overwrite: bool = False) -> None:
    '''Raise if a recording to *filename* could not start.

    Parameters
    ----------
    dvr : QDVRWidget
        The video recorder.
    files : QSaveFile
        The file helper, which knows the data directory.
    filename : str
        The file, as the task has it.
    overwrite : bool
        Whether the file may be replaced.

    Raises
    ------
    ValueError
        If the extension of the file is not one that can be written.
    FileNotFoundError
        If the folder does not exist.
    FileExistsError
        If the file exists and *overwrite* is ``False``.
    '''
    path = Path(_path(dvr, files, filename))
    formats.writerClass(str(path))
    if not path.parent.is_dir():
        raise FileNotFoundError(f'there is no folder {path.parent}')
    if path.exists() and not overwrite:
        raise FileExistsError(f'{path} exists: choose another name, or '
                              'check overwrite to replace it')


def startRecording(dvr: QDVRWidget,
                   files: QSaveFile,
                   filename: str,
                   nframes: int,
                   nskip: int = 1,
                   overwrite: bool = False,
                   screen: QScreenSource | None = None) -> None:
    '''Start recording on the recorder of *dvr*.

    Parameters
    ----------
    dvr : QDVRWidget
        The video recorder.
    files : QSaveFile
        The file helper, which knows the data directory.
    filename : str
        The file to write.  If empty, the file name that the DVR widget
        shows is used; otherwise the widget shows *filename* from now on.
        A name with no extension is given ``.mkv``, and a relative path is
        in the data directory.  It may begin with ``~``, the home
        directory.
    nframes : int
        The number of frames to record.
    nskip : int
        Record every *nskip*-th frame.
    overwrite : bool
        Replace *filename* if it exists.  By default an existing file
        is an error, so that a run cannot destroy an earlier one.
    screen : QScreenSource, optional
        Record this, and not the source of *dvr*, the camera.  The window
        gives the recorder its camera back when the recording ends.

    Raises
    ------
    RuntimeError
        If there is no source to record, a video is playing,
        or a recording is already running.
    ValueError
        If the extension of the file is not one that can be written.
    FileExistsError
        If the file exists and *overwrite* is ``False``.
    '''
    if dvr.isPlaying():
        raise RuntimeError('cannot record while a video is playing')
    if dvr.isRecording():       # another source would end that recording
        raise RuntimeError('a recording is already running')
    path = _path(dvr, files, filename)
    # The recorder says that it records the moment that it starts, and
    # whoever hears it (the file that describes the video) reads the name
    # from the widget, which does not take a new one once it records.
    previous = dvr.filename
    dvr.filename = path
    recorder: Any = dvr.recorder    # takes whatever has frames
    if screen is not None:
        recorder.source = screen
    try:
        recorder.start(path,
                       int(nframes),
                       int(nskip),
                       overwrite=overwrite)
    except Exception:
        dvr.filename = previous
        recorder.source = dvr.source
        raise

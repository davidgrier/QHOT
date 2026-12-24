from QHOT.lib.tasks.qtask import QTask


class Snapshot(QTask):

    '''Save a single video frame to a file.

    Calls ``save.image()`` in ``initialize()`` with the live image of
    the video, which the task manager provides.  Completes immediately
    in a single frame.

    Parameters
    ----------
    filename : str
        Destination path.  If ``''`` (default), a timestamped ``.png``
        file is created in the data directory via
        :meth:`~QHOT.lib.qsavefile.QSaveFile.image`.
    prefix : str
        Prefix for the auto-generated filename when ``filename`` is
        empty.  Default: ``'snapshot'``.
    **kwargs
        Forwarded to :class:`~QHOT.lib.tasks.qtask.QTask`.

    Examples
    --------
    Save the current frame, then move all traps right by 20 pixels::

        manager.register(Snapshot())
        manager.register(MoveTraps(dx=20.))
    '''

    parameters = (
        dict(
            name='filename',
            type='filename',
            value='',
            default='',
            placeholder='<prefix>_<time>.png',
        ),
        dict(name='prefix', type='str', value='snapshot', default='snapshot'),
    )

    def __init__(self,
                 *,
                 filename: str = '',
                 prefix: str = 'snapshot',
                 **kwargs) -> None:
        super().__init__(duration=0, **kwargs)
        self.filename = filename
        self.prefix = prefix

    def initialize(self) -> None:
        filename = self.filename or None
        self.save.image(self.image, filename=filename, prefix=self.prefix)

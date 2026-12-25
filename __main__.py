'''Entry point for ``python -m QHOT``.

Starts the application (:func:`QHOT.qhot.main`), as the command ``qhot``
does, with the same options::

    python -m QHOT [options] [cameraID]

``--help`` describes the options.
'''
from QHOT.qhot import main


if __name__ == '__main__':
    main()

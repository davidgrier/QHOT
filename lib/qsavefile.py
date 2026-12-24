'''Saves the images, data and settings of QHOT in files.'''
import contextlib
import json
import logging
import os
import tomllib
from datetime import datetime
from pathlib import Path
from typing import Any, Protocol

import numpy as np
import numpy.typing as npt
import tomlkit
from qtpy import QtCore, QtWidgets
from pyqtgraph import ImageItem
from QVideo.lib.imagefile import save_image


logger = logging.getLogger(__name__)


class Configurable(Protocol):

    '''Something with a ``settings`` dict that is saved and restored.'''

    @property
    def settings(self) -> dict:
        '''The values to save.'''
        ...

    @settings.setter
    def settings(self, settings: dict) -> None:
        ...


class QSaveFile(QtCore.QObject):

    '''Utility for saving images, JSON files and TOML configuration files.

    Automatically creates a timestamped data directory (``~/data``) and
    a hidden configuration directory (``~/.{parent_classname}``) on
    construction.  A file name may begin with ``~``, the home directory,
    and a relative path is in the data directory, wherever the program was
    started.

    Parameters
    ----------
    parent : QtWidgets.QMainWindow
        The application main window.  Its class name is used to derive
        the configuration directory.
    '''

    #: The extensions of the files that images are saved in.  Both keep
    #: every pixel: an image is data, and a lossy format would change it.
    IMAGE_SUFFIXES = ('.png', '.tif', '.tiff')

    def __init__(self, parent: QtWidgets.QMainWindow) -> None:
        super().__init__(parent)
        self._makeDirs()

    def _makeDirs(self) -> None:
        '''Create data and configuration directories if they do not exist.'''
        classname = type(self.parent()).__name__.lower()
        self.classname = classname
        self.datadir = Path.home() / 'data'
        self.configdir = Path.home() / f'.{classname}'
        self.datadir.mkdir(parents=True, exist_ok=True)
        self.configdir.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def timestamp() -> str:
        '''Return the current date and time as a compact string.'''
        return datetime.now().strftime('%Y%m%d_%H%M%S')

    def path(self, filename: str) -> str:
        '''Return the absolute path that a file name stands for.

        Parameters
        ----------
        filename : str
            A path that may begin with ``~``, the home directory, or be
            relative to the data directory.

        Returns
        -------
        str
            The path: ``~/data/run.mkv`` for ``run.mkv``.
        '''
        return str(self.datadir / os.path.expanduser(filename))

    def filename(self,
                 prefix: str | None = None,
                 suffix: str = '') -> str:
        '''Build a timestamped filename in the data directory.

        Parameters
        ----------
        prefix : str or None
            Leading name component.  Defaults to the parent class name.
        suffix : str
            File extension including the leading dot (e.g. ``'.png'``).
            Default: ``''``.

        Returns
        -------
        str
            Absolute path string of the form
            ``~/data/{prefix}_{timestamp}{suffix}``.  The timestamp has a
            resolution of one second, so a name that is already taken has
            a counter, ``{prefix}_{timestamp}_{n}{suffix}``, and a file
            that is saved does not replace one that was saved a moment
            before.
        '''
        prefix = prefix or self.classname
        stem = f'{prefix}_{self.timestamp()}'
        path = self.datadir / f'{stem}{suffix}'
        n = 0
        while path.exists():
            n += 1
            path = self.datadir / f'{stem}_{n}{suffix}'
        return str(path)

    def configname(self, qobj: object) -> str:
        '''Return the TOML configuration file path for an object.

        Parameters
        ----------
        qobj : object
            Object whose class name determines the filename.

        Returns
        -------
        str
            Absolute path string of the form
            ``~/.{classname}/{QObjectClass}.toml``.
        '''
        path = self.configdir / f'{type(qobj).__name__}.toml'
        return str(path)

    def image(self,
              data: ImageItem | npt.NDArray,
              filename: str | None = None,
              prefix: str = 'qhot') -> str:
        '''Save image data to a file.

        Accepts either a pyqtgraph ``ImageItem`` or an array of pixels in
        row-major order, such as a hologram: ``(height, width)`` for gray,
        ``(height, width, 3)`` for RGB or ``(height, width, 4)`` for
        RGBA.  The file has the pixels of the array, however large the
        image is on the screen.  A gray ``uint16`` image from a camera of
        more than 8 bits is saved with 16 bits, between the levels of the
        ``ImageItem`` that shows it (see
        :func:`~QVideo.lib.imagefile.save_image`).

        Parameters
        ----------
        data : ImageItem or numpy.ndarray
            Image to save.
        filename : str or None
            Destination path, which ends in ``.png``, ``.tif`` or
            ``.tiff`` (:attr:`IMAGE_SUFFIXES`): the formats keep every
            pixel.  If ``None``, a timestamped ``.png`` file is created in
            the data directory.
        prefix : str
            Prefix for the auto-generated filename.  Default: ``'qhot'``.

        Returns
        -------
        str
            Path of the file that was written.

        Raises
        ------
        ValueError
            If the name does not end in one of the extensions above, an
            ``ImageItem`` has no image, or an array is not ``uint8`` or
            ``uint16`` of one of the shapes above.
        OSError
            If the file cannot be written.
        '''
        filename = self.path(
            filename or self.filename(prefix=prefix, suffix='.png'))
        if Path(filename).suffix.lower() not in self.IMAGE_SUFFIXES:
            raise ValueError(
                f'an image is saved as PNG or TIFF, which keep every '
                f'pixel, not as {filename}')
        if isinstance(data, ImageItem):
            if data.image is None:
                raise ValueError('there is no image to save')
            levels: Any = data.levels
            save_image(data.image,
                       filename,
                       None if levels is None
                       else (float(levels[0]), float(levels[1])))
        else:
            save_image(np.asarray(data), filename)
        return filename

    @staticmethod
    def _write(filename: str, text: str) -> None:
        '''Replace the file with the text, or leave the file as it is.

        The text goes to a file beside the destination, which then
        replaces it in one step, so that a disk that fills up or a program
        that is stopped while it writes cannot leave half a file in the
        place of a good one.
        '''
        temporary = f'{filename}.part'
        try:
            with open(temporary, 'w', encoding='utf-8') as f:
                f.write(text)
            os.replace(temporary, filename)
        except BaseException:
            with contextlib.suppress(OSError):
                os.remove(temporary)
            raise

    def writeJson(self,
                  data: object,
                  filename: str | None = None,
                  prefix: str = 'data') -> str:
        '''Write data to a JSON file.

        Parameters
        ----------
        data : object
            What to write: lists, dicts, strings and numbers.
        filename : str or None
            Destination path.  If ``None``, a timestamped ``.json`` file
            is created in the data directory.
        prefix : str
            Prefix for the auto-generated filename.  Default: ``'data'``.

        Returns
        -------
        str
            Path of the file that was written.

        Raises
        ------
        OSError
            If the file cannot be written.
        TypeError
            If the data cannot be written as JSON; a file that is there is
            left as it was.
        '''
        filename = self.path(
            filename or self.filename(prefix=prefix, suffix='.json'))
        self._write(filename, json.dumps(data, indent=2))
        return filename

    def readJson(self, filename: str) -> Any:
        '''Read the data in a JSON file.

        Parameters
        ----------
        filename : str
            Path of the file.

        Returns
        -------
        Any
            What the file holds: whatever ``json.load`` makes of it.

        Raises
        ------
        OSError
            If the file cannot be read.
        ValueError
            If the file is not JSON.
        '''
        with open(self.path(filename), encoding='utf-8') as f:
            return json.load(f)

    def writeToml(self,
                  data: dict,
                  filename: str | None = None,
                  prefix: str = 'data',
                  header: str = '') -> str:
        '''Write a table to a TOML file, which a person can edit.

        Parameters
        ----------
        data : dict
            What to write.  A list of dicts is written as ``[[key]]``
            tables.
        filename : str or None
            Destination path.  If ``None``, a timestamped ``.toml`` file
            is created in the data directory.
        prefix : str
            Prefix for the auto-generated filename.  Default: ``'data'``.
        header : str
            Comment lines at the top of the file, to tell whoever opens it
            what it is.

        Returns
        -------
        str
            Path of the file that was written.

        Raises
        ------
        OSError
            If the file cannot be written.
        '''
        filename = self.path(
            filename or self.filename(prefix=prefix, suffix='.toml'))
        doc = tomlkit.document()
        for line in header.splitlines():
            doc.add(tomlkit.comment(line))
        if header:
            doc.add(tomlkit.nl())
        for key, value in data.items():
            doc[key] = value
        self._write(filename, tomlkit.dumps(doc))
        return filename

    def readToml(self, filename: str) -> dict:
        '''Read the table in a TOML file.

        Parameters
        ----------
        filename : str
            Path of the file.

        Returns
        -------
        dict
            What the file holds.

        Raises
        ------
        OSError
            If the file cannot be read.
        ValueError
            If the file is not TOML; the message says where.
        '''
        with open(self.path(filename), 'rb') as f:
            return tomllib.load(f)

    def toToml(self, qobj: Configurable) -> str:
        '''Save the settings of an object to a TOML configuration file.

        Parameters
        ----------
        qobj : Configurable
            Object whose ``settings`` property will be serialized.

        Returns
        -------
        str
            Path of the configuration file that was written.
        '''
        doc = tomlkit.document()
        doc['settings'] = qobj.settings
        filename = self.configname(qobj)
        self._write(filename, tomlkit.dumps(doc))
        return filename

    def fromToml(self, qobj: Configurable) -> str:
        '''Restore the settings of an object from a TOML configuration file.

        Parameters
        ----------
        qobj : Configurable
            Object whose ``settings`` property will be populated.

        Returns
        -------
        str
            Path of the configuration file that was read, or an empty
            string if there is none or it cannot be used (a file that is
            not TOML, say, or that a person has edited into settings that
            the object refuses): the reason is logged, and the object keeps
            the settings that it has, except any that it took before it
            met the one that it refused.
        '''
        filename = self.configname(qobj)
        try:
            qobj.settings = self.readToml(filename)['settings']
        except FileNotFoundError:
            return ''
        except (OSError, ValueError, TypeError, KeyError) as ex:
            logger.warning(f'Cannot use {filename}: {ex!r}')
            return ''
        return filename

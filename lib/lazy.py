'''Packages that import their Qt classes when they are asked for.

A package of QHOT holds some modules that need Qt and some that do not,
and the hologram engine, which does not, must import without Qt.  A package
that imports all of its classes in ``__init__`` makes the engine pay for the
widgets that it never uses.  :func:`lazy` makes the package import a class
the first time that it is asked for, so ``from QHOT.lib import QSLM`` works
as it did, and ``import QHOT.lib.holograms.reference`` imports no Qt.
'''
from __future__ import annotations

import importlib
import sys
from collections.abc import Callable


__all__ = ['lazy']


def lazy(package: str,
         names: dict[str, str]) -> tuple[Callable, Callable]:
    '''Make a package import some of its names when they are asked for.

    Call it in the ``__init__`` of the package, and assign what it returns
    to ``__getattr__`` and ``__dir__``.

    Parameters
    ----------
    package : str
        Name of the package, ``__name__``.
    names : dict
        The module that holds each name, relative to the package:
        ``{'QSLM': 'qslm', 'build_parser': 'chooser'}``.

    Returns
    -------
    tuple
        The ``__getattr__`` and ``__dir__`` of the package.
    '''
    module = sys.modules[package]

    def __getattr__(name: str):
        if name not in names:
            raise AttributeError(
                f'module {package!r} has no attribute {name!r}')
        source = importlib.import_module(f'.{names[name]}', package)
        value = getattr(source, name)
        module.__dict__[name] = value
        return value

    def __dir__() -> list[str]:
        return sorted(set(module.__dict__) | set(names))

    return __getattr__, __dir__

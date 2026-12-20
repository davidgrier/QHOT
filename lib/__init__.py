from typing import TYPE_CHECKING

from QHOT.lib.lazy import lazy

if TYPE_CHECKING:
    from .chooser import (build_parser, cgh_parser, choose_backend,
                          choose_cgh, choose_slm, configure_logging)
    from .QDocument import QDocument
    from .QFileAction import QFileAction
    from .QImageFile import QImageFile
    from .QJsonDocument import QJsonDocument
    from .QSaveFile import QSaveFile
    from .QSLM import QSLM
    from .QSLMWidget import QSLMWidget
    from .QTomlDocument import QTomlDocument

__all__ = ('QDocument QFileAction QImageFile QJsonDocument QSLM '
           'QSLMWidget QSaveFile QTomlDocument '
           'build_parser cgh_parser choose_backend choose_cgh '
           'choose_slm configure_logging').split()

# The classes import when they are asked for, so that the modules of the
# hologram engine, which need no Qt, import without it (QHOT.lib.lazy).
__getattr__, __dir__ = lazy(__name__, {
    **dict.fromkeys(__all__, 'chooser'),
    **{name: name for name in __all__ if name.startswith('Q')}})

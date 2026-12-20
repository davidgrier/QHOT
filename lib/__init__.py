from typing import TYPE_CHECKING

from QHOT.lib.lazy import lazy

if TYPE_CHECKING:
    from .chooser import (build_parser, cgh_parser, choose_backend,
                          choose_cgh, choose_slm, configure_logging)
    from .qdocument import QDocument
    from .qfileaction import QFileAction
    from .qimagefile import QImageFile
    from .qjsondocument import QJsonDocument
    from .qsavefile import QSaveFile
    from .qslm import QSLM
    from .qslmwidget import QSLMWidget
    from .qtomldocument import QTomlDocument

__all__ = ('QDocument QFileAction QImageFile QJsonDocument QSLM '
           'QSLMWidget QSaveFile QTomlDocument '
           'build_parser cgh_parser choose_backend choose_cgh '
           'choose_slm configure_logging').split()

# The classes import when they are asked for, so that the modules of the
# hologram engine, which need no Qt, import without it (QHOT.lib.lazy).
__getattr__, __dir__ = lazy(__name__, {
    **dict.fromkeys(__all__, 'chooser'),
    **{name: name.lower() for name in __all__ if name.startswith('Q')}})

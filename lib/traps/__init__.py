from typing import TYPE_CHECKING

from QHOT.lib.lazy import lazy
from .trapspec import TrapSpec

if TYPE_CHECKING:
    from .commands import (AddTrapCommand, LockCommand, MoveCommand,
                           RemoveTrapCommand, RotateCommand, WheelCommand)
    from .QTrap import QTrap
    from .QTrapGroup import QTrapGroup
    from .QTrapMenu import QTrapMenu
    from .QTrapOverlay import QTrapOverlay

__all__ = ('TrapSpec QTrap QTrapGroup QTrapOverlay QTrapMenu '
           'AddTrapCommand RemoveTrapCommand '
           'MoveCommand RotateCommand WheelCommand '
           'LockCommand').split()

# A trap is a Qt object, and TrapSpec is not: it imports without Qt.
__getattr__, __dir__ = lazy(__name__, {
    name: ('commands' if name.endswith('Command') else name)
    for name in __all__ if name != 'TrapSpec'})

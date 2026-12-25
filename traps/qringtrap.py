'''A ring of light: the trap with a Bessel profile and a helical phase.'''
from __future__ import annotations

from QHOT.lib.lettersymbol import letterSymbol
from QHOT.lib.traps.qtrap import QTrap


class QRingTrap(QTrap):

    r'''Ring trap.

    Focuses light into a ring of radius ``radius`` using a Bessel-function
    amplitude profile combined with a helical phase ramp.

    The field in the plane of the SLM is
    :math:`J_\ell(R q_r) e^{i \ell \theta}`, normalized so that a ring has
    as much light as a tweezer of the same amplitude.  Here :math:`R` is the
    radius of the ring, :math:`q_r` is the radial wavenumber and
    :math:`\ell` is the topological charge.  This is the Fourier
    transform of a thin ring, and is related to the diffraction-free
    Bessel beam (:cite:p:`durnin1987`).  Holographic ring traps, and the
    other extended shapes that can be projected the same way, are
    described by :cite:t:`curtis2003b` and :cite:t:`roichman2006`.

    Parameters
    ----------
    radius : float
        Radius of the ring [pixels]. Default: 10.
    ell : float
        Topological charge of the ring trap, a whole number.  The field
        of a fraction is that of the nearest one.  Default: 10.
    *args, **kwargs
        Forwarded to ``QTrap``.

    Attributes
    ----------
    radius : float
        Radius of the ring trap [pixels].
    ell : float
        Topological charge of the ring trap.
    '''

    structureParams = ('ell', 'radius')

    def __init__(self,
                 *args,
                 radius: float = 10.,
                 ell: float = 10.,
                 **kwargs) -> None:
        self._radius = float(radius)
        self._ell = float(ell)
        super().__init__(*args, **kwargs)

    def _registerProperties(self) -> None:
        '''Register ``radius`` and ``ell`` as editable properties.'''
        super()._registerProperties()
        self.registerProperty('radius', tooltip=True)
        self.registerProperty('ell', decimals=0, tooltip=True)

    def appearance(self) -> dict:
        '''Return the letter ``O`` as the scatter-plot symbol for this trap.'''
        return {'symbol': letterSymbol('O')}

    @property
    def radius(self) -> float:
        '''Radius of the ring trap [pixels].'''
        return self._radius

    @radius.setter
    def radius(self, radius: float) -> None:
        self._radius = float(radius)
        self.changed.emit()

    @property
    def ell(self) -> float:
        '''Topological charge of the ring trap.'''
        return self._ell

    @ell.setter
    def ell(self, ell: float) -> None:
        self._ell = float(ell)
        self.changed.emit()


if __name__ == '__main__':  # pragma: no cover
    QRingTrap.example()

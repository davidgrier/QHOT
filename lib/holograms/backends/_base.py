'''The algorithm that every backend shares.'''
from __future__ import annotations

from collections import OrderedDict
from collections.abc import Iterable

import numpy as np

from QHOT.lib.traps.structure import structuring_field
from QHOT.lib.traps.trapspec import TrapSpec
from QHOT.lib.hottypes import Hologram
from QHOT.lib.holograms.aberrations import phase as aberration
from QHOT.lib.holograms.optics import Optics, Place
from QHOT.lib.holograms.reference import LIMIT


__all__ = ['Backend']


class Backend:

    r'''Computes holograms, quickly, on some kind of hardware.

    A backend computes what :func:`~QHOT.lib.holograms.reference.hologram`
    states, the phase of the superposition of the fields of the traps,

    .. math::

        \psi(x, y) = \sum_j a_j \, D(x, y; \mathbf r_j) \, S_j(x, y),

    and is tested against it.  It differs from the reference only in using
    the structure of the problem:

    * The displacement :math:`D` of a focus is the product of a phasor for
      each column and a phasor for each row,
      :math:`D = e^{i\varphi_y(y)} e^{i\varphi_x(x)}`.  So the fields of
      :math:`n` plain tweezers, whose structure is 1, add up to one matrix
      product,

      .. math::

          \psi_{mn} = \sum_j Y_{mj} X_{jn}, \qquad
          Y_{mj} = a_j e^{i\varphi_y^{(j)}(y_m)}, \quad
          X_{jn} = e^{i\varphi_x^{(j)}(x_n)},

      which hardware does very much faster than :math:`n` outer products.
    * A trap with a structuring field :math:`S` has the same product times
      a field that does not depend on where the trap is.  Traps that share
      a structure are summed first and the structure multiplies the sum,
      :math:`\psi \leftarrow \psi + S \odot (YX)`.
    * A trap whose aberrations are corrected has one more factor of the same
      kind, which is part of its structure here.  Traps share it if they can
      (:meth:`Optics.place <QHOT.lib.holograms.optics.Optics.place>`).
    * The field of a group is the sum of the fields of its members, each
      with the complex amplitude of the groups that contain it, so the
      groups can be flattened away.

    Nothing is remembered between holograms except the structuring fields,
    which are kept by their value (the kind of trap and its parameters)
    and so cannot go stale.  Corrected ones are kept only while a trap needs
    them, because a trap that moves may need a new one for each hologram.
    There is no cache to invalidate when a trap moves, because a hologram is
    computed from scratch in less time than the old cache took to sum.  What
    the iterations found is kept by the caller, in the ``memory`` of
    :meth:`hologram`.

    A subclass supplies the array operations: :meth:`calibrate`,
    :meth:`zeros`, :meth:`phasors`, :meth:`superpose`, :meth:`scale`,
    :meth:`phaseOnly`, :meth:`project`, :meth:`quantize` and
    :meth:`upload`.  A backend is used by one thread at a time.

    Parameters
    ----------
    cache : int
        Number of structuring fields to keep.  Default: 64.

    See Also
    --------
    QHOT.lib.holograms.reference : The algorithm, stated plainly.
    QHOT.lib.holograms.backends.NumpyBackend : Computes on the CPU.
    QHOT.lib.holograms.backends.NumbaBackend : Computes with numba.
    QHOT.lib.holograms.backends.TorchBackend : Computes with PyTorch.
    QHOT.lib.holograms.backends.CupyBackend : Computes with CuPy.
    '''

    name = 'abstract'

    def __init__(self, cache: int = 64) -> None:
        self.cache = int(cache)
        self._calibration: tuple | None = None
        self._context = None
        self._structures: OrderedDict = OrderedDict()
        self._corrected: dict = {}      # for the traps of the last hologram
        self._needed: set = set()       # those that this hologram uses

    def hologram(self,
                 pattern: Iterable[TrapSpec],
                 optics: Optics,
                 iterations: int = 0,
                 memory: dict | None = None) -> Hologram:
        r'''Return the hologram of a pattern of traps.

        The phase of the superposition :math:`\psi` of the fields of the
        traps, quantized to 8 bits.

        Parameters
        ----------
        pattern : iterable of TrapSpec
            The top-level traps and groups.
        optics : Optics
            The calibration.
        iterations : int
            How often to adjust the amplitudes of the traps, so that each
            gets the light that it should have
            (:func:`~QHOT.lib.holograms.reference.optimize`).  Default: 0,
            the amplitudes as they are designed.
        memory : dict or None
            Where the iterations begin and where they end, which the caller
            keeps from one hologram to the next and this changes.  The
            iterations then go on from those of the last hologram, although
            the traps have moved since, and a few are enough to follow them.
            Start with an empty dict.  Default: ``None``, begin with the
            amplitudes as they are designed.

        Returns
        -------
        Hologram
            The phase of the superposition, as ``uint8``.
        '''
        context = self._context_for(optics)
        self._needed.clear()
        units = [unit for top in pattern for unit in top.units()]
        terms = self._terms(units, context, optics)
        for key in self._corrected.keys() - self._needed:
            del self._corrected[key]
        factors = None
        if iterations > 0:
            factors = self.recall(units, memory or {})
            power = np.array([self._power(unit, context, optics)
                              for unit in units])
            for _ in range(iterations):
                psi = self._superposition(context, terms, factors)
                psi = self.phaseOnly(psi)
                overlaps = self._overlaps(psi, terms, len(units))
                factors = self._adjust(factors, overlaps, power)
            if memory is not None:
                self._remember(units, factors, memory)
        return self.quantize(self._superposition(context, terms, factors))

    @staticmethod
    def _design(unit: TrapSpec) -> tuple:
        '''Return what a trap is known by when it moves: its kind, amplitude
        and phase, and for a composite those of its members.'''
        return tuple((spec.kind, amplitude)
                     for spec, amplitude in unit.components())

    def recall(self, units: list[TrapSpec], memory: dict) -> np.ndarray:
        '''Return what the amplitude of each unit was multiplied by, in the
        last hologram that was made with a memory.

        It is 1 for a trap that was not there.  Traps of the same design
        are taken in the order that they had.
        '''
        known = {design: iter(found) for design, found in memory.items()}
        return np.array([next(known.get(self._design(unit), iter(())), 1.)
                         for unit in units], dtype=complex)

    def _remember(self,
                  units: list[TrapSpec],
                  factors: np.ndarray,
                  memory: dict) -> None:
        '''Keep the factors of these units, and of no others.'''
        memory.clear()
        for unit, factor in zip(units, factors, strict=True):
            memory.setdefault(self._design(unit), []).append(factor)

    def _terms(self,
               units: list[TrapSpec],
               context,
               optics: Optics) -> list[tuple]:
        '''Sort the traps into terms, which share a structuring field.

        Parameters
        ----------
        units : list of TrapSpec
            What is a trap in its own right: a trap or a composite.

        Returns
        -------
        list of tuple
            For each structuring field: the phasors of the traps that have
            it, the field (``None`` for plain tweezers), and for each of
            the traps the index of its unit.
        '''
        families: dict = {}
        for n, unit in enumerate(units):
            for spec, amplitude in unit.components():
                key = (spec.kind, spec.params, optics.place(spec.r))
                if self._structure(key, optics) is None:
                    key = None
                positions, amplitudes, indexes = families.setdefault(
                    key, ([], [], []))
                positions.append(spec.r)
                amplitudes.append(amplitude)
                indexes.append(n)
        terms = []
        for key, (positions, amplitudes, indexes) in families.items():
            r = optics.toSLM(np.array(positions, dtype=float))
            a = np.array(amplitudes, dtype=complex)
            structure = None if key is None else self._structure(key, optics)
            terms.append((self.phasors(context, r, a),
                          structure,
                          np.array(indexes)))
        return terms

    def _superposition(self,
                       context,
                       terms: list[tuple],
                       factors: np.ndarray | None = None):
        '''Return the sum of the designed fields of the units, each times
        its factor if there are factors.'''
        psi = self.zeros(context)
        for phasors, structure, indexes in terms:
            fields = (phasors if factors is None
                      else self.scale(phasors, factors[indexes]))
            psi = self.superpose(psi, fields, structure)
        return psi

    def _overlaps(self, psi, terms: list[tuple], count: int) -> np.ndarray:
        '''Return the overlap of the designed field of each unit with a field.

        That of a composite is the sum of those of its members.
        '''
        overlaps = np.zeros(count, dtype=complex)
        for phasors, structure, indexes in terms:
            np.add.at(overlaps, indexes, self.project(psi, phasors, structure))
        return overlaps

    def _power(self, unit: TrapSpec, context, optics: Optics) -> float:
        '''Return the mean square of the designed field of a unit.

        For a trap it is the square of the amplitude.  The members of a
        composite interfere, so its field is computed.
        '''
        if not unit.isGroup:
            return abs(unit.amplitude)**2
        terms = self._terms([unit], context, optics)
        psi = self._superposition(context, terms)
        return self._overlaps(psi, terms, 1)[0].real

    @staticmethod
    def _adjust(factors: np.ndarray,
                overlaps: np.ndarray,
                power: np.ndarray) -> np.ndarray:
        r'''Return better factors for the designed fields of the units.

        This is the step of :func:`~QHOT.lib.holograms.reference.optimize`.
        The overlap of a designed field :math:`a_j D_j S_j` is
        :math:`a_j^{*} V_j`, so its phase is the change of phase from the
        design, and its size over the power :math:`|a_j|^2` is
        :math:`|V_j| / A_j`.  The size of a factor is the weight :math:`w_j`.
        '''
        lit = (power > 0.) & (np.abs(overlaps) > 0.)
        if not lit.any():
            return factors
        weight = np.abs(factors[lit]) * power[lit] / np.abs(overlaps[lit])
        weight = np.clip(weight / weight.mean(), 1. / LIMIT, LIMIT)
        factors = factors.copy()
        factors[lit] = weight * np.exp(1j * np.angle(overlaps[lit]))
        return factors

    def _context_for(self, optics: Optics):
        '''Return what the backend keeps of the optics, remaking it only
        when the calibration has changed.'''
        calibration = tuple(optics.settings.items())
        if calibration != self._calibration:
            self._context = self.calibrate(optics)
            self._calibration = calibration
            self._structures.clear()
            self._corrected.clear()
        return self._context

    def _structure(self, key: tuple, optics: Optics):
        '''Return the structuring field for ``(kind, params, place)``.

        The function of the kind of the trap makes it, once, from the
        geometry and the parameters.  A trap that has a place has the
        correction for that place as well.  ``None`` means that the trap has
        neither.
        '''
        kind, params, place = key
        if place is None:
            return self._uncorrected((kind, params), optics)
        self._needed.add(key)
        if key not in self._corrected:
            field = self._uncorrected((kind, params), optics)
            mask = self.correction(optics, place)
            self._corrected[key] = mask if field is None else field * mask
        return self._corrected[key]

    def _uncorrected(self, key: tuple, optics: Optics):
        '''Return the structuring field for ``(kind, params)``.'''
        if key in self._structures:
            self._structures.move_to_end(key)
            return self._structures[key]
        kind, params = key
        field = structuring_field(kind, optics.geometry, **dict(params))
        value = None if field is None else self.upload(np.asarray(field))
        self._structures[key] = value
        while len(self._structures) > self.cache:
            self._structures.popitem(last=False)
        return value

    def correction(self, optics: Optics, place: Place):
        '''Return the correction of a trap, as :meth:`upload` returns a field.

        This makes it with NumPy, in single precision.  A backend for a GPU
        makes it there.

        Parameters
        ----------
        optics : Optics
            The calibration.
        place : tuple[float, float, float]
            What the correction depends on (:meth:`Optics.place
            <QHOT.lib.holograms.optics.Optics.place>`).
        '''
        phase = aberration(optics,
                           place,
                           optics.px[np.newaxis, :].astype(np.float32),
                           optics.py[:, np.newaxis].astype(np.float32))
        mask = np.empty(phase.shape, dtype=np.complex64)
        mask.real, mask.imag = np.cos(phase), np.sin(phase)
        return self.upload(mask)

    # The array operations that a backend provides.

    def calibrate(self, optics: Optics):
        r'''Return the coordinates of the optics that this backend needs.

        These are the vectors of the phase gradients along :math:`x` and
        :math:`y` and of the squares of the coordinates, in the form that
        this backend computes with.  They are made again only when the
        calibration changes.

        Parameters
        ----------
        optics : Optics
            The calibration.
        '''
        raise NotImplementedError

    def zeros(self, context):
        '''Return a field with no light in it.

        Parameters
        ----------
        context
            What :meth:`calibrate` returned.
        '''
        raise NotImplementedError

    def phasors(self,
                context,
                positions: np.ndarray,
                amplitudes: np.ndarray):
        r'''Return the phasors of :math:`n` traps, amplitudes included.

        The field of the traps is the product of two matrices: :math:`Y`,
        with a row for each row of the hologram and a column for each
        trap, and :math:`X`, with a row for each trap and a column for
        each column of the hologram,

        .. math::

            Y_{mj} = a_j \, e^{i\varphi_y^{(j)}(y_m)}, \qquad
            X_{jn} = e^{i\varphi_x^{(j)}(x_n)}.

        They are returned as a pair, so that :meth:`superpose` can choose
        how to multiply them.

        Parameters
        ----------
        context
            What :meth:`calibrate` returned.
        positions : np.ndarray
            Positions of the traps in the SLM plane, shape ``(n, 3)``.
        amplitudes : np.ndarray
            Complex amplitude :math:`a_j` of each trap, shape ``(n,)``.

        Returns
        -------
        tuple
            :math:`(Y, X)`, in the form that this backend computes with.
        '''
        raise NotImplementedError

    def superpose(self, psi, phasors, structure=None):
        r'''Add the field of some traps to the field.

        .. math::

            \psi \leftarrow \psi + S \odot (Y X),

        or :math:`\psi + YX` if there is no structure.  It does this in as
        few passes over the arrays as the hardware allows, and may change
        ``psi`` in place.

        Parameters
        ----------
        psi
            The field so far.
        phasors
            What :meth:`phasors` returned.
        structure
            The structuring field :math:`S`, as :meth:`upload` returned
            it, or ``None``.

        Returns
        -------
        The new field.
        '''
        raise NotImplementedError

    def scale(self, phasors, factors: np.ndarray):
        '''Return the phasors of the traps, each times a factor.

        Parameters
        ----------
        phasors
            What :meth:`phasors` returned.  It is not changed.
        factors : np.ndarray
            A complex factor for each trap, shape ``(n,)``.
        '''
        raise NotImplementedError

    def phaseOnly(self, psi):
        r'''Return :math:`e^{i \arg \psi}`, what the SLM keeps of a field.

        Parameters
        ----------
        psi
            The field, which may be changed in place.
        '''
        raise NotImplementedError

    def project(self, psi, phasors, structure=None) -> np.ndarray:
        r'''Return the overlap of each of some traps with a field.

        .. math::

            v_j = \frac{1}{N} \sum_{mn}
                \left(Y_{mj} X_{jn} S_{mn}\right)^{*} \psi_{mn},

        for the :math:`N` pixels of the hologram.  This is the reverse of
        :meth:`superpose`, and is a matrix product too.

        Parameters
        ----------
        psi
            The field.
        phasors
            What :meth:`phasors` returned.
        structure
            The structuring field :math:`S`, as :meth:`upload` returned
            it, or ``None``.

        Returns
        -------
        np.ndarray
            A complex number for each trap, on the host.
        '''
        raise NotImplementedError

    def quantize(self, psi) -> Hologram:
        r'''Return the phase of a field as 8-bit integers on the host.

        Parameters
        ----------
        psi
            The field.

        Returns
        -------
        Hologram
            :math:`\operatorname{trunc}(128 \arg\psi / \pi + 127)`, as
            ``uint8``: the phase in levels of :math:`\pi/128`, with the
            fraction dropped, as in
            :func:`~QHOT.lib.holograms.reference.quantize`.
        '''
        raise NotImplementedError

    def upload(self, field: np.ndarray):
        '''Return a structuring field in the form that this backend
        computes with.

        Parameters
        ----------
        field : np.ndarray
            A complex array made on the host.
        '''
        raise NotImplementedError

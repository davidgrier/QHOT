'''Parameter tree for the calibration of a hologram computation.'''
from collections.abc import KeysView
import logging

from qtpy import QtCore
from pyqtgraph.parametertree import Parameter, ParameterTree

from QHOT.lib.holograms.qcgh import QCGH
from QHOT.lib.holograms.optics import Optics


logger = logging.getLogger(__name__)

#: The limits of a quantity that the calibration divides by: not zero.
POSITIVE = (1e-6, None)


class QCGHTree(ParameterTree):

    '''Parameter tree widget for editing CGH calibration settings.

    Displays all CGH calibration parameters grouped by subsystem
    (instrument, SLM, camera, optimization, aberrations) and synchronizes
    changes bidirectionally with a connected ``CGH`` instance.

    Parameters
    ----------
    cgh : CGH or None
        The hologram computation object to synchronize with.
        Can be changed at runtime via the ``cgh`` property.
    *args, **kwargs
        Forwarded to ``ParameterTree``.

    Attributes
    ----------
    cgh : CGH or None
        The currently connected CGH instance.
    settings : dict[str, object]
        Current values of all parameters, keyed by parameter name.
    properties : KeysView[str]
        Names of all registered parameters.
    '''

    def __init__(self, *args, cgh: QCGH | None = None, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self._cgh: QCGH | None = cgh
        self._setupUi()
        self._connectSignals()
        self.updateTree()

    def _setupUi(self) -> None:
        '''Build the parameter tree and index all leaf parameters.'''
        self.tree = self._description()
        self.setParameters(self.tree, showTop=False)
        self._parameters = self._getParameters(self.tree)

    def _connectSignals(self) -> None:
        '''Connect tree state changes to CGH updates.'''
        self.tree.sigTreeStateChanged.connect(self.updateCGH)

    @staticmethod
    def _float(name: str, **options) -> dict:
        '''Describe a float parameter whose default is that of ``Optics``.'''
        value = getattr(Optics(), name)
        return {'name': name, 'type': 'float', 'value': value,
                'default': value, **options}

    @staticmethod
    def _switch(name: str) -> dict:
        '''Describe a switch whose default is that of ``Optics``.'''
        value = getattr(Optics(), name)
        return dict(name=name, type='bool', value=value, default=value)

    def _description(self) -> Parameter:
        '''Return the parameter tree description for all CGH settings.'''
        number = self._float
        instrument = dict(name='instrument', type='group', children=[
            number('wavelength', decimals=4, suffix='μm', limits=POSITIVE),
            number('n_m', decimals=4, limits=POSITIVE),
            number('magnification', suffix='×', limits=POSITIVE),
            number('focallength', suffix='μm', limits=POSITIVE),
            number('camerapitch', suffix='μm', limits=POSITIVE),
            number('slmpitch', suffix='μm', limits=POSITIVE),
            number('splay')])
        slm = dict(name='SLM', type='group', children=[
            number('xs', suffix='phixels'),
            number('ys', suffix='phixels'),
            number('phis', suffix='°'),
            number('scale', limits=POSITIVE)])
        camera = dict(name='camera', type='group', children=[
            number('xc', suffix='pixels'),
            number('yc', suffix='pixels'),
            number('zc', suffix='pixels'),
            number('thetac', suffix='°')])
        optimization = dict(name='optimization', type='group', children=[
            dict(name='iterations',
                 type='int',
                 value=0,
                 default=0,
                 limits=(0, 100))])
        # A step is about a tenth of a wave at the edge of the pupil and of
        # the field.  The coefficients differ so much because positions are
        # measured in wavelengths.
        aberrations = dict(name='aberrations', type='group', children=[
            self._switch('exactlens'),
            self._switch('correct'),
            number('spherical', decimals=4, step=0.01, suffix='λ'),
            number('dspherical', decimals=4, step=0.001, suffix='λ/μm'),
            number('coma', decimals=4, step=1e-3, suffix='λ'),
            number('astigmatism', decimals=4, step=1e-4, suffix='λ'),
            number('fieldcurvature', decimals=4, step=1e-4, suffix='λ'),
            number('distortion', decimals=4, step=1e-5, suffix='λ'),
            number('xa', suffix='pixels'),
            number('ya', suffix='pixels')])
        return Parameter.create(
            name='params',
            type='group',
            children=[instrument, slm, camera, optimization, aberrations],
        )

    def _getParameters(self, parameter: Parameter) -> dict[str, Parameter]:
        '''Recursively index all leaf parameters by name.

        Parameters
        ----------
        parameter : Parameter
            Root of the subtree to index.

        Returns
        -------
        dict[str, Parameter]
            Flat mapping of parameter name to ``Parameter`` object.
        '''
        parameters: dict[str, Parameter] = {}
        for child in parameter.children():
            if child.hasChildren():
                parameters.update(self._getParameters(child))
            else:
                parameters[child.name()] = child
        return parameters

    @property
    def cgh(self) -> QCGH | None:
        '''The currently connected CGH instance.'''
        return self._cgh

    @cgh.setter
    def cgh(self, cgh: QCGH | None) -> None:
        if cgh is self._cgh:
            return
        self._cgh = cgh
        self.updateTree()

    def get(self, key: str, default: object = None) -> object:
        '''Return the current value of a parameter by name.

        Parameters
        ----------
        key : str
            Parameter name.
        default : object
            Value to return if the key is not found. Default: ``None``.

        Returns
        -------
        object
            Current parameter value, or ``default`` if not found.
        '''
        if key in self._parameters:
            return self._parameters[key].value()
        return default

    def set(self, key: str, value: object) -> None:
        '''Set the value of a parameter by name.

        Parameters
        ----------
        key : str
            Parameter name.
        value : object
            New value to assign.
        '''
        if key in self._parameters:
            self._parameters[key].setValue(value)
        else:
            logger.warning(f'unknown parameter: {key}')

    @property
    def properties(self) -> KeysView[str]:
        '''Names of all registered parameters.'''
        return self._parameters.keys()

    @property
    def settings(self) -> dict[str, object]:
        '''Current values of all parameters as a dict.'''
        return {p: self.get(p) for p in self.properties}

    @settings.setter
    def settings(self, settings: dict[str, object]) -> None:
        '''Set multiple parameters at once without triggering per-change
        CGH updates.

        Uses ``treeChangeBlocker`` to suppress ``sigTreeStateChanged``
        for the duration of the batch, so ``updateCGH`` (and any other
        connected slots) fire only once after all values are applied.
        '''
        with self.tree.treeChangeBlocker():
            for key, value in settings.items():
                self.set(key, value)

    @QtCore.Slot(object, object)
    def updateCGH(self, tree: Parameter, changes: list) -> None:
        '''Slot called when any parameter value changes.

        Applies the changed value to the connected CGH instance if the
        parameter name matches a known CGH field.

        Parameters
        ----------
        tree : Parameter
            The parameter tree (unused).
        changes : list[tuple[Parameter, str, object]]
            List of ``(param, change, value)`` tuples emitted by
            ``sigTreeStateChanged``.
        '''
        if self._cgh is None:
            return
        for param, change, value in changes:
            if change == 'value':
                key = param.name()
                if key in self._cgh.properties:
                    setattr(self._cgh, key, value)
                else:
                    logger.warning(f'CGH has no field: {key}')

    def updateTree(self) -> None:
        '''Populate the tree with the current CGH settings.

        Only parameters that have a corresponding tree entry are applied;
        CGH fields with no tree representation (e.g. ``shape``) are
        silently skipped.  The settings become the defaults of the tree
        (right-click, Default): a CGH starts with the defaults for the SLM
        and the camera of the instrument.
        '''
        if self._cgh is not None:
            self.settings = {k: v for k, v in self._cgh.settings.items()
                             if k in self._parameters}
            for parameter in self._parameters.values():
                parameter.setDefault(parameter.value())

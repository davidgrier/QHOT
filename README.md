# QHOT

[![PyPI version](https://img.shields.io/pypi/v/QHOT.svg)](https://pypi.org/project/QHOT/)
[![Python versions](https://img.shields.io/pypi/pyversions/QHOT.svg)](https://pypi.org/project/QHOT/)
[![Tests](https://github.com/davidgrier/QHOT/actions/workflows/tests.yml/badge.svg)](https://github.com/davidgrier/QHOT/actions/workflows/tests.yml)
[![Documentation](https://readthedocs.org/projects/qhot/badge/?version=latest)](https://qhot.readthedocs.io/en/latest/)
[![License](https://img.shields.io/github/license/davidgrier/QHOT.svg)](LICENSE)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.19254265.svg)](https://doi.org/10.5281/zenodo.19254265)

![The QHOT window on a 1080p display: holograms of colloidal spheres on the video screen, with optical traps on seven of them, and the Video tab beside it with the recorder, the controls of a GenICam camera and the filter rack](https://raw.githubusercontent.com/davidgrier/QHOT/main/docs/_static/screenshot.png)

*The QHOT window on a simulated video frame: holograms of colloidal spheres,
computed with [pylorenzmie](https://github.com/davidgrier/pylorenzmie), with
traps on seven of them at heights from 35 to 180 pixels, so that the markers
differ in size.  The Video tab shows the recorder, the controls of a
simulated GenICam camera and the filter rack, with Sample and Hold on.*

**QHOT** is a Python application for holographic optical trapping — controlling
spatial light modulators (SLMs) to create, move, and reconfigure optical traps
in real time using a live camera feed.

## Features

- **Move traps by hand.**  Add, drag, group, turn and lock traps on the live
  video, in three dimensions, with undo and redo.
- **Many kinds of trap.**  Tweezers, optical vortices, ring traps, arrays, and
  text written in tweezers.
- **Even traps.**  QHOT can optimize the hologram as you work, so that each
  trap gets the light that its amplitude asks for.
- **Fast holograms**, on an Apple or NVIDIA GPU or on all the cores of the
  CPU.
- **Automation.**  A queue of tasks adds and moves traps, records and takes
  pictures, frame by frame.
- **Recordings that say how they were made.**  A file beside each video has the
  settings of the camera, the calibration and the traps.
- **Filters for the live video**: smoothing, edges, color channels, and removal
  of the background.
- **Share the video.**  Visitors watch on their phones by scanning a QR code, and
  a tablet can move the traps by touch.

## Requirements

- Python 3.11+
- A Qt binding: PyQt6 (the one QHOT runs on) or PyQt5 ≥ 5.15 (not 5.15.12,
  which crashes when the program starts)
- qtpy ≥ 2.0
- pyqtgraph ≥ 0.13
- numpy ≥ 1.24
- tomlkit ≥ 0.11
- QVideo ≥ 4.38.0

## Tested hardware

QHOT has been demonstrated to work correctly on hardware: it controlled a
Holoeye Pluto spatial light modulator attached as the secondary display of
an Ubuntu system with an NVIDIA graphics card.

## Installation

```bash
pip install "QHOT[pyqt6]"   # or QHOT[pyqt5]
```

Holograms are computed by a backend.  The default needs nothing more than
NumPy, and each of these is faster, so install the one that suits the
machine:

```bash
pip install "QHOT[torch]"   # PyTorch: Apple GPU, NVIDIA GPU, or all cores
pip install "QHOT[numba]"   # numba: compiled, all the cores of the CPU
```

QHOT uses PyTorch if it is installed, then numba, then NumPy.  Choose one
on the command line with `-t`, `-j` or `-n`.

QHOT does not install a Qt binding by default: choose one with an extra, or
install one yourself.

Or for development:

```bash
git clone https://github.com/davidgrier/QHOT.git
cd QHOT
pip install -e ".[pyqt6]"
```

## Usage

[First session](https://qhot.readthedocs.io/en/latest/first_session.html) is a
tour with a simulated camera, for which you need no instrument.

```bash
qhot
```

The flags of the command line choose the camera, the hologram backend and
the SLM:

| Flag | Chooses |
|---|---|
| `-g` | any GenICam camera (preferred: no vendor SDK) |
| `-f` | a FLIR camera through the Spinnaker SDK |
| `-c`, `-p` | an OpenCV camera, a Raspberry Pi camera |
| `-t`, `-j`, `-n`, `-u` | the hologram backend: PyTorch, numba, NumPy, CuPy |
| `-s` | the SLM window on the primary screen, even with a second screen |
| `--log-level LEVEL` | show the log messages of QHOT and QVideo at this level and above (`DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL`) |

A number or a part of its name after the flag says which camera, as in
`qhot -c C920`; without one, the first camera opens.
With no camera flag, QHOT shows a simulated camera.  `qhot -h` lists them
all, and `qhot --version` says which versions of QHOT and QVideo are
installed.

`python -m QHOT` does the same, with the same flags: use it to choose the
Python that QHOT runs in, or if the command `qhot` is not found.

Or from Python:

```python
from QHOT.qhot import main
main()
```

## Trap types

| Class | Description |
|---|---|
| `QTweezer` | Single Gaussian tweezer |
| `QVortex` | Laguerre-Gaussian vortex beam |
| `QRingTrap` | Ring-shaped optical trap |
| `QTrapArray` | Rectangular grid of tweezers with optional mask and position jitter (`fuzz`, reproducible with a `seed`) |
| `QLetterArray` | Single dot-matrix character (A-Z, a-z, 0-9) rendered as tweezers |
| `QTextArray` | String of `QLetterArray` characters |

## Project structure

```
QHOT/
├── qhot.py           — Main window and command line
├── QHOT.ui           — Layout of the window (Qt Designer)
├── lib/              — Framework: the screen, the SLM window, files
│   ├── holograms/    — Hologram computation and calibration
│   ├── tasks/        — The task manager and its widgets
│   └── traps/        — Trap base classes and overlay
├── traps/            — One module for each kind of trap
├── tasks/            — One module for each kind of task
├── help/             — The manual in the Help tab
├── docs/             — The documentation on Read the Docs
└── tests/            — Unit tests
```

## References

- E. R. Dufresne and D. G. Grier, "Optical tweezer arrays and optical substrates
  created with diffractive optics," *Rev. Sci. Instrum.* **69**, 1974 (1998).
  https://doi.org/10.1063/1.1148883
- J. Liesener, M. Reicherter, T. Haist, and H. J. Tiziani, "Multi-functional
  optical tweezers using computer-generated holograms," *Opt. Commun.*
  **185**, 77 (2000). https://doi.org/10.1016/S0030-4018(00)00990-1
- J. E. Curtis, B. A. Koss, and D. G. Grier, "Dynamic holographic optical
  tweezers," *Opt. Commun.* **207**, 169 (2002).
  https://doi.org/10.1016/S0030-4018(02)01524-9
- D. G. Grier, "A revolution in optical manipulation," *Nature* **424**,
  810 (2003). https://doi.org/10.1038/nature01935
- R. W. Bowman, G. Gibson, D. Carberry, L. Picco, M. Miles, and M. J. Padgett,
  "iTweezers: optical micromanipulation controlled by an Apple iPad,"
  *J. Opt.* **13**, 044002 (2011).
  https://doi.org/10.1088/2040-8978/13/4/044002

## Authors

David G. Grier ([@davidgrier](https://github.com/davidgrier)) and
Sarah Odeh ([@odesmodes](https://github.com/odesmodes)).

## Acknowledgments
This project is maintained with support from the National Science Foundation of the United States under Award Number DMR-2428983.

## License

See [LICENSE](LICENSE).

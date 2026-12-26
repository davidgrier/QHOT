# QHOT: open work

What is left to do.  What was done is in [CHANGELOG.md](CHANGELOG.md) and the
history of the repository.  When an item is finished, delete it.

---

## Checks that need the instrument or a person

- [ ] **Version 2.9 on the instrument.**  Write down `xs`, `ys`, `xc` and `yc`
      first, then check:
  - [ ] Traps land on their markers, also one that is far from both axes, and
        those of a rotated array.
  - [ ] A trap does not drift sideways when its z changes.
  - [ ] A ring beside a tweezer, both with amplitude 1, looks reasonable: the
        same light in all, so the ring is dimmer at each point.
  - [ ] A large array is more even with `iterations` at 10 than at 0, and the
        particles stay trapped while it refines and while it is dragged.
  - [ ] Dragging is smooth at the full size of the SLM (1920 x 1080).  With
        vortices and rings, compare the numba and PyTorch backends.
  - [ ] A full task queue runs from start to finish.
- [ ] **Share the video**: rehearse with several phones.  Does the Wi-Fi let them
      reach the computer and carry the traffic (2 to 7 Mb/s for each phone)?
      Is dragging still smooth while the video is shared?
- [ ] **Control from a tablet**, with particles: do they follow a finger at
      `QTouchControl.speed` (500 pixels per second)?  If not, lower it.  Then
      decide about encryption: it works on plain http, so somebody on the same
      network could take over the traps.
- [ ] **Correction of aberrations** (CGH tab, off by default):
  - [ ] The momentum of a pixel is right only if the calibration is: check that
        `Optics.px` and `py` reach the numerical aperture of the objective at
        the edge of its pupil.
  - [ ] With `exactlens`, a trap away from the focal plane is stiffer along
        z, and how far it moves in z.
  - [ ] Find `spherical` from the stiffness of a trap along z, by tracking a
        particle in three dimensions with pylorenzmie.  The lateral stiffness
        will not do: it is insensitive to moderate aberrations (Roichman et
        al., 2006, https://doi.org/10.1364/AO.45.003425).
- [ ] **`CupyBackend` on an NVIDIA GPU.**  It is tested only against a NumPy
      stand-in, so it is never chosen automatically.

---

## Documentation

- [ ] **How to calibrate**: a page of `help/` that takes a new user through
      the CGH tab, step by step.

---

## Ideas

Nobody is waiting for these.  Build one when somebody needs it.

**Holograms**

- Optimize a static pattern by direct binary search (Polin et al., 2005,
  https://doi.org/10.1364/OPEX.13.005831), which is too slow to follow the
  mouse, if the iterations of the backends are not good enough.
- Bessel and Laguerre-Gaussian traps.
- For many structured traps, compute again only those that changed.

**Traps**

- Rotate a group in three dimensions.
- Copy and paste a group.
- Give positions in micrometers.
- On the tablet: pinch to change z, and a signal when a particle is lost,
  which the finger hides.

**Tasks**

- Motion: along a circle or a spiral, rotation of a group, a change from one
  pattern to another, assembly of a pattern without collisions.
- Measurement: bring two traps together or apart at a set rate, the stiffness
  of a trap from Brownian motion, the speed at which a particle escapes.
- Show a hologram that was computed in advance.

**With other projects**

- Find particles in the video, and trap them (QVideo).
- Track and characterize the trapped particles, and move the traps by the
  result (pylorenzmie).
- Coordinate the traps with stages, shutters and lasers (QInstrument).

**Records**

- Write the trajectories of the traps beside a video, for analysis.
- A file of settings for each instrument, chosen when the program starts.

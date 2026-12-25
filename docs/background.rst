Holographic optical trapping
============================

This page describes the ideas that QHOT puts to work, and where to find
them in the code.  The sources are cited with their DOIs in the
:doc:`references`.

Optical tweezers
----------------

A single tightly focused beam of light can hold a small dielectric
particle near its focus, because the gradient of the light's intensity
pulls the particle toward the brightest point.  This single-beam gradient
force trap, the *optical tweezer*, was demonstrated by
:cite:t:`ashkin1986`.  Its discovery was the subject of Arthur Ashkin's
share of the 2018 Nobel Prize in Physics, awarded "for the optical
tweezers and their application to biological systems"
(`The Nobel Prize in Physics 2018
<https://www.nobelprize.org/prizes/physics/2018/summary/>`_).  In QHOT a plain focused beam is a
:class:`~QHOT.traps.qtweezer.QTweezer`.

Holographic optical trapping
----------------------------

*Holographic optical trapping* divides one laser beam into many
independently controllable traps by imposing a computed phase pattern
on the beam's wavefront before it is focused by the objective lens.
:cite:t:`dufresne1998` introduced the idea of using a
diffractive optical element to project an
array of optical tweezers from a single beam, and :cite:t:`dufresne2001`
made the pattern *dynamic* with a spatial light modulator (SLM) addressed
by a computer-generated hologram.  Reviews of the field are given by
:cite:t:`grier2003` and :cite:t:`grier2006`, and, from the broader
perspective of optical micromanipulation, by :cite:t:`padgett2011` and
:cite:t:`dholakia2011`.  Liquid-crystal displays were also used to
write holograms for optical trapping by :cite:t:`reicherter1999` and
:cite:t:`liesener2000`.

The phase-only hologram
-----------------------

An SLM changes only the phase of the light.  The field that creates a
set of traps is a superposition of the field that creates each trap.  The
hologram is the phase of that sum, and the variations of its amplitude,
which the SLM cannot make, are discarded, as in the *kinoform* of
:cite:t:`lesem1969`.  This is the algorithm that
:mod:`QHOT.lib.holograms.reference` states as plainly as possible, and that
the backends in :mod:`QHOT.lib.holograms.backends` carry out.

The superposition of the fields of separate traps was used for optical
tweezers by :cite:t:`liesener2000`.  :cite:t:`curtis2002` generalized it to
traps of different kinds anywhere in three dimensions, each with a kernel
of its own, and made it the starting point of a search for a better hologram.
It is also known as the algorithm of *gratings and lenses*
(:cite:p:`leach2006`), or of *prisms and lenses*, after the phases that
move a trap across the field of view and along the axis.

Moving a trap across the field of view involves multiplying
its field by a phase ramp. Moving it along the optical axis involves
adding a quadratic term to the phase of the complex field
(:cite:p:`dufresne2001`). Both are described by
:class:`~QHOT.lib.holograms.optics.Optics`.

What superposition leaves out
-----------------------------

Discarding the amplitude has a price.  Some of the light goes astray, into
*ghost* traps above all, and the traps are not exactly as bright as they
were designed to be.  Both are worst for a regular array of traps that have
the same phase, whose fields add up in a few places on the SLM and cancel in
the rest.  Random relative phases do much better (:cite:p:`polin2005`), so a
new trap in QHOT has a random phase.

The phases of the traps do not matter to the particles that they hold, so
they can be chosen to improve the hologram.  Starting from the
superposition, :cite:t:`curtis2002` adjust them by iteration, in the manner of
Gerchberg and Saxton, and calculate the light only at the traps;
:cite:t:`dileonardo2007` also adjust the weight of each trap until all are as
bright as they should be.  :cite:t:`polin2005` change the hologram itself, a
pixel at a time.

QHOT can do the same with weights and phases, if ``iterations`` in the CGH tab
is not 0.  In place of the light at a point it uses the light in the mode of
each trap, as Curtis and Polin and their coauthors do for vortices, so it works
for traps of every kind (:func:`~QHOT.lib.holograms.reference.optimize`).
Efficiency improves for regular arrays above all; for an irregular pattern the
gain is that each trap is as bright as it should be.

Aberrations
-----------

The sharper the focus, the stronger the trap, and the aberrations of the optical
train blur it.  A hologram can make up for them (:cite:p:`cizmar2010`), because
the SLM is conjugate to the back focal plane of the objective and each of its
pixels controls the light that travels in one direction.
:cite:t:`gronert2026` describe the aberrations of an instrument by a few
operators, each with one coefficient, and QHOT applies their inverses.  In the
plane of the SLM they are phases, which :mod:`QHOT.lib.holograms.aberrations`
states.  Spherical aberration is the same for all traps.  Coma, astigmatism,
field curvature and distortion depend on where the rays of a trap cross the
focal plane, and so on the position of the trap and on its depth.

Moving a trap along the axis with the phase of a thin lens is itself a source
of spherical aberration, which the exact phase of a lens avoids.  Both
corrections are off by default, and are turned on in the CGH tab.

Structured traps
----------------

The phase profile of a trapping beam can also shape its focus.
A helical phase
:math:`e^{i\ell\theta}` endows the light with orbital angular momentum
(:cite:p:`allen1992`) and causes it to focus into a bright ring with
a dark core. Such a topological trap is called an optical vortex.
By transferring its orbital angular momentum to illuminated objects,
an optical vortex can cause them to revolve around the optical axis (:cite:p:`he1995`). The dark core of an optical vortex also forms a trap for
absorbing, reflecting and low-index particles that are repelled by light
(:cite:p:`gahagan1996`).
The structure of holographically projected optical vortices
is described by :cite:t:`curtis2003a`, and vortices whose intensity and
phase are modulated around the ring by :cite:t:`curtis2003b`.
:cite:t:`roichman2006` project extended traps of other shapes by
shaping the phase.
In QHOT these are the
:class:`~QHOT.traps.qvortex.QVortex` and
:class:`~QHOT.traps.qringtrap.QRingTrap`, and a group of traps is
structured by the superposition of its members.

Traps of equal amplitude are given equal amounts of light, whatever their
kind.  This makes the squares of the amplitudes a budget for the power of the
laser, and changing the size of a ring does not take light from the other
traps.  It does make a large ring dimmer than a tweezer, because the same light
is spread over its circumference, so it needs a larger amplitude to hold
particles as firmly.

Real-time computation
---------------------

Moving traps in real time requires a new hologram for every step of the
motion, many times a second.
:cite:t:`bianchi2010` showed that graphics processors make this
fast, which is the role of the PyTorch, CuPy and numba backends of QHOT.

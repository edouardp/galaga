# galaga-anywidget

Interactive AnyWidget visualizations for Galaga geometric algebra.

The first renderer draws direct points, dipoles, lines, and circles in a
two-dimensional conformal model. It owns semantic Euclidean point coordinates,
so browser drags participate in Marimo's normal reactive execution while the
notebook keeps all geometric constructions in Python.

For the Galaga 2 beta, opt into prereleases:

```bash
python -m pip install --pre "galaga-anywidget>=2.0.0b1,<3"
```

## Persistent reactive construction

Requires Python 3.11+. In Marimo, first create the native-null conformal model
in a setup cell:

```python
from galaga import Algebra, presets
from galaga.models import ConformalModel

cga = ConformalModel(Algebra(config=presets.cga(2)), expr=True)
```

Construct and render the visualization in a cell that has no dependency on
changing geometry:

```python
import galaga_anywidget.viz as viz

circle_viz = viz.CGA2D(
    cga,
    colors=["#0072B2", "#D55E00", "#009E73", "#7C3AED"],
)
circle_viz
```

Read named coordinates in another cell and construct ordinary multivectors:

```python
px, py = circle_viz.coordinates("P", default=(-1.75, -0.75))
qx, qy = circle_viz.coordinates("Q", default=(0.25, 1.5))
rx, ry = circle_viz.coordinates("R", default=(1.75, -0.5))

P = cga.up(px, py).named("P")
Q = cga.up(qx, qy).named("Q")
R = cga.up(rx, ry).named("R")
```

Keep the derived algebra in its own ordinary cell:

```python
C = (P ^ Q ^ R).named("C")
```

Then synchronize the current values into the persistent widget:

```python
circle_viz.display([P, Q, R], immutable=[C])
```

The three points are draggable and the dotted circle is read-only. Dragging a
point updates the named coordinate pair, which causes Marimo to reconstruct
the conformal point and every dependent value. The widget never duplicates the
circle construction in JavaScript.

For compact static or one-cell views, use
`viz.display([point, dipole, line, circle], model=cga)`. The lower-level
`CGA2DPlot` API supports explicit keys, replacements, dependent geometry, and
solid, dashed, or dotted line styles.

## Oblique metric plane

`oblique2d` visualizes a positive-definite two-dimensional Gram metric. It
embeds the stored basis in a Euclidean drawing plane, so the lengths and angle
of the displayed basis arrows are implied by the Gram matrix. Grade-1
values are arrows; grade-2 values are oriented parallelograms whose signed
area follows the bivector coefficient:

```python
from galaga import Algebra
from galaga_anywidget import oblique2d

algebra = Algebra(gram=[[1.0, 0.5], [0.5, 1.0]])
e1, e2 = algebra.basis_vectors()
oblique_plot = oblique2d(algebra, [2 * e1 + e2, (e1 ^ e2).named("area")])
oblique_plot
```

Indefinite or degenerate metrics are rejected because they do not have this
faithful Euclidean 2D interpretation.

## 3D conformal objects

`cga3d` draws classifier-recognized Euclidean CGA objects. Drag to orbit the
camera; use the wheel or **− / +** buttons to zoom and **Fit** to reset the
view. The initial framing uses the finite objects' bounds, with axes and
black coordinate ticks that adapt to zoom. Axes always lie on their true
coordinate lines through the origin, even when it is outside the view.

```python
import marimo as mo
from galaga import Algebra, presets
from galaga.models import ConformalModel
from galaga_anywidget import cga3d

cga = ConformalModel(Algebra(config=presets.cga(3)), expr=True)
P = cga.up(1, 2, 3).named("P")
Q = cga.up(1, 3, 5).named("Q")
R = cga.up(3, 2, 1).named("R")
d = (P ^ Q).named("d")
C = (P ^ Q ^ R).named("C")

# Display each widget in its own Marimo cell.
mo.ui.anywidget(cga3d(cga, d))
mo.ui.anywidget(cga3d(cga, P ^ Q ^ R))
```

Pass multiple objects as positional arguments to overlay them in one
scene, or pass a list. Each object receives a colour and legend entry;
the initial view fits the whole scene:

```python
mo.ui.anywidget(cga3d(cga, P, Q, R, C, width=720))
mo.ui.anywidget(cga3d(cga, [P, Q, R, C], width=720))
```

Points and dipole endpoints appear as small spheres. A dipole includes its
connecting segment. Circles have a translucent disc and a rim; spheres have
a translucent shell. Centers, radii and known defining points provide
construction context. Discs and connecting segments are visual aids: the
circle's locus is its rim and the dipole's locus is its two endpoints.
Lines and planes are infinite objects drawn as finite viewing patches.

The classifier determines the object type. Wedge provenance retains named
operands' names and value snapshots, so `P ^ Q ^ R` can show and label its
three defining points without extra arguments. Unnamed operands with retained
provenance are also recovered from literals or simple `up(...)` / `point(...)`
constructions and labelled by coordinates:

```python
circle = cga.up(1, 0, 0, expr=True) ^ cga.up(0, 1, 0, expr=True) ^ cga.up(-1, 0, 0, expr=True)
mo.ui.anywidget(cga3d(cga, circle))
```

Only finite points that satisfy the object's incidence equation are shown.
Recovery stops at an unresolved or unsupported operand. Dropping provenance
with `without_expr()` also drops the defining-point information; the object
itself can still be drawn. Optional `bindings={"P": P}` resolves bare symbols
that have no retained value, and named objects in the same scene provide
bindings too:

```python
plot = cga3d(cga, [P, Q, R, C], opacity=0.2, height=520)
plot.set_objects([P, Q, d])
```

`plot.set_objects(P, Q, d)` also accepts positional objects. All objects
must belong to the model's algebra; invalid updates leave the scene intact.

The viewport defaults to a **3:2** aspect ratio. `width` sets the maximum
width; the widget shrinks to its notebook container and derives its height
from that ratio. Supply `aspect_ratio` for another shape, or `height` for
a fixed pixel height:

```python
cga3d(cga, C, width=360)  # compact, 3:2
cga3d(cga, C, width=900)  # larger, 3:2
cga3d(cga, C, width=480, aspect_ratio=1)  # square
cga3d(cga, C, width=600, height=300)  # fixed 300-pixel height
```

These dimensions describe the drawing viewport. The toolbar and legend
add a little height around it.

Click **Expand** (⛶) to fill the browser viewport with the viewer. **Close** (×) or
Escape returns it inline. The same canvas and controls are retained, so
orbit and zoom changes persist. The expanded view resizes with the browser
and uses all available space rather than the inline aspect ratio. Inside
an iframe, it fills that iframe's viewport.

Use `representation="dual"` for explicitly dual inputs when the grades are
ambiguous. Automatically recognized dual spheres and planes also work.
Zero, ideal, nonsimple and imaginary objects are identified in the legend
without fabricating a real Euclidean locus. Empty or unresolved scenes use
a default span of ten units. `structure=False` hides optional centers,
radii and defining points. Camera interaction does not alter multivectors.

### Showing a transformation field

`field=True` overlays the object's sandwich action on 32 randomly sampled
nearby points:

```python
mo.ui.anywidget(cga3d(cga, C, field=True, width=720))
mo.ui.anywidget(cga3d(cga, d, C, field=True, width=720))
plot.set_objects(C, field=True)
```

For each sampled point `P`, Python computes `A * P * reverse(A)` using the
original object `A` and recovers its Euclidean coordinates. Grey dots mark
the starting points; coloured arrows point to their images. The view fits
the object and its sampled field. Sampling is repeatable across redraws.

A plane produces reflection, a sphere produces inversion, and a null point
can collapse the field onto itself. Rotors can show their action even though
they have no object surface to draw. Only finite null point images receive
arrows; skipped or unresolved images are reported in the legend.

The default is `field=False`. `plot.set_objects(C, field=False)` disables it;
omitting `field` on an update preserves the current setting. Construction
markers remain independently controlled by `structure`.

To show a smaller, continuous motion, supply `field_strength`:

```python
mo.ui.anywidget(cga3d(cga, d, field=True, field_strength=0.1))
mo.ui.anywidget(cga3d(cga, C, field=True, field_strength=0.1))
plot.set_objects(C, field=True, field_strength=0.1)
plot.set_objects(C, field_strength=None)  # return to direct sandwich action
```

With strength $s$, the widget computes

$$
R=\exp(-0.25\,s B/2),\qquad Q_i=R P_i\widetilde R.
$$

Here $B$ is the input bivector, or the model dual of a direct circle or line.
Zero strength gives the identity; negative strength reverses the motion.
Generator coefficients retain their scale, so doubling $B$ has the same
effect as doubling strength. Small strengths give small local displacements;
arrows still show a finite step, rather than an instantaneous velocity.
Points, spheres and planes do not supply bivector generators in this mode;
the legend explains this while their geometry remains visible.

The default `field_strength=None` retains the direct action described above.
Omitting strength in `set_objects` preserves it; explicitly passing `None`
returns to direct mode. Strength does not enable fields by itself: use
`field=True` to show them.

### Animating field points

```python
mo.ui.anywidget(
    cga3d(
        cga,
        C,
        field=True,
        field_strength=0.1,
        animate=True,
        trail_steps=10,
    )
)
```

`animate=True` starts repeated playback of the selected action. Numeric
strength supplies a rotor; without strength, an existing versor is applied
directly. Each point leaves a bounded trail: the newest segment has opacity
1.0, then 0.9, 0.8, and so on for the default ten steps. Expired segments
are removed. Animated fields show only fading lines, without point markers
or arrowheads. `trail_steps` accepts integers from 1 to 100.

wTrail colours also convey depth: nearby segments retain their field colour,
and distant segments blend toward neutral grey at 50% of that colour's
luminance. This blend follows each segment's distance to the current camera
over a scene-relative range. Orbiting or zooming updates colours immediately,
even when paused; the opacity fade still depends only on segment age.

Each point advances for a random 30–50 steps, then a fresh random point
starts near the original object. Its old trail continues fading independently;
there is no line connecting the retired endpoint to the new seed. The number
of advancing points and the trail history stay bounded throughout playback.

Use **Pause/Play** and **Reset** to explore the motion. Reset restores seed
positions and clears trails; it keeps paused playback paused. You can orbit,
zoom and expand the viewer while points move. Animation never automatically
refits the camera; **Fit** frames the original scene and initial field step.
Points may move beyond that window.

Python computes the operator's conformal vector action once, and the browser
advances points at fixed 100 ms steps. No Python thread or repeated kernel
messages are needed. Steps are dimensionless; strength controls the generator
increment, not a physical velocity. Playback suspends when the browser tab
is hidden. Infinite or numerically unresolved trajectories are replaced too,
while their remaining trails fade away. Reset also restores the local random
sequence for repeatable playback.

Animation requires `field=True`. Updates preserve omitted settings and
restart trajectories. To return to static direct fields, use
`plot.set_objects(C, animate=False, field_strength=None)`.

For a plane reflection or sphere inversion, show one interpolated transition
instead of repeatedly alternating between a point and its image:

```python
plane = cga.up(0, 0, 0) ^ cga.up(1, 0, 0) ^ cga.up(0, 1, 0) ^ cga.infinity
sphere = cga.up(1, 0, 0) ^ cga.up(0, 1, 0) ^ cga.up(-1, 0, 0) ^ cga.up(0, 0, 1)
cga3d(cga, plane, field=True, animate="interpolate")
cga3d(cga, sphere, field=True, animate="interpolate")
```

Each seed moves along $x(u)=(1-u)x_0+ux_1$, reaching the direct algebraic
image exactly at the end of its lifetime. The legend labels this as an
**interpolated transition**: the path is a viewing aid, not a rotor flow.
This mode requires `field_strength=None`.

Compose two operators with the geometric product to inspect successive
actions. The right factor acts first:

```python
first_plane = plane
second_plane = cga.up(0, 0, 1) ^ cga.up(1, 0, 1) ^ cga.up(0, 1, 1) ^ cga.infinity
step = second_plane * first_plane
cga3d(cga, step, field=True, animate=True)
```

Parallel planes produce translation, intersecting planes produce rotation,
and concentric spheres produce dilation. Choose nearby planes, small angles
or nearby radii to obtain small repeated steps. The widget applies the actual
product; it does not automatically take its logarithm or fractional powers.

The Three.js renderer is bundled in the Python package and makes no CDN
requests. The browser must support WebGL2. Contributors can rebuild the
bundle after editing `frontend/cga3d.js`:

```bash
cd packages/galaga_anywidget/frontend
npm ci --ignore-scripts
npm test
npm run build
```

Commit the updated bundle along with its source and lockfile. Three.js is
MIT licensed; its license is included in `galaga_anywidget/static`.
See [ADR-177](../../docs/adrs/177-classifier-backed-cga3d-widget.md) for the
geometry and rendering boundaries.

The design and interaction lessons are recorded in
[GALAGA_ANYWIDGET.md](https://github.com/edouardp/galaga/blob/galaga_v2/GALAGA_ANYWIDGET.md).

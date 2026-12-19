---
status: accepted
date: 2026-10-11
deciders: edouard
---

# ADR-177: Classifier-backed 3D CGA Widget

## Context

The 2D construction widget in ADR-091 owns draggable point coordinates and
integrates with notebook reactivity. A 3D inspection widget has a different
interaction: users orbit and zoom a camera around existing immutable CGA
objects. It must interpret arbitrary constructions rather than require a
separate drawing declaration for every primitive.

Runtime models already classify Euclidean conformal objects. Expression
trees preserve the names in constructions such as $P\wedge Q$. Recovering
a pair of endpoints alone does not establish which endpoint had which name;
the viewer also needs the retained operand values described in
[ADR-178](178-named-operand-inspection-provenance.md).

## Decision

Add `CGA3DPlot` and the `cga3d(model, objects, ...)` factory to
`galaga_anywidget`. Require a validated three-dimensional `ConformalModel`.
Keep classification and Cartesian extraction in Python; synchronize only
JSON scene descriptions and display settings. Camera changes stay in the
browser and do not modify the input multivectors.

The factory, constructor and `set_objects` accept either a single
multivector, a sequence, or individual positional multivectors. A sequence
in the first object position may be followed by additional multivectors.
Preserve the resulting object order for colours and legend entries and fit
the combined scene. Validate every object's algebra before updating state;
an invalid object leaves the existing scene intact.

### Geometry

Use `ConformalModel.classify` as the authority for object kind, simplicity,
finiteness and round properties. Support direct points, flat points,
dipoles, circles, spheres, lines and planes. Recognized dual inputs are
converted through the model's dual operation; explicit `representation`
selection handles ambiguous grades. Nondrawable objects retain their
classification and explanation in the legend.

For a flat blade $F$, recover an affine anchor and orthonormal tangent frame
from its incidence equation. With the model's embedding

$$
P(x)=n_o+x+\lambda(x)n_\infty,
$$

and $n_\infty\wedge F=0$, point incidence reduces to a linear system:

$$
P(x)\wedge F=0
\quad\Longleftrightarrow\quad
n_o\wedge F+\sum_{i=1}^{3}x_i(e_i\wedge F)=0.
$$

The minimum-norm solution supplies an anchor and the SVD null space
supplies tangent directions. A round's carrier is $X\wedge n_\infty$;
use its tangent frame with the classifier's center and signed squared
radius. All vectors are obtained from the model's roles, so native blade
ordering, role orientation and null-pair scaling do not become renderer
assumptions. Normalize coefficient scale before numeric extraction.

Regression tests verify recovered coordinates against the actual equation
$P(x)\wedge X=0$, and reconstruct dipoles from recovered endpoints. Test
native and Lengyel bases and both signs of nonstandard null-pair scaling.

### Labels

Inspect simple wedge provenance for its operands. Named symbols retain
immutable value snapshots and their definitions. Resolve unnamed literals
and simple `up` or `conformal_point` calls, then obtain coordinates through
the model. Optional `bindings={"P": P, "Q": Q}` can resolve bare symbols
and override captured snapshots. Named objects in the scene supply
fallback bindings for symbols without explicit bindings or snapshots.
Only finite conformal points satisfying incidence receive individual
markers: use their names when present, otherwise coordinate labels.

Bound traversal and resolution depth, and stop at an unsupported or
unresolved operand. Failure to recover defining points must not discard
resolved object geometry. Without retained values, show available names in
the legend and neutral endpoint labels. Do not inspect Python frames or
notebook globals, evaluate arbitrary expressions, guess a circle's original
defining points from its locus, or assign names by arbitrary numeric ordering.

### Sampled sandwich-action field

Add a boolean `field=False` option. When enabled, sample 32 nearby Euclidean
positions $x_i$, embed them as $P_i=\operatorname{up}(x_i)$, and compute

$$
Q_i=A P_i\widetilde A,
\qquad
x_i'=\operatorname{coordinates}(Q_i).
$$

Use the actual input multivector $A$, independently of how its geometry is
displayed. Coefficient rescaling before the products improves stability;
homogeneous point recovery removes the resulting scalar factor. Do not
require an inverse or replace reversion with one. A null point $A$ can
produce the useful degenerate action

$$
A P\widetilde A=2(A\cdot P)A,
$$

which collapses finite samples onto that point whenever the image is nonzero.
An operator without a drawable object locus, such as a rotor, may still
produce a valid field.

Generate samples with a local seeded random generator so redraws and
projective rescalings preserve the sample positions. Sample a shell around
the recovered geometry center, using its nonzero radius as the scale.
Otherwise use the scene frame's center or extent. This supplies a bounded,
repeatable visual context for points and infinite flats as well.

Accept an image only when the model classifies it as a finite null conformal
point. Skip zero, infinite, mixed-grade, non-null and numerically unresolved
images, and report skipped counts in the legend. Recovering a center from an
arbitrary conformal vector is insufficient to establish a point image.

Draw subdued starting-point markers and coloured displacement segments
with arrowheads at the images. Include finite starts and ends in camera
framing. Arrows show finite displacements under the sandwich action.
`structure=False` independently controls object construction aids.
`set_objects(..., field=True/False)` can change the field setting atomically;
omitting it preserves the current setting. Disabled fields incur no sampling
or sandwich-product work.

Tests compare each recovered image with the actual geometric product and
verify analytic plane reflections, sphere inversions, circle actions, rotor
rotations and point collapse over native, Lengyel and rescaled null-pair
conventions. Browser tests check rendered field visibility and camera state.

### Continuous rotor field

Add `field_strength: float | None = None`. Keep the direct sandwich field
when strength is `None`. A finite real strength $s$ selects

$$
R(s)=\exp(-h s B/2),\qquad h=0.25,
\qquad Q_i=R(s)P_i\widetilde{R(s)}.
$$

Use an input bivector directly as $B$. For a drawable direct circle or line,
obtain its bivector through the model's dual. Points, spheres and planes
do not provide a generator under this convention: report that limitation
in the legend and retain their drawable geometry. Report unresolved
exponentials without inventing a point transformation.

Retain the generator's coefficient scale inside the exponential. Multiplying
the generator by a scalar changes its rate; doubling it is equivalent to
doubling strength. Consequently the rotor field depends on the selected
representative of a projective object and on the model's dual convention.
Do not silently normalize coefficients or infer a metric-independent rate.
Zero strength yields identity and negative strength reverses the flow.
The arrows show finite displacements, approaching a small local step as
strength tends to zero.

Strength alone does not enable fields. Validate it before updating state.
`set_objects` preserves omitted strength, while explicit `None` restores
direct mode. Tests compare each image against the exponential and actual
sandwich product, verify inverse flow and identity, and check translations
against the model's computed null-pair metric. Browser tests exercise mode
changes and unsupported generators using the shipped bundle.

### Animated trajectories

Add `animate=False` and `trail_steps=10` options. Animation requires
`field=True`; retain static fields as the default. With numeric
`field_strength`, `animate=True` repeatedly applies the generated rotor.
With strength omitted, it repeatedly applies the direct object's action,
supporting supplied versors such as products of planes or spheres.
Unsupported generators retain their explanation and disable the
animation controls. Accept 1–100 trail steps to bound history and drawing
resources. Validate updates before replacing widget state.

Python derives the selected operator's linear action on the five conformal vector roles,

$$
\mathcal B=(n_o,e_1,e_2,e_3,n_\infty),
\qquad A\mathcal B_j\widetilde A=\sum_i M_{ij}\mathcal B_i.
$$

Compute the columns with actual geometric products, solve for their role
coordinates, and check that the action preserves the vector subspace.
Require $s=A\widetilde A$ to be scalar and verify
$M^TGM=s^2G$. For repeated actions require $s\ne0$; an arbitrary nonzero
versor scale changes homogeneous coefficients but not recovered point
coordinates. Send the resulting $5\times5$ matrix and the model's
embedding factor $f=-1/(2n_o\cdot n_\infty)$ to the browser. Do not assume
native basis order or a fixed null-pair sign.

For each step, the browser embeds a Cartesian position using role
coefficients $(1,x,y,z,f\lVert x\rVert^2)$, applies $M$, and divides its
three Euclidean coefficients by its origin coefficient. Check finiteness,
the homogeneous weight and the null residual before accepting a point.
Terminate numerically unresolved or infinite trajectories without adding a
segment to their rejected image. Re-embedding accepted positions keeps
points on the null cone instead of accumulating an unrestricted vector
residual.

Use a fixed 100 ms simulation step, scheduled through browser animation
frames. Python performs no background threading or per-frame widget
updates. Pause scheduling while the document is hidden and discard hidden
elapsed time. Limit catch-up after a stalled frame to 250 ms; simulation
can slow under load rather than enqueue unbounded work. These steps are
dimensionless demonstrations of the generator, not physical elapsed time.

Draw only the most recent `trail_steps` displacement segments for each
trajectory, without moving point markers or arrowheads. Age $j$ has opacity
$\max(0,1-j/\texttt{trail\_steps})$: ten steps give opacities
$1,0.9,\ldots,0.1$ before removal. Reuse fixed GPU buffers; drop expired
coordinate history. **Play/Pause** controls advancement. **Reset** restores
the sampled seed positions and clears trails, preserving whether playback
was paused. Replacing scene or view configuration restarts trajectories.

Colour each segment from its instantaneous midpoint distance to the camera.
Near segments retain the supplied field colour. Far segments approach a
neutral grey whose luminance is 50% of that foreground colour's luminance,
computed in linear RGB as

$$
Y=0.2126R+0.7152G+0.0722B,\qquad g=0.5Y,
\qquad C(t)=(1-t)C_0+t(g,g,g).
$$

Use a clamped linear distance blend across the initial scene span around
the camera-to-orbit-target distance: the near bound is
$\max(0,d-\texttt{span}/2)$ and the far bound is
$d+\texttt{span}/2$. This supplies a scene-relative depth scale independent
of trail age. Give both ends of each segment its midpoint colour. Recompute
vertex colours on camera changes, including while playback is paused, and
on trajectory updates. Keep temporal opacity fading unchanged. Reuse colour
buffers and preserve the caller's field palette; do not replace all nearby
colours with blue.

Give each advancing point an independently sampled integer lifetime of
30–50 simulation steps, inclusive. After that many accepted steps, retire
its position and start a fresh random point in the next step. Sample the
replacement from the original geometry-centered shell: its direction is
uniform on the sphere and its radius is uniform between 0.5 and 2 times
the original sampling scale. Send that center and scale from Python so
replacement positions do not depend on camera orbit or zoom.

Keep the retired segments in their existing age batches, allowing them to
fade while the replacement advances. The first replacement segment starts
at its own seed; never connect it to the retired endpoint. Retain one
advancing position per original sample slot and at most `trail_steps`
batches, bounding coordinate history and GPU buffers even over long runs.
Replace infinite or unresolved positions in the next step too. Use a local
seeded browser random generator; Reset restores initial lifetimes and the
random sequence as well as positions.

### Interpolated direct actions

Allow `animate="interpolate"` with `field=True` and
`field_strength=None`. Compute each seed's direct finite image once, then
show a straight Cartesian transition

$$
x(u)=(1-u)x_0+ux_1,\qquad u=j/L,\quad j=1,\ldots,L,
$$

where $L$ is its random 30–50-step lifetime. Reach the image exactly on the
last step. Retire and replace it using the same bounded fading history as
repeated actions. This prevents reflections and inversions from oscillating
between a point and its image. The intermediate positions are a visual
explanation, not a continuous family of conformal transformations. Label
this mode as an **interpolated transition** in the legend.

Derive endpoints from the same algebraic vector action and validate finite
null images before interpolating. Permit a zero scalar norm in this mode,
since a point's direct action can collapse samples onto itself; do not
present this degenerate action as an invertible repeated flow.

Composing operators uses ordinary geometric multiplication. The action
of $A_2A_1$ applies $A_1$ first, then $A_2$. Closely spaced parallel planes,
slightly tilted planes, and concentric spheres with nearby radii provide
small translation, rotation and dilation steps respectively. Support their
repeated actions directly, without inferring a logarithm or choosing an
unrequested fractional-power branch.

Orbit, zoom and expansion remain available throughout playback. Animation
steps and Reset do not refit or reposition the camera. **Fit** remains an
explicit user action and fits the original objects and initial field step;
trajectories may subsequently leave that viewing window. Dispose animation
frames, document listeners and GPU trail resources with the widget.

Tests compare repeated matrix steps with repeated Galaga rotor sandwiches
across basis and metric conventions. JavaScript tests cover trajectory
recovery, bounded fading history, independent retirement and replacement,
inclusive lifetime limits, interpolated endpoints, reset and invalid images.
Depth-colour tests verify camera distance blending and the grey's relative
luminance. Browser tests check colour-buffer updates while playback is paused.
Tests verify composed transformations against both successive sandwiches and
analytic translation, rotation and dilation across null-pair conventions. Browser tests
exercise playback, camera movement during playback, scene changes,
expansion and cleanup with a controlled animation clock.

### Browser rendering

Bundle a pinned Three.js and its OrbitControls with esbuild, committing the
source, npm lockfile, generated module and license. The wheel includes all
runtime assets; loading a widget does not require a CDN or add Python
dependencies. Three.js provides
[WebGL rendering](https://threejs.org/docs/pages/WebGLRenderer.html) and
[camera orbit controls](https://threejs.org/docs/pages/OrbitControls.html).

Draw translucent round surfaces and plane patches, rims and lines, and
small endpoint spheres. Construction elements such as a dipole's segment
and a circle's disc are visual aids, not additional points of its locus.
Derive initial framing from finite bounds, aiming for approximately half
the viewport. Use a ten-unit span for empty or unresolved scenes and a
single point's surrounding context. Infinite lines and planes do not have
finite bounds; anchors and known defining points guide their viewing
window. Axes, ticks and their labels are black. Each Cartesian axis lies
on its true coordinate line through $(0,0,0)$ and its drawn segment extends
to or through the origin. Never relocate the axes to the visible window's
edge. An axis or the origin may fall outside the camera view when inspecting
a distant object. Tick intervals follow a 1–2–5 progression as zoom changes.

`width` sets the maximum viewport width. Default `height=None` keeps a
responsive `aspect_ratio=3/2`: the viewport's height follows its actual
available width. An explicit pixel `height` overrides responsive aspect
sizing. Toolbar and legend dimensions are additional to the viewport.

An **Expand** button (⛶) moves the existing viewer root into a native modal
`dialog` sized to the browser viewport. Keep that dialog inside the widget's
own DOM scope: Marimo installs widget CSS in a shadow root, so moving the
viewer to `document.body` would discard its styles. `showModal()` places
the dialog in the browser's top layer without moving it out of that scope.
Resize the existing WebGL renderer
and camera projection without fitting again or changing camera position.
The drawing fills the space remaining below the toolbar and above the
legend, independently of its inline dimensions. **Close** (×) and Escape move
the same root back to its original inline position and restore button
focus. Orbit and zoom changes made while expanded persist on return.
Both icon states have descriptive tooltips and accessible labels.

Use the dialog's top layer and focus handling, without requesting browser
Fullscreen API permission. A viewer inside an iframe fills that iframe's
viewport. Cleanup must remove the dialog and inline anchor as well as the
renderer, including when disposal happens while expanded.

Render on interaction and model changes, with scheduled trajectory updates
only while animation is playing in a visible document. Dispose geometries,
materials, orbit controls, observers,
model listeners and the WebGL context when the widget is removed.

## Consequences

The 3D widget and the bidirectional 2D construction widget remain separate
APIs with distinct state ownership. Expressions improve labels without
being required for drawing. Imaginary or degenerate objects remain
inspectable through classification rather than being shown as misleading
real surfaces. Browsers without WebGL2 receive an explicit message.

JavaScript camera and tick math has independent tests. Browser tests run
the shipped offline bundle and exercise labels, orbiting, zoom, changing
tick scales, scene replacement, unnamed defining points, dialog expansion,
camera preservation, Escape, responsive sizing, shadow-root stylesheet
retention and cleanup. The generated bundle adds
roughly half a megabyte to the package and must be rebuilt when its source
changes.

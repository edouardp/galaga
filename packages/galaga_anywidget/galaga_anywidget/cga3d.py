"""Interactive 3D views of classifier-validated Euclidean conformal objects."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from math import isfinite
from numbers import Real
from pathlib import Path
from types import EllipsisType
from typing import Literal

import anywidget
import traitlets

from galaga import Multivector
from galaga.models import ConformalModel

from ._cga3d_field import transformation_field
from ._cga3d_geometry import object_scene, scene_frame
from .cga2d import DEFAULT_COLOR_CYCLE

_ASSET_DIR = Path(__file__).parent / "static"


def _field_strength(value: float | None) -> float | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, Real) or not isfinite(float(value)):
        raise TypeError("field_strength must be a finite real number or None")
    return float(value)


def _animation_settings(animate: bool | str, trail_steps: int, field: bool, strength: float | None) -> None:
    if not (isinstance(animate, bool) or (isinstance(animate, str) and animate == "interpolate")):
        raise TypeError("animate must be a boolean or 'interpolate'")
    if isinstance(trail_steps, bool) or not isinstance(trail_steps, int) or not 1 <= trail_steps <= 100:
        raise ValueError("trail_steps must be an integer from 1 to 100")
    if animate and not field:
        raise ValueError("animation requires field=True")
    if animate == "interpolate" and strength is not None:
        raise ValueError("animate='interpolate' requires field_strength=None")


class CGA3DPlot(anywidget.AnyWidget):
    """Orbit, zoom and inspect points, dipoles, circles, spheres and flats.

    Classification and Cartesian extraction happen in Python. Expression
    provenance supplies wedge operand names and retained values. Simple
    unnamed point constructions also supply coordinates. Explicit
    ``bindings`` override captured snapshots, which take precedence over
    bindings from named scene objects.
    Dragging changes the camera, not the multivectors.

    Pass objects individually, as a sequence, or as a sequence followed by
    additional multivectors. They share one scene in the supplied order.

    ``width`` sets the maximum width in pixels. With ``height=None``, the
    viewport follows ``aspect_ratio`` (3:2 by default) as it resizes. An
    explicit ``height`` sets a fixed pixel height instead.

    ``field=True`` overlays sampled point displacements under
    ``A * P * reverse(A)``. Only finite conformal point images are shown.
    ``field_strength=s`` instead uses ``R = exp(-0.25 * s * B / 2)``:
    B is an input bivector or the dual of a circle or line. Its coefficients
    set the generator rate. ``None`` retains the direct action.
    ``animate=True`` repeatedly applies the selected action in the browser,
    with fading trails of ``trail_steps`` segments. ``animate='interpolate'``
    moves along straight Cartesian paths to the direct action's images;
    this is a visual transition, not a rotor flow. Camera orbit and zoom
    remain interactive.
    """

    _esm = _ASSET_DIR / "cga3d.js"
    _css = _ASSET_DIR / "cga3d.css"

    scene = traitlets.List(trait=traitlets.Dict(), default_value=[]).tag(sync=True)
    view = traitlets.Dict(default_value={}).tag(sync=True)

    def __init__(
        self,
        model: ConformalModel,
        objects: Multivector | Sequence[Multivector] = (),
        *additional_objects: Multivector,
        bindings: Mapping[str, Multivector] | None = None,
        width: int = 640,
        height: int | None = None,
        aspect_ratio: float = 3 / 2,
        opacity: float = 0.28,
        structure: bool = True,
        field: bool = False,
        field_strength: float | None = None,
        animate: bool | Literal["interpolate"] = False,
        trail_steps: int = 10,
        atol: float = 1e-9,
        representation: Literal["auto", "direct", "dual"] = "auto",
        **kwargs: object,
    ) -> None:
        if not isinstance(model, ConformalModel):
            raise TypeError("model must be a galaga ConformalModel")
        if model.spatial_dim != 3:
            raise ValueError("CGA3DPlot requires spatial_dim == 3")
        if isinstance(aspect_ratio, bool) or not isinstance(aspect_ratio, Real) or not isfinite(float(aspect_ratio)):
            raise TypeError("aspect_ratio must be a finite real number")
        if aspect_ratio <= 0:
            raise ValueError("aspect_ratio must be positive")
        if isinstance(width, bool) or not isinstance(width, int) or width < 240:
            raise ValueError("width must be an integer of at least 240")
        responsive_ratio = float(aspect_ratio) if height is None else None
        if height is None:
            height = round(width / aspect_ratio)
        if isinstance(height, bool) or not isinstance(height, int) or height < 160:
            raise ValueError("height must be an integer of at least 160")
        for name, value in (("opacity", opacity), ("atol", atol)):
            if isinstance(value, bool) or not isinstance(value, Real) or not isfinite(float(value)):
                raise TypeError(f"{name} must be a finite real number")
        if not 0 < opacity <= 1:
            raise ValueError("opacity must be greater than zero and at most one")
        if atol < 0:
            raise ValueError("atol must be nonnegative")
        if not isinstance(structure, bool):
            raise TypeError("structure must be a boolean")
        if not isinstance(field, bool):
            raise TypeError("field must be a boolean")
        strength = _field_strength(field_strength)
        _animation_settings(animate, trail_steps, field, strength)
        self._conformal_model = model
        self._atol = float(atol)
        self._bindings = self._validate_bindings({} if bindings is None else bindings)
        self._values: tuple[Multivector, ...] = ()
        super().__init__(
            scene=[],
            view={
                "width": width,
                "height": height,
                "aspect_ratio": responsive_ratio,
                "opacity": float(opacity),
                "structure": structure,
                "field": field,
                "field_strength": strength,
                "animate": animate,
                "trail_steps": trail_steps,
                "center": [0.0, 0.0, 0.0],
                "span": 10.0,
            },
            **kwargs,
        )
        self.set_objects(objects, *additional_objects, representation=representation)

    @property
    def model(self) -> ConformalModel:
        """The validated Euclidean conformal model used to extract geometry."""
        return self._conformal_model

    @property
    def values(self) -> tuple[Multivector, ...]:
        """Original immutable multivectors in display order."""
        return self._values

    def _validate_value(self, value: Multivector) -> None:
        if not isinstance(value, Multivector):
            raise TypeError("objects and bindings must contain galaga Multivectors")
        if value.algebra is not self.model.algebra:
            raise ValueError("objects and bindings must belong to the model's algebra")

    def _validate_bindings(self, bindings: Mapping[str, Multivector]) -> dict[str, Multivector]:
        if not isinstance(bindings, Mapping):
            raise TypeError("bindings must map expression names to multivectors")
        result = dict(bindings)
        for name, value in result.items():
            if not isinstance(name, str) or not name:
                raise TypeError("binding names must be nonempty strings")
            self._validate_value(value)
        return result

    def set_objects(
        self,
        objects: Multivector | Sequence[Multivector],
        *additional_objects: Multivector,
        bindings: Mapping[str, Multivector] | None = None,
        representation: Literal["auto", "direct", "dual"] = "auto",
        field: bool | None = None,
        field_strength: float | None | EllipsisType = ...,
        animate: bool | Literal["interpolate"] | None = None,
        trail_steps: int | None = None,
    ) -> CGA3DPlot:
        """Replace the scene atomically and fit the new objects on screen.

        Accept a sequence or individual positional multivectors in order.
        Resolve expression symbols using explicit bindings first, then
        captured snapshots and then named scene objects. A symbol's definition
        is the final fallback.
        ``representation='dual'`` selects dual input semantics when the grades
        alone are ambiguous.
        ``field=None`` preserves the current field setting.
        Omitting ``field_strength`` preserves it; ``None`` selects the
        direct sandwich action, and a real value selects the rotor field.
        Omitted animation settings are preserved. Replacing the scene resets
        trajectories. ``animate='interpolate'`` selects a visual transition
        to each direct image and requires ``field_strength=None``.
        """
        if representation not in {"auto", "direct", "dual"}:
            raise ValueError("representation must be 'auto', 'direct', or 'dual'")
        if field is not None and not isinstance(field, bool):
            raise TypeError("field must be a boolean or None")
        show_field = self.view["field"] if field is None else field
        strength = self.view["field_strength"] if field_strength is ... else _field_strength(field_strength)
        show_animation = self.view["animate"] if animate is None else animate
        history = self.view["trail_steps"] if trail_steps is None else trail_steps
        _animation_settings(show_animation, history, show_field, strength)
        if isinstance(objects, Multivector):
            values = (objects,)
        elif isinstance(objects, (str, bytes)):
            raise TypeError("objects must be a multivector or a sequence of multivectors")
        else:
            values = tuple(objects)
        values += additional_objects
        for value in values:
            self._validate_value(value)
        selected_bindings = self._bindings if bindings is None else self._validate_bindings(bindings)
        scene_bindings = {value.name.ascii: value for value in values if value.name is not None}
        scene = [
            object_scene(
                self.model,
                value,
                label=value.name.unicode if value.name is not None else f"object {index + 1}",
                color=DEFAULT_COLOR_CYCLE[index % len(DEFAULT_COLOR_CYCLE)],
                representation=representation,
                bindings=selected_bindings,
                scene_bindings=scene_bindings,
                atol=self._atol,
            )
            for index, value in enumerate(values)
        ]
        if show_field:
            frame = scene_frame(scene)
            for value, item in zip(values, scene, strict=True):
                item["field"] = transformation_field(
                    self.model,
                    value,
                    item["geometry"],
                    frame,
                    atol=self._atol,
                    strength=strength,
                    animate=show_animation,
                )
        self._values = values
        self._bindings = dict(selected_bindings)
        with self.hold_sync():
            self.view = {
                **self.view,
                "field": show_field,
                "field_strength": strength,
                "animate": show_animation,
                "trail_steps": history,
                **scene_frame(scene),
            }
            self.scene = scene
        return self


def cga3d(
    model: ConformalModel,
    objects: Multivector | Sequence[Multivector] = (),
    *additional_objects: Multivector,
    **options: object,
) -> CGA3DPlot:
    """Display a sequence or positional multivectors in one 3D scene.

    For example, ``cga3d(model, P, Q, P ^ Q)``. Wrap the result with
    ``mo.ui.anywidget(...)`` in Marimo.
    """
    return CGA3DPlot(model, objects, *additional_objects, **options)

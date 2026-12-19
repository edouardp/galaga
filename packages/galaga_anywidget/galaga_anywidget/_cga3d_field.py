"""Sample the actual CGA sandwich action; no geometry-specific transform rules."""

from __future__ import annotations

from collections.abc import Mapping

import numpy as np

from galaga import Multivector, exp, metric_inner_product, reverse
from galaga.models import ConformalModel

from ._cga3d_geometry import _normalized

_DEFAULT_ROTOR_STEP = 0.25


def _animation_action(model: ConformalModel, operator: Multivector, *, atol: float, mode: str = "flow") -> dict:
    """Derive the vector action in model-role coordinates, not native bit order."""
    basis = (model.origin, *model.euclidean_basis_vectors(expr=False), model.infinity)
    columns = np.column_stack([value.data for value in basis])
    reversed_operator = reverse(operator)
    images = np.column_stack([(operator * value * reversed_operator).data for value in basis])
    matrix = np.linalg.lstsq(columns, images, rcond=None)[0]
    gram = np.array([[float(metric_inner_product(a, b)) for b in basis] for a in basis])
    tolerance = max(atol, 1e-9)
    norm = operator * reversed_operator
    scalar_norm = norm.data[0]
    if (
        not np.isfinite(matrix).all()
        or not np.isfinite(scalar_norm)
        or (mode == "flow" and scalar_norm == 0)
        or not np.allclose(norm.data, model.algebra.scalar(scalar_norm).data, atol=tolerance, rtol=tolerance)
        or not np.allclose(columns @ matrix, images, atol=tolerance, rtol=tolerance)
        or not np.allclose(matrix.T @ gram @ matrix, scalar_norm**2 * gram, atol=tolerance, rtol=tolerance)
    ):
        raise ValueError("Conformal vector action is numerically unresolved")
    return {
        "mode": mode,
        "matrix": matrix.tolist(),
        "embedding_factor": -1 / (2 * model.null_pair),
        "atol": tolerance,
    }


def _field_operator(
    model: ConformalModel, value: Multivector, geometry: Mapping | None, strength: float | None
) -> Multivector:
    if strength is None:
        return _normalized(value)
    grade = value.homogeneous_grade(atol=0)
    if grade == 2:
        generator = value
    elif grade == 3 and geometry and geometry["type"] in {"circle", "line"}:
        generator = model.dual(value)
    else:
        raise ValueError("Rotor fields require a bivector generator, circle or line")
    # Generator coefficients set the rate; unlike a direct sandwich, their
    # scale is meaningful inside the exponential.
    return exp(-_DEFAULT_ROTOR_STEP * strength * generator / 2).without_expr()


def transformation_field(
    model: ConformalModel,
    value: Multivector,
    geometry: Mapping | None,
    frame: Mapping,
    *,
    atol: float,
    strength: float | None = None,
    animate: bool | str = False,
) -> dict:
    """Return finite point pairs under a direct or exponential sandwich action.

    A fixed local random generator keeps samples stable across redraws and
    direct-action projective rescaling. A shell avoids inversion centers.
    Recovery requires a finite null vector, not merely a vector with a center.
    """
    try:
        operator = _field_operator(model, value, geometry, strength)
    except (ValueError, ZeroDivisionError, OverflowError, FloatingPointError, np.linalg.LinAlgError) as error:
        return {"samples": [], "skipped": 0, "message": str(error)}
    center = np.asarray(geometry["center"] if geometry else frame["center"], dtype=float)
    radius = geometry.get("radius", 0.0) if geometry else 0.0
    scale = radius if radius > 0 else frame["span"] / 2
    rng = np.random.default_rng(0)
    directions = rng.normal(size=(32, 3))
    directions /= np.linalg.norm(directions, axis=1)[:, None]
    positions = center + directions * (scale * rng.uniform(0.5, 2.0, size=(32, 1)))
    reversed_operator = reverse(operator)
    tolerance = max(atol, 1e-10)
    samples = []
    for position in positions:
        try:
            point = model.up(position, expr=False)
            image = _normalized(operator * point * reversed_operator)
            classification = model.classify(image, atol=tolerance)
            if classification.kind != "round point" or classification.finite is not True:
                continue
            destination = model.coordinates(image, atol=tolerance)
            if np.isfinite(destination).all():
                samples.append({"start": position.tolist(), "end": destination.tolist()})
        except (ValueError, ZeroDivisionError, FloatingPointError, np.linalg.LinAlgError):
            continue
    skipped = len(positions) - len(samples)
    message = "" if samples else "No finite conformal point images"
    result = {"samples": samples, "skipped": skipped, "message": message}
    if animate and samples:
        try:
            mode = "interpolate" if animate == "interpolate" else "flow"
            result["animation"] = _animation_action(model, operator, atol=atol, mode=mode)
            result["animation"]["spawn"] = {"center": center.tolist(), "scale": float(scale)}
        except (ValueError, FloatingPointError, np.linalg.LinAlgError) as error:
            result["message"] = f"Animation unavailable: {error}"
    return result

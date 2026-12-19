"""Classifier-backed Cartesian scene extraction; no browser-side CGA maths."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from math import sqrt

import numpy as np

from galaga import Multivector, outer_product
from galaga.expression import BladeLiteral, Call, Expr, MultivectorLiteral, ScalarLiteral, Symbol, evaluate
from galaga.models import ConformalModel


def _normalized(value: Multivector) -> Multivector:
    scale = float(np.max(np.abs(value.data)))
    return value.without_expr() if scale == 0 else value.algebra.multivector(value.data / scale, expr=False)


def _wedge_operands(expression: Expr | None) -> tuple[Expr, ...]:
    """Only unpack an actual wedge construction, never arbitrary subexpressions."""
    if not isinstance(expression, Call) or expression.operation_id != "outer_product":
        return ()
    pending = [expression]
    operands = []
    visited = 0
    while pending:
        visited += 1
        if visited > 128:
            return ()
        node = pending.pop()
        if isinstance(node, Call) and node.operation_id == "outer_product":
            pending.extend(reversed(node.operands))
        else:
            operands.append(node)
    return tuple(operands)


def _operand_value(
    model: ConformalModel,
    node: Expr,
    bindings: Mapping[str, Multivector],
    scene_bindings: Mapping[str, Multivector],
    *,
    depth: int = 0,
) -> Multivector | None:
    """Resolve snapshots and simple point constructions, with no global lookup."""
    if depth > 16:
        return None
    if isinstance(node, Symbol):
        if node.identifier in bindings:
            return bindings[node.identifier]
        source = node.snapshot
        if source is None:
            if node.identifier in scene_bindings:
                return scene_bindings[node.identifier]
            source = node.definition
        return None if source is None else _operand_value(model, source, bindings, scene_bindings, depth=depth + 1)
    if isinstance(node, (ScalarLiteral, BladeLiteral, MultivectorLiteral)):
        try:
            return evaluate(node, algebra=model.algebra)
        except (ValueError, TypeError):
            return None
    if not isinstance(node, Call) or node.operation_id not in {"up", "conformal_point"}:
        return None
    values = []
    for operand in node.operands:
        value = _operand_value(model, operand, bindings, scene_bindings, depth=depth + 1)
        if value is None:
            return None
        values.append(MultivectorLiteral(value.data))
    try:
        return evaluate(Call(node.operation_id, values, node.parameters), algebra=model.algebra)
    except (ValueError, TypeError, ZeroDivisionError):
        return None


def _flat_frame(model: ConformalModel, flat: Multivector, dimension: int, atol: float) -> tuple[np.ndarray, np.ndarray]:
    """Solve eo∧F + Σ x_i e_i∧F = 0 for an affine anchor and tangent frame.

    The quadratic embedding term vanishes because einf∧F = 0. All basis
    vectors come from the model roles, including their orientation.
    """
    flat = _normalized(flat)
    basis = model.euclidean_basis_vectors(expr=False)
    matrix = np.column_stack([outer_product(vector, flat).data for vector in basis])
    rhs = -outer_product(model.origin.without_expr(), flat).data
    tolerance = max(atol, np.finfo(float).eps * 128)
    anchor = np.linalg.lstsq(matrix, rhs, rcond=tolerance)[0]
    _, singular, vh = np.linalg.svd(matrix, full_matrices=True)
    rank = np.count_nonzero(singular > tolerance * max(float(singular[0]), 1.0))
    directions = vh[rank:]
    if len(directions) != dimension or not np.allclose(matrix @ anchor, rhs, atol=tolerance, rtol=tolerance):
        raise ValueError("carrier has no numerically resolved affine frame")
    return anchor, directions


def _source_points(
    model: ConformalModel,
    value: Multivector,
    operands: tuple[Expr, ...],
    bindings: Mapping[str, Multivector],
    scene_bindings: Mapping[str, Multivector],
    atol: float,
) -> list[dict]:
    points = []
    seen = set()
    for operand in operands:
        point = _operand_value(model, operand, bindings, scene_bindings)
        if point is None:
            break
        if model.classify(point, atol=atol).kind != "round point":
            continue
        candidate = _normalized(point)
        # A stale or unrelated binding must not label the object's geometry.
        if np.max(np.abs(outer_product(candidate, value).data)) > max(atol, 1e-12) * 16:
            continue
        position = model.coordinates(candidate, atol=atol).tolist()
        label = (
            operand.name.unicode
            if isinstance(operand, Symbol)
            else "up(" + ", ".join(f"{c:.6g}" for c in position) + ")"
        )
        identity = (label, tuple(position))
        if identity not in seen:
            points.append({"label": label, "position": position})
            seen.add(identity)
    return points


def object_scene(
    model: ConformalModel,
    value: Multivector,
    *,
    label: str,
    color: str,
    representation: str,
    bindings: Mapping[str, Multivector],
    scene_bindings: Mapping[str, Multivector],
    atol: float,
) -> dict:
    classification = model.classify(value, representation=representation, atol=atol)
    operands = _wedge_operands(value.expr)
    item = {
        "label": label,
        "color": color,
        "kind": classification.kind,
        "geometry": None,
        "source_names": list(
            dict.fromkeys(operand.name.unicode for operand in operands if isinstance(operand, Symbol))
        ),
        "source_points": [],
        "representation": classification.representation,
        "message": "",
    }
    if classification.finite is not True or classification.simple is not True:
        item["message"] = "No finite drawable geometry"
        return item
    candidate = _normalized(value)
    if classification.representation == "dual":
        candidate = _normalized(model.dual(candidate))
        classification = model.classify(candidate, representation="direct", atol=atol)
    kind = classification.kind
    try:
        if kind == "round point":
            geometry = {"type": "point", "center": model.coordinates(candidate, atol=atol).tolist()}
        elif kind in {"flat point", "line", "plane"}:
            dimension = {"flat point": 0, "line": 1, "plane": 2}[kind]
            anchor, directions = _flat_frame(model, candidate, dimension, atol)
            geometry = {
                "type": "point" if dimension == 0 else kind,
                "center": anchor.tolist(),
                "directions": directions.tolist(),
            }
        elif kind in {"dipole", "circle", "sphere"}:
            properties = dict(classification.properties)
            if not properties["real"]:
                item["message"] = "Imaginary round: no real Euclidean locus"
                return item
            center = np.array(properties["center"])
            radius = sqrt(max(0.0, properties["radius_squared"]))
            geometry = {"type": kind, "center": center.tolist(), "radius": radius}
            if kind in {"dipole", "circle"}:
                dimension = 1 if kind == "dipole" else 2
                _, directions = _flat_frame(
                    model, outer_product(candidate, model.infinity.without_expr()), dimension, atol
                )
                geometry["directions"] = directions.tolist()
                if kind == "dipole":
                    geometry["endpoints"] = [
                        (center + radius * directions[0]).tolist(),
                        (center - radius * directions[0]).tolist(),
                    ]
        else:
            item["message"] = "This classification has no Euclidean renderer"
            return item
        item["geometry"] = geometry
    except (ValueError, np.linalg.LinAlgError) as error:
        item["message"] = f"Numerically unresolved geometry: {error}"
        return item
    # Defining points are optional inspection metadata, not a prerequisite
    # for drawing a numerically resolved object.
    try:
        item["source_points"] = _source_points(model, candidate, operands, bindings, scene_bindings, atol)
    except (ValueError, TypeError, ZeroDivisionError, np.linalg.LinAlgError):
        pass
    return item


def scene_frame(scene: Sequence[dict]) -> dict:
    """Finite bounds only; infinite flats use their anchors and known points."""
    bounds = []
    for item in scene:
        for sample in item.get("field", {}).get("samples", ()):
            bounds.extend((sample["start"], sample["end"]))
        geometry = item["geometry"]
        if geometry is None:
            continue
        center = np.array(geometry["center"])
        radius = geometry.get("radius", 0.0)
        if geometry["type"] == "dipole":
            bounds.extend(geometry["endpoints"])
        elif geometry["type"] == "circle":
            extent = radius * np.linalg.norm(geometry["directions"], axis=0)
            bounds.extend((center - extent, center + extent))
        elif geometry["type"] == "sphere":
            bounds.extend((center - radius, center + radius))
        else:
            bounds.append(center)
        bounds.extend(point["position"] for point in item["source_points"])
    if not bounds:
        return {"center": [0.0, 0.0, 0.0], "span": 10.0}
    points = np.asarray(bounds)
    low, high = points.min(axis=0), points.max(axis=0)
    span = float(np.max(high - low))
    if not np.isfinite(points).all() or not np.isfinite(span):
        return {"center": [0.0, 0.0, 0.0], "span": 10.0}
    return {"center": ((low + high) * 0.5).tolist(), "span": span if span > 1e-12 else 10.0}

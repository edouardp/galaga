from __future__ import annotations

import json

import numpy as np
import pytest

from galaga import Algebra, exp, outer_product, presets, reverse
from galaga.expression import Call, Symbol
from galaga.models import ConformalModel
from galaga_anywidget import CGA3DPlot, cga3d


@pytest.fixture(params=["native", "scaled", "positive_pair", "lengyel"])
def model(request):
    config = {
        "native": presets.cga(3),
        "scaled": presets.cga(3, null_pair=-2),
        "positive_pair": presets.cga(3, null_pair=2),
        "lengyel": presets.lengyel_cga(3),
    }[request.param]
    return ConformalModel(Algebra(config=config, user_config_files=False), expr=True)


def points(model):
    return tuple(
        model.up(*xyz).named(name)
        for xyz, name in (
            ((1, 2, 3), "P"),
            ((1, 3, 5), "Q"),
            ((3, 2, 1), "R"),
            ((-1, 0, 4), "S"),
        )
    )


def assert_incident(model, coordinates, value):
    candidate = model.up(coordinates, expr=False)
    candidate = candidate / max(abs(candidate.data))
    normalized = value.without_expr() / max(abs(value.data))
    assert np.max(np.abs(outer_product(candidate, normalized).data)) < 1e-8


@pytest.mark.parametrize("constructor", [cga3d, CGA3DPlot])
def test_positional_objects_share_the_sequence_scene_and_framing(model, constructor):
    p, q, r, *_ = points(model)
    circle = (p ^ q ^ r).named("C")
    values = (p, q, r, circle)
    expected = constructor(model, values, width=480, opacity=0.2)
    for widget in (
        constructor(model, *values, width=480, opacity=0.2),
        constructor(model, [p, q], r, circle, width=480, opacity=0.2),
    ):
        assert all(actual is original for actual, original in zip(widget.values, values, strict=True))
        assert widget.scene == expected.scene
        assert widget.view == expected.view
        assert [item["label"] for item in widget.scene] == ["P", "Q", "R", "C"]
        assert len({item["color"] for item in widget.scene}) == 4
        assert [item["geometry"]["type"] for item in widget.scene] == ["point", "point", "point", "circle"]


def test_positional_scene_replacement_is_atomic_and_checks_every_algebra(model):
    p, q, r, *_ = points(model)
    widget = cga3d(model, p)
    assert widget.set_objects(p, q, r) is widget
    expected = cga3d(model, [p, q, r])
    assert widget.scene == expected.scene
    assert widget.view == expected.view
    old_values, old_scene, old_view = widget.values, widget.scene, widget.view
    other = ConformalModel(Algebra(config=presets.cga(3), user_config_files=False))
    for invalid, error in ((object(), TypeError), ([q], TypeError), (other.up(1, 2, 3), ValueError)):
        with pytest.raises(error):
            widget.set_objects(p, invalid)
        assert widget.values == old_values
        assert widget.scene == old_scene
        assert widget.view == old_view
        with pytest.raises(error):
            cga3d(model, p, invalid)


def test_dipole_endpoints_reconstruct_the_original_blade(model):
    p, q, *_ = points(model)
    value = (p ^ q).named("d")
    widget = cga3d(model, value, bindings={"P": p, "Q": q})
    item = widget.scene[0]
    assert item["kind"] == model.classify(value).kind
    assert item["source_names"] == ["P", "Q"]
    assert [point["label"] for point in item["source_points"]] == ["P", "Q"]
    endpoints = item["geometry"]["endpoints"]
    for coordinates in endpoints:
        assert_incident(model, coordinates, value)
    reconstructed = model.up(endpoints[0]) ^ model.up(endpoints[1])
    original = value.data / np.linalg.norm(value.data)
    result = reconstructed.data / np.linalg.norm(reconstructed.data)
    assert min(np.linalg.norm(original - result), np.linalg.norm(original + result)) < 1e-8
    assert widget.values[0] is value
    assert widget.view["span"] == pytest.approx(2)
    json.dumps(widget.scene, allow_nan=False)


@pytest.mark.parametrize("kind", ["circle", "sphere", "line", "plane", "flat point"])
def test_extracted_geometry_obeys_the_algebraic_incidence_equation(model, kind):
    p, q, r, s = points(model)
    value = {
        "circle": p ^ q ^ r,
        "sphere": p ^ q ^ r ^ s,
        "line": p ^ q ^ model.infinity,
        "plane": p ^ q ^ r ^ model.infinity,
        "flat point": p ^ model.infinity,
    }[kind]
    widget = cga3d(model, value)
    item = widget.scene[0]
    assert item["kind"] == model.classify(value).kind == kind
    geometry = item["geometry"]
    center = np.array(geometry["center"])
    if kind == "sphere":
        for direction in np.eye(3):
            assert_incident(model, center + geometry["radius"] * direction, value)
            assert_incident(model, center - geometry["radius"] * direction, value)
    elif kind == "circle":
        u, v = np.array(geometry["directions"])
        assert np.dot(u, v) == pytest.approx(0, abs=1e-12)
        for angle in (0, 0.7, 2, 4):
            assert_incident(model, center + geometry["radius"] * (np.cos(angle) * u + np.sin(angle) * v), value)
    else:
        assert_incident(model, center, value)
        for direction in geometry["directions"]:
            assert_incident(model, center + 3 * np.array(direction), value)


def test_dual_sphere_and_plane_use_the_same_cartesian_locus(model):
    p, q, r, s = points(model)
    for direct in (p ^ q ^ r ^ s, p ^ q ^ r ^ model.infinity):
        expected = cga3d(model, direct).scene[0]["geometry"]
        dual = model.dual(direct)
        # Vectors can be recognized automatically; explicit dual also works.
        for representation in ("auto", "dual"):
            actual = cga3d(model, dual, representation=representation).scene[0]["geometry"]
            assert actual["type"] == expected["type"]
            np.testing.assert_allclose(actual["center"], expected["center"], atol=1e-9)


def test_named_inputs_supply_bindings_and_stale_bindings_are_not_drawn(model):
    p, q, r, *_ = points(model)
    value = p ^ q
    bare = value.with_expr(Call("outer_product", (Symbol("P"), Symbol("Q"))))
    assert cga3d(model, bare).scene[0]["source_points"] == []
    sources = cga3d(model, p, q, bare).scene[2]["source_points"]
    assert [source["label"] for source in sources] == ["P", "Q"]
    for source, point in zip(sources, (p, q), strict=True):
        np.testing.assert_allclose(source["position"], model.coordinates(point), atol=1e-9)
    unbound = cga3d(model, value).scene[0]
    assert unbound["source_names"] == ["P", "Q"]
    assert [point["label"] for point in unbound["source_points"]] == ["P", "Q"]
    stale = cga3d(model, value, bindings={"P": r, "Q": q}).scene[0]
    assert [point["label"] for point in stale["source_points"]] == ["Q"]
    assert cga3d(model, value.without_expr(), bindings={"P": p}).scene[0]["source_names"] == []


@pytest.mark.parametrize("explicit_override", [False, True], ids=["snapshot", "explicit-binding"])
def test_circle_source_points_with_a_same_name_point_on_the_same_locus(model, explicit_override):
    p = model.up(1, 0, 0).named("P")
    q = model.up(0, 1, 0).named("Q")
    r = model.up(-1, 0, 0).named("R")
    circle = p ^ q ^ r
    scene_p = model.up(0, -1, 0).named("P")
    expected_p = model.up(0.6, 0.8, 0) if explicit_override else p
    for point in (p, q, r, scene_p, expected_p):
        assert_incident(model, model.coordinates(point), circle)

    bindings = {"P": expected_p} if explicit_override else None
    circle_item, scene_point_item = cga3d(model, circle, scene_p, bindings=bindings).scene

    assert circle_item["kind"] == model.classify(circle).kind == "circle"
    sources = circle_item["source_points"]
    assert [source["label"] for source in sources] == ["P", "Q", "R"]
    for source, point in zip(sources, (expected_p, q, r), strict=True):
        np.testing.assert_allclose(source["position"], model.coordinates(point), atol=1e-9)
    np.testing.assert_allclose(scene_point_item["geometry"]["center"], model.coordinates(scene_p), atol=1e-9)


def test_named_wedge_recovers_all_three_defining_points_without_bindings(model):
    p, q, r, *_ = points(model)
    value = p ^ q ^ r
    item = cga3d(model, value).scene[0]
    assert item["source_names"] == ["P", "Q", "R"]
    assert [point["label"] for point in item["source_points"]] == ["P", "Q", "R"]
    for source, original in zip(item["source_points"], (p, q, r), strict=True):
        np.testing.assert_allclose(source["position"], model.coordinates(original), atol=1e-9)
        assert_incident(model, source["position"], value)


@pytest.mark.parametrize("form", ["literal", "up", "named_coordinate_vector"])
def test_unnamed_wedge_operands_supply_the_defining_points(model, form):
    coordinates = ((1, 2, 3), (1, 3, 5), (3, 2, 1))
    if form == "literal":
        operands = [model.up(xyz, expr=False).with_expr() for xyz in coordinates]
    elif form == "up":
        operands = [model.up(xyz, expr=True) for xyz in coordinates]
    else:
        operands = [
            model.up(model.euclidean_vector(xyz).named(f"x{index}"), expr=True) for index, xyz in enumerate(coordinates)
        ]
    value = operands[0] ^ operands[1] ^ operands[2]
    sources = cga3d(model, value).scene[0]["source_points"]
    assert len(sources) == 3
    for source, xyz in zip(sources, coordinates, strict=True):
        np.testing.assert_allclose(source["position"], xyz, atol=1e-9)
        assert source["label"].startswith("up(")
        assert_incident(model, source["position"], value)


def test_names_without_point_construction_still_retain_point_values(model):
    p, q, r, *_ = points(model)
    operands = [point.without_expr() for point in (p, q, r)]
    assert all(point.expr is None for point in operands)
    sources = cga3d(model, operands[0] ^ operands[1] ^ operands[2]).scene[0]["source_points"]
    assert [source["label"] for source in sources] == ["P", "Q", "R"]


def test_unresolvable_or_unsupported_operands_stop_recovery_without_losing_geometry(model):
    p, q, r, *_ = points(model)
    value = p ^ q ^ r
    named_symbols = value.expr.operands[0].operands
    for unsafe in (Symbol("missing"), Call("negate", (Symbol("missing"),))):
        expression = Call("outer_product", (named_symbols[0], Call("outer_product", (unsafe, named_symbols[1]))))
        item = cga3d(model, value.with_expr(expression)).scene[0]
        assert item["geometry"]["type"] == "circle"
        assert [source["label"] for source in item["source_points"]] == ["P"]


def test_nondrawable_objects_do_not_fabricate_a_real_locus(model):
    p, q, r, *_ = points(model)
    for value in (model.algebra.scalar(0), p ^ p, model.infinity, model.algebra.scalar(1), p + (p ^ q)):
        widget = cga3d(model, value)
        assert widget.scene[0]["geometry"] is None
        assert widget.scene[0]["message"]
        assert widget.view["center"] == [0, 0, 0]
        assert widget.view["span"] == 10
    # A round-point vector of square -4 is dual to an imaginary sphere.
    imaginary = model.dual(model.round_point((1, 2, 3), radius_squared=4))
    item = cga3d(model, imaginary).scene[0]
    assert item["kind"] == "sphere"
    assert item["geometry"] is None
    assert "Imaginary" in item["message"]


def test_scene_updates_are_atomic_and_retain_the_original_values(model):
    p, q, *_ = points(model)
    widget = cga3d(model, p ^ q)
    old_values, old_scene, old_view = widget.values, widget.scene, widget.view
    with pytest.raises(TypeError):
        widget.set_objects([p, object()])
    assert widget.values == old_values
    assert widget.scene == old_scene
    assert widget.view == old_view
    assert widget.set_objects(p) is widget
    assert widget.values == (p,)
    assert widget.scene[0]["geometry"]["center"] == [1, 2, 3]
    assert widget.set_objects([]) is widget
    assert widget.scene == []
    assert widget.view["span"] == 10


@pytest.mark.parametrize("scale", [1e-12, -3, 1e12])
def test_projective_scaling_does_not_change_geometry(model, scale):
    p, q, *_ = points(model)
    value = p ^ q
    original = cga3d(model, value).scene[0]["geometry"]
    scaled = cga3d(model, scale * value).scene[0]["geometry"]
    np.testing.assert_allclose(scaled["center"], original["center"], atol=1e-8)
    assert scaled["radius"] == pytest.approx(original["radius"])


def test_unresolved_defining_points_do_not_discard_circle_geometry(model, monkeypatch):
    from galaga_anywidget import _cga3d_geometry

    p, q, r, *_ = points(model)

    def unresolved(*args, **kwargs):
        raise ValueError("unresolved point metadata")

    monkeypatch.setattr(_cga3d_geometry, "_operand_value", unresolved)
    item = cga3d(model, p ^ q ^ r).scene[0]
    assert item["geometry"]["type"] == "circle"
    assert item["source_points"] == []
    assert item["message"] == ""


@pytest.mark.parametrize(
    ("options", "error"),
    [
        ({"width": True}, ValueError),
        ({"height": 20}, ValueError),
        ({"height": True}, ValueError),
        ({"aspect_ratio": 0}, ValueError),
        ({"aspect_ratio": -1}, ValueError),
        ({"aspect_ratio": float("inf")}, TypeError),
        ({"aspect_ratio": True}, TypeError),
        ({"aspect_ratio": "3:2"}, TypeError),
        ({"opacity": 0}, ValueError),
        ({"opacity": 2}, ValueError),
        ({"opacity": float("nan")}, TypeError),
        ({"atol": -1}, ValueError),
        ({"atol": True}, TypeError),
        ({"structure": "yes"}, TypeError),
        ({"bindings": []}, TypeError),
        ({"representation": "unknown"}, ValueError),
    ],
)
def test_invalid_options_are_rejected(options, error):
    model = ConformalModel(Algebra(config=presets.cga(3), user_config_files=False))
    with pytest.raises(error):
        cga3d(model, **options)


def test_field_is_opt_in_and_updates_atomically(model):
    p, q, r, *_ = points(model)
    circle = p ^ q ^ r
    widget = cga3d(model, circle)
    assert widget.view["field"] is False
    assert "field" not in widget.scene[0]
    assert widget.set_objects(circle, field=True) is widget
    assert widget.view["field"] is True
    assert len(widget.scene[0]["field"]["samples"]) == 32
    old_values, old_scene, old_view = widget.values, widget.scene, widget.view
    for invalid in ("yes", 1, []):
        with pytest.raises(TypeError, match="field"):
            widget.set_objects(p, field=invalid)
        assert widget.values == old_values
        assert widget.scene == old_scene
        assert widget.view == old_view
        with pytest.raises(TypeError, match="field"):
            cga3d(model, p, field=invalid)
    widget.set_objects(p)
    assert widget.view["field"] is True
    assert widget.scene[0]["field"]["samples"]
    widget.set_objects(p, field=False)
    assert widget.view["field"] is False
    assert "field" not in widget.scene[0]


@pytest.mark.parametrize("kind", ["point", "circle", "sphere", "plane", "rotor"])
def test_field_images_match_the_sandwich_action_and_known_geometry(model, kind):
    p, q, r, s = (model.up(xyz, expr=False) for xyz in ((1, 0, 0), (0, 1, 0), (-1, 0, 0), (0, 0, 1)))
    e1, e2, _ = model.euclidean_basis_vectors(expr=False)
    operators = {
        "point": p,
        "circle": p ^ q ^ r,
        "sphere": p ^ q ^ r ^ s,
        "plane": p ^ q ^ r ^ model.infinity,
        "rotor": exp(-0.3 * (e1 ^ e2)),
    }
    value = operators[kind]
    widget = cga3d(model, value, field=True)
    field = widget.scene[0]["field"]
    assert len(field["samples"]) == 32
    assert field["skipped"] == 0
    assert field["message"] == ""
    low = np.array(widget.view["center"]) - widget.view["span"] / 2
    high = np.array(widget.view["center"]) + widget.view["span"] / 2
    for sample in field["samples"]:
        start, end = np.array(sample["start"]), np.array(sample["end"])
        image = value * model.up(start, expr=False) * reverse(value)
        assert model.classify(image).kind == "round point"
        np.testing.assert_allclose(end, model.coordinates(image), atol=1e-8)
        if kind == "point":
            expected = [1, 0, 0]
        elif kind == "plane":
            expected = start * [1, 1, -1]
        elif kind == "sphere":
            expected = start / np.dot(start, start)
        elif kind == "circle":
            expected = start * [1, 1, -1] / np.dot(start, start)
        else:
            cosine, sine = np.cos(0.6), np.sin(0.6)
            expected = [cosine * start[0] - sine * start[1], sine * start[0] + cosine * start[1], start[2]]
        np.testing.assert_allclose(end, expected, atol=1e-8)
        assert np.all(start >= low - 1e-8) and np.all(start <= high + 1e-8)
        assert np.all(end >= low - 1e-8) and np.all(end <= high + 1e-8)
    json.dumps(widget.scene, allow_nan=False)


def test_field_samples_are_stable_under_redraw_and_projective_scale(model):
    p, q, r, *_ = points(model)
    value = p ^ q ^ r
    widget = cga3d(model, value, field=True)
    original = widget.scene[0]["field"]["samples"]
    widget.set_objects(value)
    assert widget.scene[0]["field"]["samples"] == original
    for scale in (1e-12, -3, 1e12):
        samples = cga3d(model, scale * value, field=True).scene[0]["field"]["samples"]
        for actual, expected in zip(samples, original, strict=True):
            np.testing.assert_allclose(actual["start"], expected["start"], atol=1e-8)
            np.testing.assert_allclose(actual["end"], expected["end"], atol=1e-8)


def test_field_skips_invalid_images_and_reports_them(model):
    from galaga_anywidget._cga3d_field import transformation_field

    frame = {"center": [0, 0, 0], "span": 10}
    zero = cga3d(model, model.algebra.scalar(0), field=True)
    assert zero.scene[0]["field"] == {"samples": [], "skipped": 32, "message": "No finite conformal point images"}
    infinite = cga3d(model, model.infinity, field=True).scene[0]["field"]
    assert infinite["samples"] == []
    assert infinite["skipped"] == 32
    # Mixing scalar and vector parts sends these points into mixed grades.
    e1, *_ = model.euclidean_basis_vectors(expr=False)
    value = 1 + e1
    field = transformation_field(model, value, None, frame, atol=1e-9)
    assert field["samples"] == []
    assert field["skipped"] == 32
    assert field["message"] == "No finite conformal point images"


def test_field_skips_one_unresolved_image_without_discarding_the_others(model, monkeypatch):
    from galaga_anywidget._cga3d_field import transformation_field

    original_coordinates = type(model).coordinates
    calls = 0

    def coordinates(self, image, **kwargs):
        nonlocal calls
        calls += 1
        if calls == 1:
            raise ValueError("unresolved image")
        return original_coordinates(self, image, **kwargs)

    monkeypatch.setattr(type(model), "coordinates", coordinates)
    field = transformation_field(model, model.algebra.scalar(1), None, {"center": [0, 0, 0], "span": 10}, atol=1e-9)
    assert field["skipped"] == 1
    assert len(field["samples"]) == 31
    for sample in field["samples"]:
        np.testing.assert_allclose(sample["start"], sample["end"], atol=1e-8)


def test_field_recovers_only_null_points_not_arbitrary_round_vectors(model, monkeypatch):
    from galaga_anywidget import _cga3d_field

    # Sampling non-null round vectors instead of points must not create arrows.
    monkeypatch.setattr(
        type(model), "up", lambda self, position, **kwargs: self.round_point(position, radius_squared=1)
    )
    field = _cga3d_field.transformation_field(
        model, model.algebra.scalar(1), None, {"center": [0, 0, 0], "span": 10}, atol=1e-9
    )
    assert field["samples"] == []
    assert field["skipped"] == 32


@pytest.mark.parametrize("kind", ["dipole", "circle", "line", "rotation", "null"])
def test_rotor_field_uses_the_bivector_exponential_and_can_reverse_its_flow(model, kind):
    p, q, r = (model.up(xyz, expr=False) for xyz in ((1, 0, 0), (0, 1, 0), (-1, 0, 0)))
    e1, e2, _ = model.euclidean_basis_vectors(expr=False)
    values = {
        "dipole": p ^ q,
        "circle": p ^ q ^ r,
        "line": p ^ q ^ model.infinity,
        "rotation": e1 ^ e2,
        "null": e1 ^ model.infinity,
    }
    value = values[kind]
    generator = model.dual(value) if kind in {"circle", "line"} else value
    reference_starts = None
    for strength in (0, 0.01, 0.1, -0.1):
        widget = cga3d(model, value, field=True, field_strength=strength)
        samples = widget.scene[0]["field"]["samples"]
        assert len(samples) == 32
        starts = [sample["start"] for sample in samples]
        if reference_starts is None:
            reference_starts = starts
        else:
            assert starts == reference_starts
        rotor = exp(-0.25 * strength * generator / 2)
        backward = exp(0.25 * strength * generator / 2)
        np.testing.assert_allclose((rotor * reverse(rotor)).data, model.algebra.scalar(1).data, atol=1e-10)
        for sample in samples:
            point = model.up(sample["start"], expr=False)
            image = rotor * point * reverse(rotor)
            np.testing.assert_allclose(sample["end"], model.coordinates(image), atol=1e-8)
            restored = backward * model.up(sample["end"], expr=False) * reverse(backward)
            np.testing.assert_allclose(model.coordinates(restored), sample["start"], atol=1e-8)
            if strength == 0:
                np.testing.assert_allclose(sample["end"], sample["start"], atol=1e-8)
            if kind == "null":
                expected = np.array(sample["start"]) + [-0.25 * strength * model.null_pair, 0, 0]
                np.testing.assert_allclose(sample["end"], expected, atol=1e-8)


def test_rotor_strength_controls_rotation_rate_and_retains_generator_coefficients(model):
    e1, e2, _ = model.euclidean_basis_vectors(expr=False)
    value = e1 ^ e2
    small = cga3d(model, value, field=True, field_strength=0.1).scene[0]["field"]["samples"]
    large = cga3d(model, value, field=True, field_strength=0.2).scene[0]["field"]["samples"]
    doubled = cga3d(model, 2 * value, field=True, field_strength=0.1).scene[0]["field"]["samples"]
    for a, b, c in zip(small, large, doubled, strict=True):
        assert a["start"] == b["start"] == c["start"]
        assert np.linalg.norm(np.array(a["end"]) - a["start"]) < np.linalg.norm(np.array(b["end"]) - b["start"])
        np.testing.assert_allclose(b["end"], c["end"], atol=1e-10)
        angle = 0.25 * 0.1
        x, y, z = a["start"]
        np.testing.assert_allclose(
            a["end"], [np.cos(angle) * x - np.sin(angle) * y, np.sin(angle) * x + np.cos(angle) * y, z]
        )


def test_rotor_strength_validation_preservation_and_return_to_direct_action(model):
    p, q, *_ = points(model)
    value = p ^ q
    widget = cga3d(model, value, field=True, field_strength=0.1)
    for invalid in (True, "0.1", float("nan"), float("inf"), []):
        old_scene, old_view = widget.scene, widget.view
        with pytest.raises(TypeError, match="field_strength"):
            widget.set_objects(value, field_strength=invalid)
        assert widget.scene == old_scene
        assert widget.view == old_view
        with pytest.raises(TypeError, match="field_strength"):
            cga3d(model, value, field_strength=invalid)
    samples = widget.scene[0]["field"]["samples"]
    widget.set_objects(value)
    assert widget.view["field_strength"] == 0.1
    assert widget.scene[0]["field"]["samples"] == samples
    widget.set_objects(value, field_strength=0)
    assert widget.view["field_strength"] == 0
    for sample in widget.scene[0]["field"]["samples"]:
        np.testing.assert_allclose(sample["start"], sample["end"], atol=1e-8)
    widget.set_objects(value, field_strength=None)
    assert widget.view["field_strength"] is None
    assert widget.scene == cga3d(model, value, field=True).scene


def test_rotor_fields_explain_unsupported_generators_and_unresolved_exponentials(model, monkeypatch):
    from galaga_anywidget import _cga3d_field

    p, q, r, s = points(model)
    for value in (p, p ^ q ^ r ^ s, p ^ q ^ r ^ model.infinity):
        field = cga3d(model, value, field=True, field_strength=0.1).scene[0]["field"]
        assert field["samples"] == []
        assert "bivector generator" in field["message"]
        assert field["skipped"] == 0

    def unresolved(*args, **kwargs):
        raise ValueError("exponential is numerically unresolved")

    monkeypatch.setattr(_cga3d_field, "exp", unresolved)
    field = cga3d(model, p ^ q, field=True, field_strength=0.1).scene[0]["field"]
    assert field["samples"] == []
    assert "exponential is numerically unresolved" in field["message"]


@pytest.mark.parametrize("kind", ["rotation", "translation", "circle", "line", "dipole"])
@pytest.mark.parametrize("strength", [-0.1, 0, 0.1])
def test_animation_matrix_matches_repeated_geometric_actions_in_model_coordinates(model, kind, strength):
    e1, e2, _ = model.euclidean_basis_vectors(expr=False)
    p, q, r = (model.up(xyz, expr=False) for xyz in ((1, 0, 0), (0, 1, 0), (-1, 0, 0)))
    value = {
        "rotation": e1 ^ e2,
        "translation": e1 ^ model.infinity,
        "circle": p ^ q ^ r,
        "line": p ^ q ^ model.infinity,
        "dipole": p ^ q,
    }[kind]
    widget = cga3d(model, value, field=True, field_strength=strength, animate=True)
    field = widget.scene[0]["field"]
    action = field["animation"]
    matrix = np.asarray(action["matrix"])
    factor = action["embedding_factor"]
    assert matrix.shape == (5, 5)
    assert factor == -1 / (2 * model.null_pair)
    spawn = action["spawn"]
    assert spawn["scale"] > 0
    assert len(spawn["center"]) == 3
    for sample in field["samples"]:
        distance = np.linalg.norm(np.asarray(sample["start"]) - spawn["center"])
        assert 0.5 * spawn["scale"] <= distance <= 2 * spawn["scale"]
    generator = model.dual(value) if kind in {"circle", "line"} else value
    rotor = exp(-0.25 * strength * generator / 2)
    for sample in field["samples"][::8]:
        point = model.up(sample["start"], expr=False)
        xyz = np.array(sample["start"])
        for _ in range(20):
            image = matrix @ np.r_[1, xyz, factor * np.dot(xyz, xyz)]
            xyz = image[1:4] / image[0]
            point = rotor * point * reverse(rotor)
            np.testing.assert_allclose(xyz, model.coordinates(point), atol=1e-7, rtol=1e-7)
    assert widget.view["animate"] is True
    assert widget.view["trail_steps"] == 10
    json.dumps(widget.scene, allow_nan=False)


def test_animation_settings_are_validated_and_updated_atomically(model):
    e1, e2, _ = model.euclidean_basis_vectors(expr=False)
    value = e1 ^ e2
    for options, error, message in (
        ({"animate": 1}, TypeError, "animate"),
        ({"animate": True}, ValueError, "field=True"),
        ({"field": True, "animate": "invalid"}, TypeError, "animate"),
        ({"field": True, "animate": "interpolate", "field_strength": 0.1}, ValueError, "field_strength=None"),
        *[({"trail_steps": bad}, ValueError, "trail_steps") for bad in (True, 0, 101, 2.5, "10")],
    ):
        with pytest.raises(error, match=message):
            cga3d(model, value, **options)
    widget = cga3d(model, value, field=True, field_strength=0.1, animate=True, trail_steps=3)
    scene, view = widget.scene, widget.view
    for options in ({"field": False}, {"trail_steps": 0}, {"animate": 1}):
        with pytest.raises((TypeError, ValueError)):
            widget.set_objects(value, **options)
        assert widget.scene == scene
        assert widget.view == view
    widget.set_objects(value)
    assert widget.scene == scene
    assert widget.view == view
    widget.set_objects(value, animate=False, field_strength=None, trail_steps=5)
    assert widget.view["animate"] is False
    assert widget.view["trail_steps"] == 5
    assert "animation" not in widget.scene[0]["field"]


def test_animation_reports_unresolved_vector_action_and_retains_static_field(model, monkeypatch):
    from galaga_anywidget import _cga3d_field

    def unresolved(*args, **kwargs):
        raise ValueError("invalid vector action")

    monkeypatch.setattr(_cga3d_field, "_animation_action", unresolved)
    e1, e2, _ = model.euclidean_basis_vectors(expr=False)
    field = cga3d(model, e1 ^ e2, field=True, field_strength=0.1, animate=True).scene[0]["field"]
    assert len(field["samples"]) == 32
    assert "animation" not in field
    assert "Animation unavailable: invalid vector action" in field["message"]


def test_animation_rejects_actions_that_do_not_preserve_vectors_and_metric(model):
    from galaga_anywidget._cga3d_field import _animation_action

    e1, *_ = model.euclidean_basis_vectors(expr=False)
    for operator in (model.algebra.scalar(0), 1 + e1):
        with pytest.raises(ValueError, match="numerically unresolved"):
            _animation_action(model, operator, atol=1e-9)


@pytest.mark.parametrize("kind", ["plane", "sphere", "point"])
def test_interpolated_fields_derive_the_direct_mapping_and_sampling_region(model, kind):
    e1, *_ = model.euclidean_basis_vectors(expr=False)
    value = {
        "plane": model.dual(e1 - 1 / model.null_pair * model.infinity),
        "sphere": model.dual(model.origin + 1 / (2 * model.null_pair) * model.infinity),
        "point": model.up(1, 2, 3, expr=False),
    }[kind]
    widget = cga3d(model, value, field=True, animate="interpolate")
    field = widget.scene[0]["field"]
    action = field["animation"]
    assert action["mode"] == "interpolate"
    assert widget.view["field_strength"] is None
    matrix = np.asarray(action["matrix"])
    for sample in field["samples"]:
        start = np.array(sample["start"])
        image = matrix @ np.r_[1, start, action["embedding_factor"] * np.dot(start, start)]
        destination = image[1:4] / image[0]
        np.testing.assert_allclose(destination, sample["end"], atol=1e-8)
        expected = (
            np.array([2 - start[0], start[1], start[2]])
            if kind == "plane"
            else start / np.dot(start, start)
            if kind == "sphere"
            else [1, 2, 3]
        )
        np.testing.assert_allclose(destination, expected, atol=1e-8)
    widget.set_objects(value)
    assert widget.view["animate"] == "interpolate"
    widget.set_objects(value, animate=True)
    if kind == "point":
        assert "animation" not in widget.scene[0]["field"]
        assert "unresolved" in widget.scene[0]["field"]["message"]
    else:
        assert widget.scene[0]["field"]["animation"]["mode"] == "flow"


@pytest.mark.parametrize("kind", ["translation", "rotation", "dilation"])
def test_composed_objects_animate_the_actual_successive_actions(model, kind):
    e1, e2, _ = model.euclidean_basis_vectors(expr=False)
    first = model.dual(e1)
    if kind == "translation":
        second = model.dual(e1 - 0.05 / model.null_pair * model.infinity)
    elif kind == "rotation":
        second = model.dual(np.cos(0.025) * e1 + np.sin(0.025) * e2)
    else:
        first = model.dual(model.origin + 1 / (2 * model.null_pair) * model.infinity)
        second = model.dual(model.origin + 0.99**2 / (2 * model.null_pair) * model.infinity)
    operator = second * first
    widget = cga3d(model, operator, field=True, animate=True)
    action = widget.scene[0]["field"]["animation"]
    assert action["mode"] == "flow"
    matrix = np.asarray(action["matrix"])
    for scale in (1, -3, 1e-12, 1e12):
        scaled = cga3d(model, scale * operator, field=True, animate=True)
        np.testing.assert_allclose(scaled.scene[0]["field"]["animation"]["matrix"], matrix, atol=1e-9)
    start = np.array([2.0, 3.0, 4.0])
    point = model.up(start, expr=False)
    xyz = start.copy()
    for step in range(1, 21):
        # Confirm product order: first reflection/inversion, then second.
        intermediate = first * point * reverse(first)
        point = second * intermediate * reverse(second)
        # Point coordinates are projective; avoid accumulating the arbitrary
        # dual-blade scale (especially with a rescaled null pair).
        point = point.without_expr() / max(abs(point.data))
        image = matrix @ np.r_[1, xyz, action["embedding_factor"] * np.dot(xyz, xyz)]
        xyz = image[1:4] / image[0]
        np.testing.assert_allclose(xyz, model.coordinates(point), atol=1e-7)
        if kind == "translation":
            expected = start + [step * 0.1, 0, 0]
        elif kind == "rotation":
            angle = step * 0.05
            expected = [2 * np.cos(angle) - 3 * np.sin(angle), 2 * np.sin(angle) + 3 * np.cos(angle), 4]
        else:
            expected = start * 0.99 ** (2 * step)
        np.testing.assert_allclose(xyz, expected, atol=1e-7)


def test_default_and_custom_viewport_sizes():
    model = ConformalModel(Algebra(config=presets.cga(3), user_config_files=False))
    default = cga3d(model)
    assert default.view["width"] == 640
    assert default.view["height"] == round(640 / 1.5)
    assert default.view["aspect_ratio"] == 1.5
    compact = cga3d(model, width=360)
    assert compact.view["height"] == 240
    assert compact.view["aspect_ratio"] == 1.5
    smallest = cga3d(model, width=240)
    assert smallest.view["height"] == 160
    square = cga3d(model, width=480, aspect_ratio=1)
    assert square.view["height"] == 480
    assert square.view["aspect_ratio"] == 1
    fixed = cga3d(model, width=600, height=300)
    assert fixed.view["height"] == 300
    assert fixed.view["aspect_ratio"] is None


def test_wrong_models_values_and_bindings_are_rejected():
    model = ConformalModel(Algebra(config=presets.cga(3), user_config_files=False))
    other = ConformalModel(Algebra(config=presets.cga(3), user_config_files=False))
    with pytest.raises(TypeError, match="ConformalModel"):
        cga3d(object())
    with pytest.raises(ValueError, match="spatial_dim"):
        cga3d(ConformalModel(Algebra(config=presets.cga(2), user_config_files=False)))
    with pytest.raises(ValueError, match="model's algebra"):
        cga3d(model, other.up(1, 2, 3))
    with pytest.raises(ValueError, match="model's algebra"):
        cga3d(model, bindings={"P": other.up(1, 2, 3)})
    with pytest.raises(TypeError, match="nonempty strings"):
        cga3d(model, bindings={1: model.origin})
    with pytest.raises(TypeError, match="multivector or a sequence"):
        cga3d(model, "point")
    assert isinstance(cga3d(model), CGA3DPlot)

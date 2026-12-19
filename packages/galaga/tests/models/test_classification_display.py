"""Notebook presentation of immutable CGA classification results."""

from dataclasses import FrozenInstanceError, replace
from math import sqrt

import pytest

from galaga import Algebra, DisplayPolicy, outer_product, presets
from galaga.models import CGAClassification, ConformalModel


@pytest.fixture(params=(2, 3), ids=("cga-2d", "cga-3d"))
def model(request):
    return ConformalModel(Algebra(config=presets.cga(request.param), user_config_files=False))


def circle_classification(model):
    coordinates = ((1, 0), (0, 1), (-1, 0))
    if model.spatial_dim == 3:
        coordinates = tuple((*point, 0) for point in coordinates)
    circle = outer_product(*(model.point(point) for point in coordinates))
    return model.classify(circle)


def test_circle_markdown_contains_structural_fields_and_derived_properties(model):
    result = circle_classification(model)
    properties = dict(result.properties)
    assert properties["radius_squared"] == pytest.approx(1)
    assert properties["center"] == (0.0,) * model.spatial_dim

    assert result._repr_markdown_() == (
        "**CGA classification: circle**\n\n"
        "| Property | Value |\n"
        "| --- | --- |\n"
        "| Grade | 3 |\n"
        "| Representation | direct |\n"
        "| Simple | True |\n"
        "| Finite | True |\n"
        "| Flat | False |\n"
        f"| Center | {str((0,) * model.spatial_dim)} |\n"
        "| Radius squared | 1 |\n"
        "| Real | True |"
    )


def test_dual_classification_displays_its_actual_grade_and_representation(model):
    coordinates = (1, 2) if model.spatial_dim == 2 else (1, 2, 3)
    point = model.point(coordinates)
    value = point ^ model.infinity
    result = model.classify(model.dual(value), representation="dual")

    assert result.kind == "flat point"
    assert result.grade == model.algebra.n - 2
    markdown = result._repr_markdown_()
    assert f"| Grade | {result.grade} |" in markdown
    assert "| Representation | dual |" in markdown
    assert "| Flat | True |" in markdown


def test_unknown_false_and_zero_are_distinct_in_markdown(model):
    unknown = model.classify(model.algebra.scalar(0))._repr_markdown_()
    assert unknown.startswith("**CGA classification: zero**")
    for field in ("Grade", "Representation", "Simple", "Finite", "Flat"):
        assert f"| {field} | Not determined |" in unknown

    scalar = model.classify(model.algebra.scalar(1))._repr_markdown_()
    assert "| Grade | 0 |" in scalar
    infinity = model.classify(model.infinity)._repr_markdown_()
    assert "| Finite | False |" in infinity
    assert "| Flat | True |" in infinity


def test_markdown_does_not_change_data_equality_repr_or_immutability(model):
    result = circle_classification(model)
    original = replace(result)
    representation = repr(result)

    assert result._repr_markdown_() == result._repr_markdown_()
    assert result == original
    assert repr(result) == representation
    with pytest.raises(FrozenInstanceError):
        result.kind = "changed"


def test_markdown_escapes_names_diagnostics_and_multiline_table_content():
    result = CGAClassification(
        "cga",
        "general *object* | <tag>",
        None,
        None,
        False,
        None,
        (("reason", "a|b\n<script>\r\n`code` $x$"),),
    )

    markdown = result._repr_markdown_()
    assert markdown.startswith(r"**CGA classification: general \*object\* \| &lt;tag&gt;**")
    assert r"| Reason | a\|b<br>&lt;script&gt;<br>\`code\` \$x\$ |" in markdown
    assert "<script>" not in markdown


def test_actual_circle_center_uses_algebra_rounding_and_preserves_raw_coordinates():
    model = ConformalModel(Algebra(config=presets.cga(3), user_config_files=False))
    samples = (model.point(2, 2.5, 4), model.point(1, 3.5, 4), model.point(0, 2.5, 4))
    result = model.classify(outer_product(*samples))
    center = dict(result.properties)["center"]

    assert center == pytest.approx((1, 2.5, 4))
    assert "| Center | (1, 2.5, 4) |" in result._repr_markdown_()
    assert "| Radius squared | 1 |" in result._repr_markdown_()
    assert dict(result.properties)["center"] == center


@pytest.mark.parametrize("precision, expected", ((2, "1.2"), (6, "1.23457"), (12, "1.23456789123")))
@pytest.mark.parametrize("representation", ("direct", "dual"))
def test_scalar_properties_use_custom_algebra_precision(precision, expected, representation):
    model = ConformalModel(
        Algebra(config=presets.cga(3), display=DisplayPolicy(coefficient_precision=precision), user_config_files=False)
    )
    radius = sqrt(1.23456789123)
    value = outer_product(model.point(1 + radius, 2, 3), model.point(1, 2 + radius, 3), model.point(1 - radius, 2, 3))
    if representation == "dual":
        value = model.dual(value)
    result = model.classify(value, representation=representation)

    assert dict(result.properties)["radius_squared"] == pytest.approx(1.23456789123)
    assert f"| Radius squared | {expected} |" in result._repr_markdown_()


def test_coordinate_properties_and_small_values_use_the_captured_display_policy(model):
    presentation = model.algebra.presentation.with_display(DisplayPolicy(coefficient_precision=3, zero_tolerance=1e-6))
    with model.algebra.use_presentation(presentation):
        captured = circle_classification(model)
        result = replace(
            captured, properties=(("center", (1.23456789, -1e-7)), ("radius_squared", 1e-7), ("real", True))
        )

    assert "| Center | (1.23, 0) |" in result._repr_markdown_()
    assert "| Radius squared | 0 |" in result._repr_markdown_()
    assert "| Real | True |" in result._repr_markdown_()
    assert dict(result.properties)["center"] == (1.23456789, -1e-7)
    default = circle_classification(model)
    assert captured == default
    assert repr(captured) == repr(default)


def test_marimo_automatically_uses_the_markdown_representation(model):
    formatting = pytest.importorskip("marimo._output.formatting")
    result = circle_classification(model)

    formatted = formatting.try_format(result)

    assert formatted.exception is None
    assert formatted.mimetype == "text/html"
    assert "<table>" in formatted.data
    assert "CGA classification: circle" in formatted.data
    assert "Radius squared" in formatted.data

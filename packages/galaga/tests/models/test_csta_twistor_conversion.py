"""Numerical checks of the conversion functions in the editable Marimo example."""

import sys
from pathlib import Path

import numpy as np
import pytest

from galaga import exp

pytestmark = pytest.mark.skipif(sys.version_info < (3, 14), reason="Marimo t-strings require Python 3.14")


@pytest.fixture(scope="module")
def converters():
    pytest.importorskip("marimo")
    root = Path(__file__).resolve().parents[4]
    with pytest.MonkeyPatch.context() as patch:
        for directory in (root, root / "packages/galaga_marimo", root / "packages/galaga_matrix"):
            patch.syspath_prepend(str(directory))
        from examples.spacetime.csta_twistor_conversion import app

        _, definitions = app.run()
        yield definitions


def test_columns_and_actions_match_clifford_products(converters):
    d = converters
    algebra = d["model"].algebra
    z = np.array([1 + 2j, -0.5, 0.4j, 2 - 1j])
    psi = d["to_spinor"](z)
    assert (psi * d["P"]).almost_equal(psi)
    np.testing.assert_allclose(d["to_column"](algebra.I * psi), 1j * z, atol=1e-12)
    assert d["twistor_norm"](z) == pytest.approx(2 * np.vdot(z[:2], z[2:]).real)
    assert d["twistor_kind"](z) == "non-null"
    for grade in (0, 2, 4, 6):
        for blade in algebra.basis_blades(grade):
            action = d["to_matrix"](blade)
            np.testing.assert_allclose(action @ z, d["to_column"](blade * psi), atol=1e-12)
            assert d["from_matrix"](action).almost_equal(blade)
    with pytest.raises(ValueError):
        d["to_column"](algebra.scalar(1))
    with pytest.raises(ValueError):
        d["to_matrix"](d["model"].origin)


@pytest.mark.parametrize("q", [(0, 0, 0, 0), (1, 1, 0, 0), (0.5, -1, 2, 0.25), (1, 0.2, -0.3, 0.4)])
def test_incidence_and_event_recovery_survive_complex_basis_changes(converters, q):
    d = converters
    model = d["model"]
    event = model.event(q)
    line = d["event_to_line"](-3 * event)
    Q = 1j * line[:2]
    np.testing.assert_allclose(Q, Q.conj().T, atol=1e-12)
    assert np.linalg.det(Q) == pytest.approx(float(model.spacetime_vector(q) ** 2), abs=1e-12)
    for basis in (np.diag([1j, 1]), np.array([[1, 1], [1j, 1]]), np.diag([1e-60, 1e60j])):
        pair = line @ basis
        for column in pair.T:
            spinor = d["to_spinor"](column / np.max(np.abs(column)))
            np.testing.assert_allclose((event * spinor).data, 0, atol=1e-12)
        assert d["line_to_event"](pair).almost_equal(event)
    for blade in model.algebra.basis_blades(2):
        rotor = exp(0.05 * blade)
        expected = model.homogenize(rotor * event * ~rotor)
        actual = d["line_to_event"](d["to_matrix"](rotor) @ line)
        assert actual.almost_equal(expected)


def test_projective_ray_recovers_incident_events_and_direction(converters):
    d = converters
    model = d["model"]
    q = np.array([0.7, 0.2, -0.3, 0.4])
    z = d["event_to_line"](model.event(q)) @ np.array([1, 0.4 + 0.3j])
    assert d["twistor_kind"](z) == "null"
    anchor, velocity = d["twistor_to_ray"]((2 - 3j) * z)
    np.testing.assert_allclose(anchor + q[0] * velocity, q[1:], atol=1e-12)
    assert float(model.spacetime_vector((1, *velocity)) ** 2) == pytest.approx(0, abs=1e-12)
    a, b = [model.event(t, *(anchor + t * velocity)) for t in (-1, 2)]
    assert model.classify(a ^ b).kind == "lightlike line"
    back = d["ray_to_twistor"](a, b)
    assert np.linalg.matrix_rank(np.column_stack([z, back]), tol=1e-12) == 1
    for event in (a, b):
        np.testing.assert_allclose((event * d["to_spinor"](back)).data, 0, atol=1e-12)


def test_invalid_incidence_is_rejected(converters):
    d = converters
    model = d["model"]
    origin = d["event_to_line"](model.origin)
    later = model.event(1, 0, 0, 0)
    for column, kind in (([0, 0, 0, 0], "zero"), ([1, 0, 0, 0], "boundary"), ([1, 0, 1, 0], "non-null")):
        assert d["twistor_kind"](column) == kind
        with pytest.raises(ValueError):
            d["twistor_to_ray"](column)
    for event in (model.origin, later):
        with pytest.raises(ValueError):
            d["ray_to_twistor"](model.origin, event)
    for event in (model.infinity, model.origin + model.infinity):
        with pytest.raises(ValueError):
            d["event_to_line"](event)
    # Both columns are null, but their two light rays do not meet.
    skew = np.column_stack([origin[:, 0], d["event_to_line"](later) @ [1j, 1]])
    for pair in (origin[:, [0, 0]], np.eye(4)[:, :2], skew):
        with pytest.raises(ValueError):
            d["line_to_event"](pair)

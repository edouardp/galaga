"""Contraction syntax must preserve grade selection, metric signs, and ownership."""

import operator

import numpy as np
import pytest

from galaga.core import Algebra, grade, left_contraction, right_contraction

GRAMS = (
    pytest.param(np.eye(2), id="euclidean"),
    pytest.param(-np.eye(2), id="negative-definite"),
    pytest.param(np.diag([1.0, -1.0]), id="indefinite"),
    pytest.param(np.diag([2.0, -3.0]), id="scaled-diagonal"),
    pytest.param(np.array([[2.0, 0.5], [0.5, -1.0]]), id="oblique"),
    pytest.param(np.array([[1.0, 1.0], [1.0, 1.0]]), id="singular-oblique"),
    pytest.param(np.diag([1.0, 1.0, 1.0, 0.0]), id="pga"),
    pytest.param(np.zeros((3, 3)), id="exterior"),
    pytest.param(np.array([[0.0, -1.0], [-1.0, 0.0]]), id="null-pair"),
    pytest.param(
        np.array([[1, 0, 0, 0, 0], [0, 1, 0, 0, 0], [0, 0, 1, 0, 0], [0, 0, 0, 0, -1], [0, 0, 0, -1, 0]]),
        id="native-cga",
    ),
    pytest.param(
        np.array(
            [
                [1, 0, 0, 0, 0, 0],
                [0, -1, 0, 0, 0, 0],
                [0, 0, -1, 0, 0, 0],
                [0, 0, 0, -1, 0, 0],
                [0, 0, 0, 0, 0, -1],
                [0, 0, 0, 0, -1, 0],
            ]
        ),
        id="native-csta",
    ),
)


@pytest.mark.parametrize("gram", GRAMS)
def test_vector_bivector_operators_derive_signs_from_the_gram_matrix(gram):
    algebra = Algebra(gram=gram)
    # Include the null vectors in PGA/CGA/CSTA rather than testing only their
    # Euclidean subalgebra. The two-dimensional cases use both generators.
    p, q = algebra.n - 2, algebra.n - 1
    first, second = algebra.basis_vectors()[p:]
    plane = first ^ second
    vector = 2 * first + 3 * second
    expected = (2 * gram[p, p] + 3 * gram[q, p]) * second - (2 * gram[p, q] + 3 * gram[q, q]) * first

    assert vector << plane == left_contraction(vector, plane) == expected
    assert plane >> vector == right_contraction(plane, vector) == -expected
    assert plane << vector == vector >> plane == 0
    assert first << second == first >> second == gram[p, q]
    assert (vector << plane).algebra is algebra
    assert (plane >> vector).algebra is algebra


@pytest.mark.parametrize("gram", GRAMS)
@pytest.mark.parametrize("scalar", (-2, -0.5))
def test_scalar_contractions_select_the_correct_operand_grades(gram, scalar):
    algebra = Algebra(gram=gram)
    first, second = algebra.basis_vectors()[-2:]
    value = 3 + 2 * first - second + 4 * (first ^ second)
    data = value.data.copy()

    assert scalar << value == value >> scalar == scalar * value
    assert value << scalar == scalar >> value == 3 * scalar
    for result in (scalar << value, value >> scalar, value << scalar, scalar >> value):
        assert result.algebra is algebra
    np.testing.assert_array_equal(value.data, data)


@pytest.mark.parametrize("gram", GRAMS)
def test_mixed_grade_operators_match_reference_homogeneous_products(gram):
    algebra = Algebra(gram=gram)
    reference = Algebra(gram=gram, product_backend="reference")
    left_data = np.arange(algebra.dim) % 7 - 3
    right_data = np.arange(algebra.dim)[::-1] % 5 - 2
    left, right = algebra.multivector(left_data), algebra.multivector(right_data)
    reference_left, reference_right = reference.multivector(left_data), reference.multivector(right_data)
    expected_left, expected_right = reference.scalar(0), reference.scalar(0)
    for r in range(algebra.n + 1):
        for s in range(algebra.n + 1):
            product = grade(reference_left, r) * grade(reference_right, s)
            if r <= s:
                expected_left += grade(product, s - r)
            if r >= s:
                expected_right += grade(product, r - s)

    for actual, expected in ((left << right, expected_left), (left >> right, expected_right)):
        assert actual.algebra is algebra
        np.testing.assert_allclose(actual.data, expected.data, rtol=0, atol=1e-12)
    np.testing.assert_array_equal(left.data, left_data)
    np.testing.assert_array_equal(right.data, right_data)


@pytest.mark.parametrize("operation", (operator.lshift, operator.rshift), ids=("left", "right"))
def test_contraction_operators_reject_separate_algebra_owners(operation):
    left = Algebra(2).blade(1)
    right = Algebra(2).blade(3)
    with pytest.raises(ValueError, match="different algebras"):
        operation(left, right)


@pytest.mark.parametrize("operation", (operator.lshift, operator.rshift), ids=("left", "right"))
@pytest.mark.parametrize("reflected", (False, True))
def test_unsupported_operands_raise_through_python_dispatch(operation, reflected):
    value = Algebra(2).blade(1)
    operands = (object(), value) if reflected else (value, object())
    with pytest.raises(TypeError):
        operation(*operands)

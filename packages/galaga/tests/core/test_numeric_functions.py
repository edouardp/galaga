"""Numerical functions that cannot be reduced to finite algebraic helpers."""

from __future__ import annotations

from fractions import Fraction
from math import pi

import numpy as np
import pytest

from galaga.core import (
    Algebra,
    Multivector,
    exp,
    geometric_product,
    is_scalar,
    log,
    outercos,
    outerexp,
    outersin,
    outertan,
    reverse,
    scalar_sqrt,
    sqrt,
)


def taylor_exponential(value: Multivector, *, max_terms: int = 160) -> Multivector:
    """Evaluate an independent, unscaled geometric Taylor series."""
    result = value.algebra.identity
    term = value.algebra.identity
    for order in range(1, max_terms + 1):
        term = geometric_product(term, value) / order
        result = result + term
        if np.max(np.abs(term.data)) <= 1e-16:
            break
    return result


class TestSquareRoots:
    def test_scalar_sqrt_preserves_numeric_or_algebra_context(self) -> None:
        algebra = Algebra(2)

        assert scalar_sqrt(9) == 3.0
        assert scalar_sqrt(algebra.scalar(2)).almost_equal(algebra.scalar(np.sqrt(2)))

        with pytest.raises(ValueError, match="negative"):
            scalar_sqrt(-1)
        with pytest.raises(ValueError, match="finite"):
            scalar_sqrt(np.inf)
        with pytest.raises(ValueError, match="scalar multivector"):
            scalar_sqrt(algebra.basis_vectors()[0])
        with pytest.raises(TypeError, match="real number"):
            scalar_sqrt("4")  # type: ignore[arg-type]

        assert sqrt(4.0) == 2.0
        with pytest.raises(TypeError, match="real number"):
            sqrt("4")  # type: ignore[arg-type]

    def test_study_sqrt_handles_elliptic_and_hyperbolic_rotors(self) -> None:
        euclidean = Algebra(2)
        e1, e2 = euclidean.basis_vectors()
        elliptic = exp(0.7 * (e1 ^ e2))

        split = Algebra(1, 1)
        ep, en = split.basis_vectors()
        hyperbolic = exp(0.3 * (ep ^ en))

        for value in (elliptic, hyperbolic):
            root = sqrt(value)
            assert isinstance(root, type(value))
            assert (root * root).almost_equal(value)

    def test_study_sqrt_handles_a_null_pga_translator(self) -> None:
        pga = Algebra(2, 0, 1)
        e0, e1, _ = pga.basis_vectors()
        translator = pga.identity + 0.5 * (e0 ^ e1)

        root = sqrt(translator)

        assert not isinstance(root, float)
        assert (root * root).almost_equal(translator)
        assert root.almost_equal(pga.identity + 0.25 * (e0 ^ e1))

    @pytest.mark.parametrize("backend", ("auto", "reference", "packed", "lazy"))
    def test_all_null_sqrt_handles_mixed_grades_with_nonscalar_square(self, backend: str) -> None:
        algebra = Algebra(signature=(0, 0, 0), product_backend=backend)
        e1, e2, e3 = algebra.basis_vectors()
        nilpotent = e1 + (e2 ^ e3)
        assert nilpotent * nilpotent == 2 * algebra.I
        value = algebra.identity + nilpotent

        root = sqrt(value)
        expected = algebra.identity + nilpotent / 2 - (nilpotent * nilpotent) / 8
        assert root.almost_equal(expected)
        assert (root * root).almost_equal(value)
        assert root.scalar_part > 0
        assert ((-root) * (-root)).almost_equal(value)
        assert (-root).scalar_part < 0

    def test_all_null_sqrt_includes_the_highest_nonzero_binomial_term(self) -> None:
        algebra = Algebra(signature=(0,) * 6)
        e1, e2, e3, e4, e5, e6 = algebra.basis_vectors()
        nilpotent = (e1 ^ e2) + (e3 ^ e4) + (e5 ^ e6)
        assert nilpotent * nilpotent * nilpotent == 6 * algebra.I
        value = 4 + nilpotent

        root = sqrt(value)
        relative = nilpotent / 4
        expected = 2 * (
            algebra.identity + relative / 2 - (relative * relative) / 8 + (relative * relative * relative) / 16
        )
        assert root.almost_equal(expected)
        assert (root * root).almost_equal(value)

    def test_all_null_sqrt_real_branch_boundaries(self) -> None:
        algebra = Algebra(signature=(0, 0, 0, 0))
        e1, e2, e3, e4 = algebra.basis_vectors()
        assert sqrt(algebra.scalar(0)) == algebra.scalar(0)
        with pytest.raises(ValueError, match="positive scalar part"):
            sqrt(-1 + e1)
        with pytest.raises(ValueError, match="positive scalar part"):
            sqrt(e1)

        # A zero-scalar input can have roots, but no selected principal root.
        possible_root = ((e1 ^ e2) + (e3 ^ e4)) / np.sqrt(2)
        assert (possible_root * possible_root).almost_equal(algebra.I)
        with pytest.raises(ValueError, match="positive scalar part"):
            sqrt(algebra.I)

    def test_study_sqrt_rejects_unsupported_real_branches(self) -> None:
        algebra = Algebra(3)
        e1, e2, e3 = algebra.basis_vectors()
        non_study = 1 + e1 + (e1 ^ e2) + (e1 ^ e2 ^ e3)

        with pytest.raises(ValueError, match="Study number"):
            sqrt(non_study)
        with pytest.raises(ValueError, match="negative"):
            sqrt(algebra.scalar(-1))
        with pytest.raises(ValueError, match="singular"):
            sqrt(Algebra(1, 0, 1).basis_vectors()[0])

        positive = Algebra(1)
        ep = positive.basis_vectors()[0]
        with pytest.raises(ValueError, match="no square root in the real algebra"):
            sqrt(ep)
        with pytest.raises(ValueError, match="no principal real square root"):
            sqrt(-2 + ep)

    @pytest.mark.parametrize("backend", ("auto", "reference", "packed", "lazy"))
    @pytest.mark.parametrize(
        "gram",
        (
            np.diag([0.0, 1.0, 1.0]),
            np.array([[0.0, 0.0, 0.0], [0.0, 2.0, 0.5], [0.0, 0.5, 1.0]]),
        ),
        ids=("pga", "singular-oblique"),
    )
    def test_study_sqrt_verifies_the_root_after_tolerant_scalar_classification(
        self, gram: np.ndarray, backend: str
    ) -> None:
        algebra = Algebra(gram=gram, product_backend=backend)
        null, first, second = algebra.basis_vectors()
        assert null * null == 0
        nonscalar = null + (2.0**-44) * (first ^ second)
        square = nonscalar * nonscalar
        assert square.coefficient(7) != 0
        assert is_scalar(square, atol=1e-12)

        # Dividing N by a small scalar root magnifies the tolerated nonscalar
        # N*N term. Passing the Study classification alone is insufficient.
        scalar = 1e-6
        value = scalar + nonscalar
        approximate_root = algebra.scalar(np.sqrt(scalar)) + nonscalar / (2 * np.sqrt(scalar))
        assert not np.allclose((approximate_root * approximate_root).data, value.data, rtol=1e-11, atol=1e-11)
        with pytest.raises(ValueError, match="Study-number square root could not be resolved numerically"):
            sqrt(value)


class TestAllNullRealPowers:
    @pytest.mark.parametrize("backend", ("auto", "reference", "packed", "lazy"))
    @pytest.mark.parametrize("exponent", (0.5, pi, -1 / 3))
    def test_real_powers_keep_the_cubic_term_of_commuting_nilpotents(self, backend: str, exponent: float) -> None:
        algebra = Algebra(0, 0, 6, product_backend=backend)
        e1, e2, e3, e4, e5, e6 = algebra.basis_vectors()
        first, second, third = e1 ^ e2, e3 ^ e4, e5 ^ e6
        for blade in (first, second, third):
            assert blade * blade == 0
        for left, right in ((first, second), (first, third), (second, third)):
            assert left * right == right * left

        # Each square-zero factor has (1+B)**alpha = 1+alpha*B. Their
        # commuting product supplies an oracle without copying the binomial
        # recurrence used by the implementation.
        value = (1 + first) * (1 + second) * (1 + third)
        nilpotent = value - 1
        assert nilpotent**3 == 6 * algebra.I
        assert nilpotent**4 == 0
        expected = (1 + exponent * first) * (1 + exponent * second) * (1 + exponent * third)
        result = value**exponent
        assert result.algebra is algebra
        assert result.almost_equal(expected)
        top_mask = algebra.dim - 1
        assert result.coefficient(top_mask) == pytest.approx(exponent**3, rel=1e-13, abs=0)

    def test_fractional_power_preserves_scalar_coefficient_and_finite_data(self) -> None:
        algebra = Algebra(signature=(0, 0, 0))
        e1, e2, _ = algebra.basis_vectors()
        value = 16 + e1 + (e1 ^ e2)

        result = value**0.25

        assert isinstance(result, type(value))
        assert result.scalar_part == 2
        assert np.isfinite(result.data).all()
        assert (result**4).almost_equal(value)

    def test_finite_binomial_powers_agree_with_square_root_inverse_and_log(self) -> None:
        algebra = Algebra(signature=(0, 0, 0))
        e1, e2, e3 = algebra.basis_vectors()
        value = 2 + e1 + (e2 ^ e3)

        assert (value**0.5).almost_equal(sqrt(value))
        assert ((value**1.5) * (value**1.5)).almost_equal(value**3)
        assert ((value ** Fraction(-1, 3)) * (value ** Fraction(1, 3))).almost_equal(algebra.identity)
        assert (value**-1.0).almost_equal(value**-1)
        assert (value**pi).almost_equal(exp(pi * log(value)))
        assert (value**2.0).almost_equal(value**2)

    def test_zero_and_unsupported_real_power_branches(self) -> None:
        exterior = Algebra(signature=(0, 0))
        e1, _ = exterior.basis_vectors()
        zero = exterior.scalar(0)

        assert zero**0.5 == zero
        assert zero**0.0 == exterior.identity
        with pytest.raises(ValueError, match="negative real power"):
            zero**-0.5
        with pytest.raises(ValueError, match="positive scalar part"):
            e1**0.5
        with pytest.raises(ValueError, match="positive scalar part"):
            (-1 + e1) ** 0.5
        with pytest.raises(ValueError, match="finite"):
            (1 + e1) ** np.inf
        with pytest.raises(TypeError):
            e1**True
        with pytest.raises(TypeError):
            e1 ** (1 + 0j)

        regular = Algebra(2)
        with pytest.raises(TypeError):
            regular.identity**0.5
        assert regular.identity**2 == regular.identity


class TestGeometricExponential:
    def test_scalar_and_scalar_square_closed_forms(self) -> None:
        positive = Algebra(1)
        ep = positive.basis_vectors()[0]
        negative = Algebra(0, 1)
        en = negative.basis_vectors()[0]
        degenerate = Algebra(1, 0, 1)
        e0 = degenerate.basis_vectors()[0]

        assert exp(positive.scalar(-1.5)).almost_equal(positive.scalar(np.exp(-1.5)))
        assert exp(0.7 * ep).almost_equal(positive.scalar(np.cosh(0.7)) + np.sinh(0.7) * ep)
        assert exp(0.7 * en).almost_equal(negative.scalar(np.cos(0.7)) + np.sin(0.7) * en)
        assert exp(0.7 * e0) == degenerate.identity + 0.7 * e0

    def test_general_series_handles_non_simple_and_mixed_inputs(self) -> None:
        algebra = Algebra(4)
        e1, e2, e3, e4 = algebra.basis_vectors()
        first = 0.3 * (e1 ^ e2)
        second = 0.5 * (e3 ^ e4)

        assert exp(first + second).almost_equal(exp(first) * exp(second))

        mixed = algebra.scalar(1) + 0.4 * e1
        expected = np.e * (algebra.scalar(np.cosh(0.4)) + np.sinh(0.4) * e1)
        assert exp(mixed).almost_equal(expected)

    def test_scalar_square_fast_path_is_native_gram_aware(self) -> None:
        algebra = Algebra(gram=np.array([[2.0, 0.5], [0.5, 1.5]]))
        vector = algebra.vector([0.3, -0.2])
        square = float(vector * vector)
        magnitude = np.sqrt(square)
        expected = algebra.scalar(np.cosh(magnitude)) + (np.sinh(magnitude) / magnitude) * vector

        assert exp(vector).almost_equal(expected)

    def test_general_series_agrees_across_general_gram_backends(self) -> None:
        gram = np.array([[2.0, 0.5], [0.5, -1.0]])
        results = []
        for backend in ("packed", "lazy", "reference"):
            algebra = Algebra(gram=gram, product_backend=backend)
            value = algebra.multivector([0.2, -0.3, 0.1, 0.4])
            results.append(exp(value).data)

        for result in results[1:]:
            assert np.allclose(result, results[0], rtol=0.0, atol=1e-13)

    @pytest.mark.parametrize(
        "case",
        (
            "nonsimple-euclidean-bivector",
            "sta-boost-plus-rotation",
            "nonsimple-trivector",
            "random-cl3-multivector",
            "random-sta-multivector",
            "oblique-multivector",
        ),
    )
    def test_general_exponential_matches_independent_taylor_series(
        self,
        case: str,
    ) -> None:
        if case == "nonsimple-euclidean-bivector":
            algebra = Algebra(4)
            e1, e2, e3, e4 = algebra.basis_vectors()
            value = 0.3 * (e1 ^ e2) + 0.5 * (e3 ^ e4)
        elif case == "sta-boost-plus-rotation":
            algebra = Algebra(1, 3)
            e0, e1, e2, e3 = algebra.basis_vectors()
            value = 0.4 * (e0 ^ e1) + 0.25 * (e2 ^ e3)
        elif case == "nonsimple-trivector":
            algebra = Algebra(5)
            e1, e2, e3, e4, e5 = algebra.basis_vectors()
            value = 0.2 * (e1 ^ e2 ^ e3) + 0.15 * (e1 ^ e4 ^ e5)
        elif case == "random-cl3-multivector":
            algebra = Algebra(3)
            value = algebra.multivector(0.3 * np.random.default_rng(500).standard_normal(algebra.dim))
        elif case == "random-sta-multivector":
            algebra = Algebra(1, 3)
            value = algebra.multivector(0.2 * np.random.default_rng(600).standard_normal(algebra.dim))
        else:
            algebra = Algebra(
                gram=np.array(
                    [
                        [2.0, 0.5, 0.0],
                        [0.5, 1.0, 0.25],
                        [0.0, 0.25, -1.5],
                    ]
                )
            )
            value = algebra.multivector(0.2 * np.random.default_rng(700).standard_normal(algebra.dim))

        np.testing.assert_allclose(
            exp(value).data,
            taylor_exponential(value).data,
            rtol=0.0,
            atol=2e-11,
        )

    def test_compound_plane_exponential_has_issue_11_cross_term(self) -> None:
        """GitHub #11: commuting planes must produce the grade-four term."""
        algebra = Algebra(4)
        e1, e2, e3, e4 = algebra.basis_vectors()
        first = 0.3 * (e1 ^ e2)
        second = 0.5 * (e3 ^ e4)
        generator = first + second
        actual = exp(generator)

        assert geometric_product(first, second) == geometric_product(
            second,
            first,
        )
        np.testing.assert_allclose(
            actual.data,
            taylor_exponential(generator).data,
            rtol=0.0,
            atol=1e-12,
        )
        np.testing.assert_allclose(
            actual.data,
            geometric_product(exp(first), exp(second)).data,
            rtol=0.0,
            atol=1e-12,
        )
        assert actual.coefficient(0b1111) == pytest.approx(
            np.sin(0.3) * np.sin(0.5),
            abs=1e-12,
        )
        assert geometric_product(actual, reverse(actual)).almost_equal(algebra.identity)

    @pytest.mark.parametrize(
        ("algebra", "first_scale", "second_scale"),
        (
            (Algebra(4, 1, id="Cl41"), 0.3, 0.5),
            (Algebra(1, 3, id="STA"), 0.5, 0.3),
            (Algebra(2, 2, id="Cl22"), 0.3, 0.5),
        ),
        ids=lambda value: value.id if isinstance(value, Algebra) else None,
    )
    def test_issue_11_compound_rotors_across_signatures(
        self,
        algebra: Algebra,
        first_scale: float,
        second_scale: float,
    ) -> None:
        """GitHub #11: double rotations and boost-rotations use the general path."""
        e1, e2, e3, e4, *_ = algebra.basis_vectors()
        first = first_scale * (e1 ^ e2)
        second = second_scale * (e3 ^ e4)
        generator = first + second
        actual = exp(generator)

        np.testing.assert_allclose(
            actual.data,
            taylor_exponential(generator).data,
            rtol=0.0,
            atol=2e-11,
        )
        np.testing.assert_allclose(
            actual.data,
            geometric_product(exp(first), exp(second)).data,
            rtol=0.0,
            atol=2e-11,
        )
        assert geometric_product(actual, reverse(actual)).almost_equal(
            algebra.identity,
            atol=2e-11,
        )

    def test_issue_11_three_plane_bivector_is_a_unit_rotor(self) -> None:
        algebra = Algebra(4, 1)
        e1, e2, e3, e4, e5 = algebra.basis_vectors()
        generator = 0.3 * (e1 ^ e2) + 0.5 * (e3 ^ e4) + 0.1 * (e1 ^ e5)
        actual = exp(generator)

        np.testing.assert_allclose(
            actual.data,
            taylor_exponential(generator).data,
            rtol=0.0,
            atol=2e-11,
        )
        assert geometric_product(actual, reverse(actual)).almost_equal(
            algebra.identity,
            atol=2e-11,
        )

    @pytest.mark.parametrize("seed", range(5))
    def test_issue_11_random_cl41_bivectors_match_taylor_and_are_rotors(
        self,
        seed: int,
    ) -> None:
        algebra = Algebra(4, 1)
        vectors = algebra.basis_vectors()
        rng = np.random.default_rng(seed)
        generator = algebra.scalar(0)
        for left_index in range(algebra.n):
            for right_index in range(left_index + 1, algebra.n):
                generator += rng.uniform(-0.5, 0.5) * (vectors[left_index] ^ vectors[right_index])
        actual = exp(generator)

        np.testing.assert_allclose(
            actual.data,
            taylor_exponential(generator).data,
            rtol=0.0,
            atol=2e-11,
        )
        assert geometric_product(actual, reverse(actual)).almost_equal(
            algebra.identity,
            atol=2e-11,
        )

    def test_tiny_nonzero_generators_are_not_discarded(self) -> None:
        algebra = Algebra(2)
        e1, e2 = algebra.basis_vectors()
        generator = 1e-30 * (e1 ^ e2)

        assert exp(generator) == algebra.identity + generator

        algebra4 = Algebra(4)
        e1, e2, e3, e4 = algebra4.basis_vectors()
        nonsimple = 1e-30 * ((e1 ^ e2) + (e3 ^ e4))
        np.testing.assert_allclose(
            exp(nonsimple).data,
            (algebra4.identity + nonsimple).data,
            rtol=0.0,
            atol=1e-40,
        )

    def test_exp_rejects_non_multivectors(self) -> None:
        with pytest.raises(TypeError, match="Multivector"):
            exp(1.0)  # type: ignore[arg-type]


class TestAlgebraLogarithm:
    @pytest.mark.parametrize("kind", ["elliptic", "hyperbolic", "null"])
    def test_log_exp_roundtrip_for_each_generator_square(self, kind: str) -> None:
        if kind == "elliptic":
            algebra = Algebra(2)
            e1, e2 = algebra.basis_vectors()
            generator = 0.7 * (e1 ^ e2)
        elif kind == "hyperbolic":
            algebra = Algebra(1, 1)
            ep, en = algebra.basis_vectors()
            generator = 0.3 * (ep ^ en)
        else:
            algebra = Algebra(2, 0, 1)
            e0, e1, _ = algebra.basis_vectors()
            generator = 0.4 * (e0 ^ e1)

        assert log(exp(generator)).almost_equal(generator)

    def test_log_roundtrip_works_in_an_oblique_basis(self) -> None:
        algebra = Algebra(gram=np.array([[2.0, 0.5], [0.5, 1.5]]))
        e1, e2 = algebra.basis_vectors()
        unit_plane = (e1 ^ e2) / np.sqrt(np.linalg.det(algebra.gram))
        generator = 0.37 * unit_plane

        assert log(exp(generator)).almost_equal(generator)

    def test_log_validates_its_principal_real_domain_without_requiring_study_rotors(self) -> None:
        algebra = Algebra(4)
        e1, e2, e3, e4 = algebra.basis_vectors()
        general_rotor = exp(0.3 * (e1 ^ e2) + 0.5 * (e3 ^ e4))

        with pytest.raises(ValueError, match="principal real"):
            log(e1)
        assert log(general_rotor).almost_equal(0.3 * (e1 ^ e2) + 0.5 * (e3 ^ e4))
        with pytest.raises(ValueError, match="principal real"):
            log(-algebra.identity)

        with pytest.raises(TypeError, match="Multivector"):
            log(1.0)  # type: ignore[arg-type]

        assert log(algebra.identity) == 0

    def test_log_rejects_real_branches_outside_its_principal_domain(self) -> None:
        pga = Algebra(2, 0, 1)
        e0, e1, _ = pga.basis_vectors()
        negative_translator = -pga.identity + 0.25 * (e0 ^ e1)
        with pytest.raises(ValueError, match="principal real"):
            log(negative_translator)

        split = Algebra(1, 1)
        ep, en = split.basis_vectors()
        negative_boost = -exp(0.3 * (ep ^ en))
        with pytest.raises(ValueError, match="principal real branch"):
            log(negative_boost)


class TestOuterTranscendentals:
    def test_one_dimensional_outer_series_reaches_top_grade(self) -> None:
        algebra = Algebra(1)
        vector = algebra.basis_vectors()[0]

        assert outerexp(vector) == 1 + vector

    def test_non_simple_bivector_series_terminates_by_dimension(self) -> None:
        algebra = Algebra(4)
        e1, e2, e3, e4 = algebra.basis_vectors()
        bivector = (e1 ^ e2) + (e3 ^ e4)
        expected = algebra.identity + bivector + (bivector ^ bivector) / 2

        assert outerexp(bivector) == expected
        assert outerexp(bivector).almost_equal(outercos(bivector) + outersin(bivector))

    def test_scalar_part_uses_the_infinite_scalar_series_exactly(self) -> None:
        algebra = Algebra(2)
        e1, _ = algebra.basis_vectors()
        value = algebra.scalar(0.4) + e1

        assert outerexp(value).almost_equal(np.exp(0.4) * (1 + e1))
        assert outercos(value).almost_equal(algebra.scalar(np.cosh(0.4)) + np.sinh(0.4) * e1)
        assert outersin(value).almost_equal(algebra.scalar(np.sinh(0.4)) + np.cosh(0.4) * e1)

    @pytest.mark.parametrize("scalar", (0.0, 0.4, -745.0, -1000.0))
    @pytest.mark.parametrize("gram", (np.eye(3), [[2, 0.5, 0], [0.5, -1, 0], [0, 0, 0]]))
    def test_outerexp_returns_owned_multivector_for_mixed_grades_and_underflow(self, scalar, gram) -> None:
        algebra = Algebra(gram=gram)
        nilpotent = algebra.blade(1) + 0.25 * algebra.blade(6)
        square = nilpotent ^ nilpotent
        assert square != 0 and square ^ nilpotent == 0
        expected = np.exp(scalar) * (algebra.identity.data + nilpotent.data + square.data / 2)

        result = outerexp(scalar + nilpotent)

        assert type(result) is Multivector
        assert result.algebra is algebra
        assert not result.data.flags.writeable
        np.testing.assert_array_equal(result.data, expected)

    def test_outer_series_is_metric_independent(self) -> None:
        diagonal = Algebra(3)
        oblique = Algebra(gram=np.array([[2.0, 0.5, 0.0], [0.5, 1.0, 0.2], [0.0, 0.2, -1.0]]))
        data = np.arange(diagonal.dim, dtype=np.float64) / 10
        diagonal_value = diagonal.multivector(data)
        oblique_value = oblique.multivector(data)

        assert np.array_equal(
            outerexp(diagonal_value).data,
            outerexp(oblique_value).data,
        )

    def test_outertan_is_the_quotient_and_reports_noninvertibility(self) -> None:
        algebra = Algebra(3)
        e1, e2, _ = algebra.basis_vectors()
        simple = e1 ^ e2

        assert outertan(simple) == simple

        algebra4 = Algebra(4)
        f1, f2, f3, f4 = algebra4.basis_vectors()
        zero_divisor_cosine = (f1 ^ f2) + (f3 ^ f4)
        with pytest.raises(ValueError, match="not invertible"):
            outertan(zero_divisor_cosine)

    @pytest.mark.parametrize("function", [outerexp, outersin, outercos, outertan])
    def test_outer_functions_reject_non_multivectors(self, function) -> None:
        with pytest.raises(TypeError, match="Multivector"):
            function(1.0)

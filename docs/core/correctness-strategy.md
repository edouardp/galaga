# Correctness Strategy

## Why several oracles are necessary

A general-Gram product is easy to implement in a way that passes vector-square
tests but fails for higher exterior blades. A test suite that constructs its
expected values with the same recurrence as production can repeat the same
mistake. `galaga.core` therefore uses several independent checks whose assumptions
overlap as little as practical.

## The proof ladder

Tests progress from representation facts to model-specific examples.

1. **Construction and immutability** verify metric normalization, constructor
   exclusivity, coefficient shape, and read-only arrays.
2. **Generator relations** verify every basis-vector pair against the supplied
   Gram entry:

   $$
   e_i e_j+e_j e_i=2G_{ij}.
   $$
3. **Algebra laws** check associativity, bilinearity, exterior alternation,
   distributivity, involution identities, and grade decomposition on dense
   values.
4. **Backend agreement** compares diagonal, packed, lazy, and dense-reference
   implementations.
5. **Metric-derived identities** check compound matrices, complementary
   minors, complements, duals, antidot, regressive products, interiors, and
   transwedge decompositions.
6. **Numeric-function identities** check closed forms, convergent general
   series, inverse operations, real branch failures, and backend agreement.
7. **Recognizable models** exercise Euclidean algebras, STA, PGA, orthogonal
   CGA, and native-null CGA.

## Independent product oracles

### Dense Chevalley action

The `reference` backend constructs dense vector actions and higher left-action
matrices. It is intentionally unsuitable for large dimensions. Its value is
that it follows a direct matrix construction distinct from the sparse packed
layout and lazy cache.

### Diagonal closed form

For an exactly diagonal metric, two exterior basis blades have a monomial
product: XOR determines the output mask and repeated vectors contribute their
basis squares. This gives an independent closed form against which general
backend behavior can be checked.

### Exhaustive conformal basis change

Native-null CGA is compared with orthogonal `Cl(4,1)` through the documented
outermorphism. All 32 native exterior blades are mapped, and all 1,024
basis-blade product pairs are compared after the map. This checks contractions,
orientation, and higher-blade recurrence signs at once.

The derivation is documented in
[From an orthogonal CGA basis to a native null basis](cga-null-basis-change.md).

## Numeric-function oracles

Analytic functions need different checks from bilinear products:

- scalar and scalar-square exponentials are compared with `exp`, `cos`,
  `sin`, `cosh`, and `sinh` closed forms;
- an exponential of commuting disjoint-plane generators is compared with the
  product of their individual exponentials;
- general exponentials in one Gram basis are compared across packed, lazy,
  and reference product backends;
- Study square roots are squared back to their inputs;
- elliptic, hyperbolic, and null generators satisfy `log(exp(B)) == B` on the
  documented principal branches;
- outer-series identities are compared across different Gram matrices using
  identical exterior coefficients.

Failure cases are part of correctness. Negative real scalar roots, non-Study
square roots, singular or branch-cut logarithms, failed logarithm convergence,
and noninvertible outer cosine values must fail explicitly. `log` accepts
nonrotors on its principal algebra branch; `rotor_generator` rejects
nonrotors and principal logs that fail the geometric generator conditions.
Tests distinguish those contracts using actual six-dimensional products,
including a valid algebra logarithm that is not a geometric generator.

Tiny nonzero generators receive regression coverage so scalar classification
tolerances do not erase meaningful coefficients.

## Exactness and tolerances

Exact decisions are used where they determine algebra semantics:

- backend selection treats a Gram matrix as diagonal only under exact array
  equality after symmetry canonicalization;
- product construction removes only exact zero coefficients;
- bitmask grades, wedge signs, and complement signs are integral and exact.

Numerical tolerances are used where floating-point algorithms require them:

- constructor symmetry validation;
- inertia classification relative to metric scale;
- inverse residual verification;
- Study-number classification and result verification;
- rotor normalization and logarithm branch classification;
- tests involving determinants, linear solves, transcendental functions, or
  random dense products.

Tests use fixed random seeds. A random-looking regression must be reproducible
and must report enough context to identify the algebra and operation.

## Degenerate and nonorthogonal coverage

Every foundational family should include all of the following where its
mathematics permits:

- a normalized diagonal metric;
- a scaled diagonal metric;
- a degenerate metric;
- a dense oblique metric;
- the native CGA null-pair Gram matrix.

Operations that require nondegeneracy must test both their valid result and
their explicit failure on a singular metric.

Numeric functions must additionally distinguish generator squares of all
three signs. The zero-square case must include a null PGA translator, not only
the zero multivector.

### Review coverage by algebra family

Statement and branch coverage cannot establish that an operation has been
tested with negative basis squares, nonzero Gram cross terms, or null
generators. Review the metric inputs and mathematical witnesses as a separate
dimension of test quality.

| Test family                                                                     | Representative algebras and checks                                                                                                                                                      | Test owner                                                                                                                                        |
| ------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------- |
| Generator relations, associativity, bilinearity, reversion, grade decomposition | Euclidean, negative definite, STA, PGA, scaled diagonal, oblique, singular oblique, all-null exterior, orthogonal/native CGA, and native CSTA                                           | [Multivector laws](../../packages/galaga/tests/core/test_multivector.py)                                                                          |
| Contraction operators                                                           | The same metric families, including the actual null pair in native CGA/CSTA; independent Gram-derived signs, scalar operands, and reference homogeneous expansion                       | [Contraction syntax](../../packages/galaga/tests/core/test_contraction_operators.py)                                                              |
| Numeric basis invariance                                                        | `inverse`, `exp`, principal `log`, and supported `sqrt` domains across the multivector-law algebra matrix; orientation reversal and nonorthogonal shears                                | [Numeric basis covariance](../../packages/galaga/tests/core/test_multivector.py)                                                                  |
| Metric/complement duality                                                       | Euclidean, indefinite, oblique, null-pair, degenerate, scaled, singular-oblique, exterior, native CGA, and native CSTA; valid formulas and explicit noninvertible-pseudoscalar failures | [Documented duality](../../packages/galaga/tests/core/test_documented_duality.py)                                                                 |
| Antiproduct, interior, regressive, and transwedge identities                    | Euclidean, indefinite, PGA, oblique, scaled diagonal, singular oblique, and all-null exterior                                                                                           | [Metric/RGA identities](../../packages/galaga/tests/core/test_metric_rga.py)                                                                      |
| Analytic branches and higher nilpotent powers                                   | Elliptic, hyperbolic, and null generators; all-null mixed grades; independent commuting-factor oracle retaining a cubic term                                                            | [Numeric functions](../../packages/galaga/tests/core/test_numeric_functions.py), [logarithms](../../packages/galaga/tests/core/test_logarithm.py) |

These are representative families, not an exhaustive enumeration of signatures,
dimensions, or all possible inputs. Basis-invariance logarithm inputs stay in
the principal neighborhood; square-root inputs stay within the supported
domains. Model-specific assertions need their own explicit geometric witnesses.

Numerical rejection tests should establish that the rejected candidate is
actually wrong. The inverse regressions use an inaccurate solve result whose
left residual passes but right residual fails, and the opposite case; the
products remain real core calculations. The Study-root regression uses an
actual degenerate input whose tolerated nonscalar-square tail is amplified by
a small scalar root. Neither fixture depends on a particular numerical solver
accidentally producing an error.

The [October 2026 core coverage review](coverage-2026-10-10.md) records a measured
before/after comparison and temporary mutation checks for these regressions.

## Verification commands

The normal local verification pass is:

```sh
.venv/bin/python -m pytest -q
.venv/bin/python -m compileall -q packages/galaga/galaga packages/galaga/tests
uvx ruff check packages/galaga/galaga packages/galaga/tests
uvx rumdl check README.md docs
git diff --check
```

The reproducible statement-and-branch coverage pass is:

```sh
uv run --python 3.11 coverage erase
uv run --python 3.11 coverage run --branch \
  --source=packages/galaga/galaga/core \
  -m pytest packages/galaga/tests/core -q
uv run --python 3.11 coverage report -m
```

`pytest-cov` remains available for ordinary environments, but direct
`coverage run` avoids a macOS plugin interaction that can attempt to load the
NumPy extension module twice during pytest collection. Generated data, XML,
and HTML reports are ignored. The project currently reports coverage but does
not impose a `fail_under` threshold; adopting one should be based on risk and
meaningful branch tests, not preserving a headline percentage with low-value
assertions.

The product benchmark smoke test should record constructor backend, packed-byte
estimate, construction time, representative multiplication time, and cache
state. Benchmark numbers are diagnostic observations, not contractual limits,
unless a dedicated performance specification is added.

## Adding a new operation

A new finite algebraic operation should normally include:

1. a definition for homogeneous grades;
2. explicit scalar and mixed-grade behavior;
3. diagonal, oblique, and degenerate examples where applicable;
4. an identity against existing primitive operations;
5. a failure test for invalid algebras or arguments;
6. documentation in the relevant specification;
7. an ADR when it chooses among competing mathematical conventions.

A new analytic numeric function should additionally include:

1. its real domain and branch convention;
2. closed-form or independent-series oracle cases;
3. small-input and nonconvergence/unsupported-domain behavior;
4. backend agreement when it uses geometric products or left actions;
5. round-trip identities when an inverse function exists.

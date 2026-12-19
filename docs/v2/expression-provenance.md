# Expression Provenance Implementation

Galaga 2 expression support records how an eagerly computed facade value was
obtained. It is not a second arithmetic engine, and it does not make
`galaga.core` symbolic. Every facade operation still computes a concrete core
multivector immediately. Provenance is immutable, optional metadata on the
facade wrapper.

The renderer translates these expression nodes through the selected
presentation while preserving their identity and evaluation. See the
[Semantic rendering implementation](rendering-implementation.md).

## Component decomposition

```mermaid
flowchart LR
    U[Facade operation] --> C[facade.catalog OperationSpec]
    C --> N[galaga.core numeric evaluator]
    N --> V[Concrete core.Multivector]
    U -->|when an operand is named or tracked| E[galaga.expression Call]
    V --> W[facade.Multivector wrapper]
    E --> W
    E --> X[expression.evaluate]
    X --> C
    P[PresentationConfig] --> R[Semantic rendering]
    E --> R
```

The implementation has five deliberately separate parts:

| Component | Responsibility |
|---|---|
| `galaga.expression._nodes` | Immutable, format-neutral leaves and calls |
| `galaga.facade.catalog` | Stable operation IDs, numeric evaluators, call policies, expression arity, normalized parameter schemas, and result kinds |
| `galaga.facade._numeric` | Eager numeric dispatch and optional propagation onto facade values |
| `galaga.expression._evaluation` | Leaf resolution and catalog-driven replay against an explicit algebra |
| `galaga.expression._simplify` | A small fixed-point set of proven structural identities |

The dependency direction matters. Node definitions import neither
`galaga.core` nor a renderer. The numeric core imports no expression,
presentation, or facade code. Evaluation is the consumer that deliberately
knows both the format-neutral tree and the numeric catalog.

## Expression model

The public node model is a small immutable tree:

```python
from galaga.expression import (
    BladeLiteral,
    Call,
    MultivectorLiteral,
    ScalarLiteral,
    Symbol,
)
```

- `Symbol` contains a `Name`, preserving ASCII, Unicode, and LaTeX spellings
  without selecting an output target. Named facade operands also capture an
  optional literal `snapshot` and expression `definition` for inspection.
  These do not affect symbol equality, hashing or rendering. Evaluating a
  symbol still requires an explicit environment; captured values do not
  replace that environment. See [ADR-178](../adrs/178-named-operand-inspection-provenance.md).
- `ScalarLiteral` contains one finite real coefficient.
- `BladeLiteral` contains a native exterior-basis bitmask and orientation.
- `MultivectorLiteral` contains an immutable native-mask coefficient tuple.
- `Call` contains a stable operation ID, expression operands, and normalized,
  immutable parameters.

`Call` validates its identifier, expression arity, parameter names, required
parameters, and parameter values against the operation catalog. There is no
operation-specific expression-class hierarchy and no second operation
registry. Operation-specific legacy constructors such as `Gp` are retired;
construct `Call("geometric_product", ...)` through the public expression API.

The package is named `galaga.expression`. The old `galaga.expr` module is
removed. Code imports expression types and helpers from `galaga.expression`
or the top-level public API.

## Independent name and tracking state

A facade multivector has four possible metadata states:

| Name | Expression | Meaning |
|---|---|---|
| absent | absent | Plain eager numeric value |
| present | absent | Named value with no operation history |
| absent | present | Tracked value rendered from literals and calls |
| present | present | Named and tracked value |

The transitions always return a new lightweight wrapper over the same core
value:

```python
from galaga import Algebra

algebra = Algebra(2)
x = algebra.blade(1)
named = x.named("x")
tracked = x.with_expr()
named_tracked = named.with_expr()

assert named.numeric is x.numeric
assert named.expr is None       # naming does not alter the named value's provenance
assert tracked.name is None
assert named_tracked.name.ascii == "x"

unnamed = named_tracked.unnamed()         # expression remains
untracked = named_tracked.without_expr()  # name remains
```

Factories accept `name=` and `expr=`. `expr=True` infers a symbol for a named
value and a scalar, signed-blade, or full-multivector literal otherwise. An
explicit `Expr` may be supplied instead. Alternatively, opt in once with
`Algebra(..., expr=True)`, including alongside `config=presets.sta()`.
The read-only `algebra.expr` property reports that default. All public value
factories inherit it when their `expr` argument is omitted or `None`; an
explicit `True`, `False`, or supported `Expr` overrides it. `identity` and `I`
inherit too. Presentation views preserve the setting without changing numeric
identity. Without constructor opt-in, `locals()` still returns named but
untracked values.

```python
from galaga import Algebra, presets

algebra = Algebra(config=presets.euclidean(2), expr=True)
e1, e2 = algebra.basis_vectors()
assert (e1 * e2).expr is not None
plain = algebra.vector([1, 2], expr=False)
assert plain.expr is None
assert (plain + 1).expr is None
assert algebra.with_notation(presets.notation.functional()).expr is True
```

This is a factory policy, not an arithmetic tracking switch or a display/config
component. Named or tracked operands still enable operation provenance;
unnamed/untracked operands do not, even if their algebra defaults to tracking.
`without_expr()` still clears history, and expression replay still returns
untracked numeric results. `ConformalModel` and `RigidModel` inherit the algebra
default unless their own `expr` argument explicitly overrides it; per-call
model factory flags take precedence over both. See
[ADR-132](../adrs/132-algebra-expression-tracking-default.md).

Names and expressions are excluded from mathematical equality and hashing.
Use `same_expression()` when structural provenance equality is the question.

## One eager dispatch path

`OperationSpec` separates numeric evaluator arity from expression operand
arity. That distinction is necessary for calls such as:

```python
grade(x, 2)                 # one expression operand, parameter target=2
scalar_multiply(x, 3)       # one expression operand, parameter scalar=3.0
transwedge(x, y, 1)         # two expression operands, parameter order=1
```

`ParameterSpec` validates and freezes these values. Iterable parameters such
as `grades(x, targets)` are normalized before tracked evaluation, so a
one-shot generator is consumed once and both the eager result and provenance
use the same tuple.

Optional numeric controls use their evaluator defaults when omitted. Facade
wrappers omit `unit`, `inverse`, `log`, and `sqrt` tolerances from a `Call`
when they equal the public default; this avoids displaying implementation
thresholds as mathematical arguments. A non-default value is normalized and
stored, so reevaluation remains reproducible.

The dispatch sequence is:

1. resolve one `OperationSpec`;
2. reject mixed numeric algebras;
3. omit unchanged optional defaults and normalize the remaining tracked
   parameters;
4. invoke the numeric evaluator exactly once per binary edge; and
5. construct a `Call` only if at least one multivector operand is named or
   already tracked.

A named, untracked value remains untracked until it participates in an
operation. That operation starts provenance and uses the value as a `Symbol`
leaf. This is important for intermediate unary operations: `-theta * B`
retains `theta` even though Python evaluates `-theta` before the product.
Completely anonymous, untracked operations still construct no expression
nodes. Tests replace every expression constructor with a failing spy on that
path, giving an executable zero-expression-allocation contract.

Operations returning a facade multivector retain a generated call. A catalog
operation with `result_kind="scalar"` returns its normal Python scalar on the
anonymous, untracked path, but lifts that result through `Algebra.scalar()`
when a named or tracked operand starts provenance. Consequently `norm(v)` is
both renderable and explicitly convertible with `float()` for a semantic `v`,
while numeric-only code retains the direct float result. Predicate operations
return their normal Python result types and terminate attached provenance.
`result_kind` records these distinctions, including the few operations whose
return kind is dynamic.

## Variadic products

The public geometric and outer products accept one or more operands. Their
catalog operations remain binary and lower immediately to a left fold. A
single operand returns the identical wrapper and creates no node.

When any operand is tracked, the fold creates leaves for all operands before
lowering. This retains an earlier untracked prefix when tracking begins later:

```python
geometric_product(a, b, tracked_c)

# Call("geometric_product", (
#     Call("geometric_product", (Symbol("a"), Symbol("b"))),
#     Symbol("c"),
# ))
```

The stored tree therefore has exactly the same left association as eager
numeric evaluation. Renderers may visually flatten known associative products
later, but simplification does not discard the canonical evaluation order.

## Catalog-driven evaluation

Evaluation requires an algebra and requires explicit values for symbols:

```python
from galaga.expression import evaluate
from galaga import geometric_product

x, y = algebra.basis_vectors()
x = x.named("x").with_expr()
y = y.named("y")
result = geometric_product(x + y, y)

replayed = evaluate(
    result.expr,
    algebra=algebra,
    environment={"x": x, "y": y},
)
assert replayed.almost_equal(result)
```

Environment keys may be a `Name` or its stable ASCII string. Values may be
facade multivectors, core multivectors, or real scalars. A multivector from a
different algebra is rejected. Literal dimensions and blade masks are checked
against the selected algebra. Passing a core algebra returns core values;
passing a facade algebra returns facade values.

Generated expressions are round-trip tested over orthogonal, degenerate,
oblique, and native-null Gram matrices. Every catalog operation has a schema,
propagation, and evaluation case.

## Deliberately small simplification

`simplify()` is a deterministic fixed-point structural pass. It currently
performs only rules whose meaning does not depend on a metric or a geometric
algebra theorem:

- double-negation removal;
- scalar-literal folding for addition, subtraction, negation, scalar scaling,
  scalar division, and non-negative integer powers;
- additive-zero removal; and
- identity scalar scaling, normalization of `-1 x` to `-x`, scalar division,
  and powers zero or one.

It never reorders operands. It does not flatten subtraction or any other
nonassociative operation. It deliberately does not attempt general
geometric-algebra simplification. Every rule is tested for evaluation
preservation and idempotence.

## Validation

Tests under `packages/galaga/tests/expression` cover:

- node validation, structural equality, hashing, and independence from output
  formatting;
- immutable name and expression transitions;
- catalog dispatch, parameter normalization, variadic lowering, and disabled
  tracking;
- evaluation with explicit environments and algebra ownership;
- metric-family round trips; and
- conservative simplification, evaluation preservation, and idempotence.

Additional numeric-function and precedence regressions check eager values,
replay, and all three output targets. Rotor-root cases use independent
Gram-derived closed forms for elliptic, nilpotent, oblique, and native-null
metrics. Bracket and mixed-grade examples guard against grade assumptions and
unintended scaling.

Run the expression suite from the repository root:

```bash
uv run pytest packages/galaga/tests/expression -q
```

The [semantic rendering guide](rendering-implementation.md) describes the
consumer of these nodes and its output checks.

---
status: accepted
date: 2026-10-11
deciders: edouard
---

# ADR-178: Named Operand Inspection Provenance

## Context

ADR-077 separates eager multivector values from immutable expression
provenance. A named operand becomes a `Symbol` in a later operation,
allowing rendering and evaluation with an explicit environment.

Inspection tools also need the operand's original value. For example,
`P ^ Q ^ R` defines a CGA circle, but its locus does not identify the three
points that constructed it. Names alone cannot place point labels without
a separate binding dictionary. Unnamed tracked operands already retain
literal values or construction calls.

## Decision

Extend `Symbol` with optional immutable `snapshot` and `definition`
metadata. When a facade multivector is used as a named operand, capture its
current value using the existing scalar, blade or multivector literal
representation, and retain its expression as the definition when present.
Node definitions continue to depend on neither numeric core classes nor
renderers. Snapshots contain coefficients, not mutable multivector objects.

Keep the name as the symbol's semantic identity. Metadata does not affect
equality, hashing, diagnostic representation or rendering. Public
`expression.evaluate` still requires an explicit environment for symbols;
that environment supplies their values even when snapshots are available.
Inspection metadata must not silently change symbolic substitution.

This captures values when an operation is constructed, rather than looking
up Python variables later. Naming a value does not itself enable expression
tracking. Using a named operand retains the existing behavior of starting
tracking for the resulting operation. Completely untracked unnamed
constructions remain ordinary numeric values.

### CGA inspection

The 3D viewer resolves wedge operands using explicit bindings first, then
captured snapshots, then bindings from named scene objects. A symbol's
definition is the final fallback. The viewer supports literals and simple
point embedding calls, with bounded traversal and recursion. It stops at an
unresolved or unsupported operand rather than evaluating arbitrary code.

Classify each recovered value as a finite conformal point, obtain its
Cartesian coordinates through the model, and verify incidence against the
displayed object. Label named points with their names and unnamed points
with coordinates. Optional point recovery must not prevent otherwise valid
object geometry from being displayed. See
[ADR-177](177-classifier-backed-cga3d-widget.md).

## Consequences

Named CGA wedges can show their defining points without a parallel binding
dictionary. The same metadata can serve other inspection tools without
changing operation semantics or expression evaluation.

General multivector snapshots store immutable coefficient tuples; this
adds memory proportional to the captured value's coefficient count, as
already occurs for unnamed tracked multivectors. Definitions share
immutable expression nodes. Scalar and blade snapshots use compact
literal forms. Dropping provenance from a result removes its construction
history; inspection tools cannot recover unnamed original operands from
the resulting coefficients alone.

### Measured cost

A representative benchmark measured retained memory with `tracemalloc` and
runtime with `timeit` under Python 3.14 and NumPy 2.5.5:

- Dense named operand capture adds about 32 bytes per coefficient plus a
  fixed overhead of about 0.5 KiB (for example, Cl(4) adds about 1 KiB,
  Cl(8) about 8.7 KiB, and Cl(10) about 33 KiB per operation).
- A chain naming every intermediate step retains all snapshots and
  definitions: at 1,000 steps it retains about 0.9 MiB in Cl(4) and
  8.2 MiB in Cl(8), compared with a few KiB untracked.
- Named-chain runtime overhead over untracked addition is about 3x in Cl(4)
  and 9x in Cl(8), rising further with coefficient count.

The cost is acceptable for typical 2.0 workloads such as CGA and short
chains, but is material for dense Cl(8) or higher multivectors with long
named chains. Review and follow-up options are compact immutable snapshots
(for example, packed floats instead of boxed tuples), reuse or caching of
captures for repeated immutable operands, bounded definition retention,
iterative deep-expression evaluation, and a benchmark guard for named-chain
memory and runtime. Separately, an unnamed tracked chain already reaches
Python recursion limits at 1,000 operations (`RecursionError` during
structural equality, hashing, and evaluation); that is an existing
expression-depth limitation, not caused by ADR-178.

Tests cover immutability, unchanged symbol identity, explicit environment
precedence, snapshot agreement with eager values across metrics, and CGA
point recovery checked against algebraic incidence.

# SPEC-006: Jones Polynomial Multivector Inverse through Dimension Eleven

**Status:** Proposed for future implementation.

## Purpose and scope

Provide a complete implementation specification for a Jones polynomial fast
path inside the existing `inverse(value, rtol=1e-10, atol=1e-12)` operation.
Galaga's current inverse has no mathematical dimension cutoff. This
proposal seeks to avoid constructing and solving the left-regular system on
inputs for which a checked algebraic formula succeeds.

The proposed path operates on `galaga.core.Multivector`. It covers vector
dimensions $0\leq n\leq11$, where $n$ is `algebra.n`, not the coefficient
dimension `algebra.dim` ($2^n$). The initial dispatch has two domains:

- Through dimension six, use the basis-independent scalar-rescaling formula
  for arbitrary real symmetric Gram matrices, including degenerate metrics.
  Native-null CSTA has $n=6$ and 64 coefficients and is within this domain.
- In dimensions seven through eleven, use the generalized anti-involution
  and Faddeev–LeVerrier–Souriau (FLS) recurrence in a diagonal stored Gram
  basis. Diagonal entries may be positive, negative, zero, or nonunit.

Both paths accept mixed-grade inputs. The higher-dimensional coefficient
sign pattern requires a metric-preserving basis transformation; applying it
unchanged to an arbitrary non-diagonal Gram matrix is invalid.

Keep the public operation name, parameters, result ownership, expression
operation ID, and exception contract. The existing left-regular solve remains
the fallback for dimensions above eleven, non-diagonal metrics in dimensions
seven through eleven, and rejected numerical candidates.
No new runtime dependency or public algorithm selector is required.

## Sources

The mathematical algorithms are David Arthur Jones's scalar-rescaling inverse
and its generalized anti-involution/FLS family.
These sources provide its provenance and related inverse constructions:

1. David Arthur Jones, *Another 6D Multivector Inverse Algorithm*,
   **Advances in Applied Clifford Algebras 36, 43 (2026)**,
   [DOI and publisher page](https://doi.org/10.1007/s00006-026-01455-5).
   Appendices B and C give polynomial expansions; Appendix E gives Python
   implementations. The article was published on 13 August 2026.
2. [Clifford6D source repository](https://github.com/dajonesy/Clifford6D)
   and [release v1.0](https://github.com/dajonesy/Clifford6D/releases/tag/v1.0).
   The inspected tag points to commit
   `af9e1358461d0ab546918232b655afc1ceb41538`.
   The [Jones implementation](https://github.com/dajonesy/Clifford6D/blob/af9e1358461d0ab546918232b655afc1ceb41538/jones_6D_inverse.py)
   supplies the successive scalar factors $-3,-1,-1/3$ and the lower-dimensional
   branch. The [Acus comparison implementation](https://github.com/dajonesy/Clifford6D/blob/af9e1358461d0ab546918232b655afc1ceb41538/acus_6D_inverse.py)
   gives an alternative expression for comparison.
3. David Arthur Jones, *Another Multivector Inverse Algorithm*, August 2026,
   [recorded AGACSE 2026 talk](http://www.mmrc.iss.ac.cn/agacse2026/videos/662_0265.mp4)
   (MP4). Slides 4–9 give the FLS coefficients, orders, anti-involution signs,
   and sparse multiplication structure; slide 14 gives the complete generalized
   pseudocode. Slide 2 reports successful use through dimension eleven and
   loss of float64 precision at dimension twelve. The generalized algorithm
   below is reconstructed from these slides; the pinned Clifford6D release
   supplies the six-dimensional implementation only.
4. A. Acus and A. Dargys, *The Inverse of a Multivector: Beyond the Threshold
   $p+q=5$*, **Advances in Applied Clifford Algebras 28, 65 (2018)**,
   [published paper](https://doi.org/10.1007/s00006-018-0885-4),
   [open preprint, arXiv:1712.05204v2](https://arxiv.org/abs/1712.05204v2).
   This is the grade-negation construction preceding Jones's formulation.
5. E. Hitzer and S. J. Sangwine, *Multivector and multivector matrix inverses
   in real Clifford algebras*, **Applied Mathematics and Computation 311,
   375–389 (2017)**,
   [DOI](https://doi.org/10.1016/j.amc.2017.05.027).
6. D. Shirokov, *On computing the determinant, other characteristic polynomial
   coefficients, and inverse in Clifford algebras of arbitrary dimension*,
   **Computational and Applied Mathematics 40, 173 (2021)**,
   [DOI](https://doi.org/10.1007/s40314-021-01536-0),
   [open preprint, arXiv:2005.04015](https://arxiv.org/abs/2005.04015).
   This supplies the general Clifford characteristic-polynomial/FLS context.
7. K. S. Abdulkhaev and D. S. Shirokov, *Explicit Formula for Inverse and
   Determinant in Geometric Algebras over Odd-dimensional Vector Spaces*,
   [arXiv:2606.23259v1](https://arxiv.org/abs/2606.23259v1),
   [implementation repository](https://github.com/kamranuz/clifford_7d).
   This is a related seven-dimensional construction and even-to-odd extension,
   credited in slide 13. Its stated nondegenerate domain is not evidence by
   itself for the degenerate cases of Jones's broader family.
8. The [official `clifford` inverse source](https://clifford.readthedocs.io/en/stable/_modules/clifford/_layout.html)
   implements the native Shirokov recurrence with order
   $2^{\lceil n/2\rceil}$. It provides a useful comparison with the reduced
   orders in the talk.

The Python below expresses the mathematics using Galaga's immutable numeric
objects. Its scaling, candidate checks, and fallback policy are Galaga design
choices, distinct from the source implementation's fixed `SMALL` threshold.

## Mathematical conventions

All juxtaposed multivectors are multiplied with the **geometric product**.
Neither wedge products nor coefficient-wise multiplication may be substituted.
Let $\widetilde X$ denote reversion and $\langle X\rangle_0$ the scalar
coefficient, identified with its scalar multiple of the identity $1$.

Define scalar rescaling by

$$
T_\lambda(X)=X+(\lambda-1)\langle X\rangle_0\,1.
$$

Only the scalar coefficient changes. In particular,

$$
T_{-1}(X)=X-2\langle X\rangle_0\,1.
$$

This negates the scalar part, not the nonscalar part. The source's `bar(X)`
instead means $2\langle X\rangle_0\,1-X=-T_{-1}(X)$; confusing these
definitions changes the signs of intermediate expressions.

Scalar projection returns a real number in the reference Python. Scalar
addition to a core multivector supplies the central scalar identity implicitly.
The implementation may copy `data` and replace `data[0]` to perform
$T_\lambda$ without cancellation from subtracting and re-adding the scalar.
It must never mutate an input's read-only coefficient array.

## Form the self-reverse product

For the input $A$, compute

$$
H=A\widetilde A.
$$

Reversion reverses product order, so

$$
\widetilde H=\widetilde{A\widetilde A}=A\widetilde A=H.
$$

The reversion sign on grade $k$ is $(-1)^{k(k-1)/2}$. Consequently, for
$n\leq6$, $H$ can contain only grades $0,1,4,5$ that exist in the algebra.
It need not be scalar, positive, or even. Do not replace $H$ by `norm2(A)`.

### Exactly scalar shortcut

If $H=h\,1$ exactly and $h\neq0$, then

$$
A^{-1}=\widetilde A/h.
$$

This works for either sign of $h$. The reference path requires all stored
nonscalar coefficients of $H$ to be exactly zero. A tolerance-based
`is_scalar(H)` must not silently discard small grades. Every shortcut result
still undergoes both residual checks.

An exactly scalar shortcut is mathematically valid in higher dimensions too.
The higher-dimensional path has an analogous shortcut using its own
anti-involution. The initial dispatch still sends unsupported dimensions and
metrics to the baseline, even when a separate shortcut could apply.

## Dimensions zero through four

For nonscalar $H$ and $n\leq4$, set

$$
C=T_{-1}(H),\qquad D=CH=d\,1.
$$

Writing $H=h+V$, the available nonscalar grades are one and, only when
$n=4$, four. A vector anticommutes with the four-dimensional pseudoscalar;
the square of each is scalar. Thus $V^2$ is scalar, including for degenerate
metrics, and

$$
CH=(-h+V)(h+V)=V^2-h^2=d\,1.
$$

When $d\neq0$, the inverse is

$$
A^{-1}=\widetilde A\,C/d.
$$

Dimension zero and other scalar-only inputs normally take the scalar shortcut.
The general formula here needs three geometric products: form $H$, form
$D$, and multiply $\widetilde A$ by the scaled $C$.

## Dimensions five and six

For nonscalar $H$ and $5\leq n\leq6$, evaluate these steps in order:

$$
\begin{aligned}
P &= T_{-3}(H)H,\\
Q &= T_{-1}(P)H,\\
C &= T_{-1/3}(Q),\\
D &= CH=d\,1.
\end{aligned}
$$

The proposed inverse candidate is

$$
X=\widetilde A\,(C/d).
$$

This needs five geometric products: $A\widetilde A$, the products forming
$P$ and $Q$, $CH$, and the final multiplication. Scalar rescaling and scalar
division are not geometric products. Residual validation adds two more
geometric products.

### Polynomial expansion and inverse argument

Introduce $h_j=\langle H^j\rangle_0$. Expanding the scalar-rescaling steps gives

$$
P=H^2-4h_1H,
$$

$$
Q=H^3-4h_1H^2+(8h_1^2-2h_2)H,
$$

$$
C=H^3-4h_1H^2+(8h_1^2-2h_2)H
  -\frac43h_3+8h_1h_2-\frac{32}{3}h_1^3.
$$

All terms in $C$ are powers of the same $H$ with central scalar
coefficients, so $CH=HC$. Jones's six-dimensional self-reverse polynomial
identity states that this product has no nonscalar part. Equivalently,

$$
H^4-4h_1H^3+(8h_1^2-2h_2)H^2
+\left(-\frac43h_3+8h_1h_2-\frac{32}{3}h_1^3\right)H-d\,1=0,
$$

where taking the scalar part yields

$$
d=h_4-\frac{16}{3}h_1h_3+16h_1^2h_2-2h_2^2
  -\frac{32}{3}h_1^4.
$$

The polynomial identity is the substantive dimension-specific result; the
expansion alone does not prove that $CH$ is scalar. See
[Jones, Appendix C](https://doi.org/10.1007/s00006-026-01455-5).
The scalar-rescaling evaluation avoids computing the powers separately.

For $d\neq0$,

$$
AX=A\widetilde A C/d=HC/d=1.
$$

In a finite-dimensional unital algebra a right inverse is a left inverse:
$AX=1$ makes left multiplication by $A$ surjective and therefore injective;
$A(XA-1)=0$ then forces $XA=1$. This argument does not require a
nondegenerate metric. In floating-point arithmetic, verify both equations
explicitly rather than relying on this exact argument.

Use $d$ as the algorithm's denominator, not as the public
`metric_determinant`, not as $\det L_A$, and not as a norm. Its sign and
normalization depend on the formula; for scalar $A=a$ the unshortened
five/six-dimensional formula gives $d=-a^8$.

### General Gram matrices and degeneracy

The operations above are basis-independent Clifford operations. An invertible
linear change of basis preserves grades, scalar projection, reversion, and
geometric products. No orthogonal basis conversion is needed at runtime.

The scalar identity is polynomial in the entries of $A$ and of the symmetric
Gram matrix. Its validity for nonsingular symmetric metrics extends to
singular symmetric metrics by continuity: nonsingular symmetric matrices are
dense. This concerns the identity $CH=d\,1$, not the assertion that every
element of a degenerate algebra is invertible.

For the all-null exterior algebra, an independent inverse is available when
$A=a+N$ has $a\neq0$:

$$
A^{-1}=\frac1a\sum_{k=0}^{n}(-N/a)^k,
\qquad N^{n+1}=0.
$$

This is a useful independent oracle. Negative $a$ is allowed for inversion;
the positive-scalar restrictions on noninteger powers do not apply here.

## Generalized anti-involution and FLS recurrence

The talk extends the construction by replacing reversion with a
dimension-dependent anti-involution $\tau$, then applying an FLS recurrence
to $H=A\tau(A)$. In odd dimensions the recurrence leaves a scalar plus
pseudoscalar, which needs one further central conjugation. Simply repeating
the six-dimensional scalar factors with ordinary reversion does not implement
this extension.

### Construct the anti-involution in an orthogonal basis

Let $e_0,\ldots,e_{n-1}$ be the stored orthogonal basis vectors. Define

$$
f(n)=\max\left(0,\left\lfloor\frac{n-5}{2}\right\rfloor\right),
\qquad 4\leq n\leq11.
$$

Let $\sigma$ negate the last $f(n)$ basis vectors and fix the others, and set
$\tau(X)=\sigma(\widetilde X)$. For native blade bitmap $m$,
with $k=\operatorname{popcount}(m)$ and
$F=(2^{f(n)}-1)2^{n-f(n)}$, the coefficient sign is

$$
\tau(e_m)=
(-1)^{k(k-1)/2+\operatorname{popcount}(m\mathbin{\&}F)}e_m.
$$

Here the bitmap identifies the exterior basis blade, independently of its
display name or presentation order. This compact formula reproduces the
sign blocks of slide 7:

| Dimension | Negated vector indices | Reduced FLS order $L$ | Native FLS order |
| --------- | ---------------------- | --------------------- | ---------------- |
| 4         | None                   | 2                     | 4                |
| 5         | None                   | 2                     | 8                |
| 6         | None                   | 4                     | 8                |
| 7         | 6                      | 4                     | 16               |
| 8         | 7                      | 8                     | 16               |
| 9         | 7, 8                   | 8                     | 32               |
| 10        | 8, 9                   | 16                    | 32               |
| 11        | 8, 9, 10               | 16                    | 64               |

The reduced order is

$$
L(n)=2^{\lfloor(n-2)/2\rfloor}.
$$

Negating orthogonal basis vectors preserves their Gram matrix, including
zero and nonunit diagonal entries. Therefore $\sigma$ is an involutive
Clifford automorphism commuting with reversion, so

$$
\tau(XY)=\tau(Y)\tau(X),\qquad \tau^2(X)=X.
$$

Consequently $\tau(H)=H$, and every power of $H$ is also fixed. The fixed
linear space $W=\{X:\tau(X)=X\}$ is generally **not** a subalgebra.
For $X,Y\in W$, their product belongs to $W$ exactly when $XY=YX$.
The recurrence meets this condition because its operands are polynomials in
one $H$ with central coefficients.

For a non-diagonal Gram matrix $G$, a vector sign matrix $S$ defines an
automorphism only if $S^TGS=G$. Cross terms between a flipped and an unflipped
vector violate this condition. For example, in dimension seven with
$G_{0,6}=1/4$, the proposed signs give
$\tau(e_0e_6)-\tau(e_6)\tau(e_0)=1/2$. The initial implementation must
check for an exactly diagonal stored Gram matrix before using this path.

A future general-Gram extension can construct a metric-preserving map from
an orthogonal frame: if $G=U\Lambda U^T$, use $R=USU^T$, lift $R$ to exterior
grades, and compose that outermorphism with reversion. Transporting the full
recurrence to the diagonal frame is another option. Both require separate
basis-transport and numerical validation; neither is part of the initial
higher-dimensional dispatcher.

### Planned extension for non-diagonal Gram matrices

Prefer transporting the full inverse calculation to an orthogonal frame.
It gives the recurrence a diagonal product backend and also permits the
optional fixed-space kernels. A transformed anti-involution in the original
basis fixes the sign-rule issue but retains the cost of general-Gram products.

For the basis convention $f_j=\sum_i e_iU_{ij}$, the new vector Gram matrix
is $U^TGU=\Lambda$. Let $\mathcal U$ be the exterior extension of $U$,
mapping diagonal-frame multivectors to the original algebra. Then

$$
\widehat A=\mathcal U^{-1}(A),\qquad
\widehat X=\operatorname{inverse}_{\Lambda}(\widehat A),\qquad
X=\mathcal U(\widehat X).
$$

This transports every grade, not just vectors. For equally sized ascending
index sets $I,J$, the coefficient of $e_I$ in $\mathcal U(f_J)$ is
$\det U_{I,J}$; the scalar coefficient is unchanged. Since $U$ is orthogonal,
the inverse transformation uses the corresponding minors of $U^T$.
These formulas completely determine orientation and coefficient order.

An implementation of this extension should:

1. Compute `eigenvalues, U = np.linalg.eigh(G)` and create a private numeric
   algebra with `gram=np.diag(eigenvalues)`. Preserve the eigenvalues; do not
   threshold them to zero or normalize them to a signature. No inverse of
   $G$ is required, so the construction includes degenerate metrics.
2. Normalize the original input by its positive coefficient scale, then apply
   the inverse exterior transformation to its complete array, using native
   masks grouped by grade. Check reconstruction by transforming back: use
   the relative $64\epsilon$ maximum-coefficient guard on the round-trip error.
   A zero transformed coefficient can be a legitimate cancellation; do not
   compare zero/nonzero positions across different bases. Nonfinite values,
   normalization loss, or excessive reconstruction error decline the path.
3. Run the checked diagonal-frame polynomial candidate. A miss goes directly
   to the original algebra's solve; do not solve in the auxiliary frame and
   then dispatch again in the original algebra.
4. Transform a successful candidate back, divide by the original input scale,
   and construct it with the original numeric algebra. Recheck both full
   products against the original input,
   original Gram matrix, and caller's tolerances. Floating-point diagonalization
   is approximate, so a check only in the auxiliary algebra is insufficient.
5. Cache the frame and its transform representation on the immutable numeric
   algebra. Cache keys and coefficient indices must not use presentation names.

Grade-block matrices of minors are a straightforward reference implementation.
For larger dimensions, factor $U$ into coordinate plane rotations and any
required reflections and apply their exterior actions directly. A plane
rotation mixes only coefficient pairs containing exactly one of its two
indices, with signs derived from wedge order; this avoids allocating a dense
$2^n\times2^n$ transform and gives $O(n^2 2^n)$ coefficient work for a full
frame change. Validate these actions against the minors before optimizing.

Concretely, for a plane rotation with vector matrix
$\left(\begin{smallmatrix}c&-s\\s&c\end{smallmatrix}\right)$ on indices
$p<q$, pair a bitmap $m$ containing $p$ but not $q$ with
$m'=m\mathbin{\oplus}2^p\mathbin{\oplus}2^q$. If
$\varepsilon_m=(-1)^{\#\{j\in m:p<j<q\}}$, their coefficients transform as

$$
\begin{pmatrix}a'_m\\a'_{m'}\end{pmatrix}
=\begin{pmatrix}c&-s\varepsilon_m\\s\varepsilon_m&c\end{pmatrix}
\begin{pmatrix}a_m\\a_{m'}\end{pmatrix}.
$$

Coefficients containing both indices or neither stay unchanged. Use copies
of each input pair before writing either output. A coordinate reflection
negates exactly the coefficients whose masks contain the reflected index.
These rules specify the exterior actions of a factored orthogonal matrix;
their application order must follow the chosen matrix factorization.

Frame construction failures, unresolved reconstruction error, lost coefficients,
or failed original-algebra residuals decline the candidate. This extension
needs its own measurements before replacing the initial non-diagonal fallback.
Repeated eigenvalues may change the chosen orthogonal frame, but must not
change the verified inverse or leak that frame into the returned presentation.

### Rescale the distinguished central coefficients

For odd $n$, let $I=e_0\wedge\cdots\wedge e_{n-1}$. This pseudoscalar is
central and is fixed by the selected $\tau$. Use the central subalgebra

$$
Z=\begin{cases}
\mathbb R1,&n\text{ even},\\
\operatorname{span}_{\mathbb R}\{1,I\},&n\text{ odd}.
\end{cases}
$$

For degenerate metrics this need not be the entire center. Define $\Pi_Z$
as the projection onto these stored scalar and, in odd dimensions,
pseudoscalar coefficients, and define

$$
U_\lambda(X)=X+(\lambda-1)\Pi_Z(X).
$$

This rescales `data[0]`, and also `data[-1]` when $n$ is odd. It never
negates every nonscalar coefficient.

### Evaluate the reduced characteristic recurrence

Set $H=A\tau(A)$ and evaluate

$$
\begin{aligned}
D_1 &= U_{-(L-1)}(H),\\
D_k &= U_{-(L-k)/k}(D_{k-1}H),\qquad 2\leq k\leq L-1,\\
E &= D_{L-1}H.
\end{aligned}
$$

The successive positive coefficient magnitudes are $(L-k)/k$, for
$k=1,\ldots,L-1$. For $L=4$ they are $3,1,1/3$; for $L=8$ they are
$7,3,5/3,1,3/5,1/3,1/7$. Generate them from the formula rather than storing
dimension-specific lists. In dimension six this is exactly the earlier
$C$ recurrence. In dimension five, rescaling both central coefficients
allows a shorter order-two recurrence; the earlier scalar-only order-four
formula remains valid and is retained by the initial dispatcher.

The substantive reduced characteristic identity is $E\in Z$. This is the
dimension-specific result supplied by the talk's FLS construction, not a
consequence of the anti-involution property alone. The polynomial degree
must be validated independently when implementing or extending the family.
Slide 14 supplies the recurrence and odd-dimensional clearing step; this
specification does not claim a new proof of the reduced order in every
dimension and signature.

For even $n$, $E=d1$, and the candidate is

$$
X=\tau(A)(D_{L-1}/d),\qquad d\neq0.
$$

For odd $n$, write $E=a+bI$ and form its central conjugate $E'=a-bI$.
Then

$$
E'E=EE'=\delta1,\qquad \delta=a^2-b^2I^2,
$$

and the candidate is

$$
X=\tau(A)E'(D_{L-1}/\delta),\qquad \delta\neq0.
$$

Compute $E'E$ with the geometric product and extract its scalar only after
checking its scalar identity. Never assume $I^2=-1$ or $I^2=1$: derive it
from the actual algebra. In an orthogonal frame,
$I^2=(-1)^{n(n-1)/2}\prod_jG_{jj}$; it may be zero or a nonunit real
number. In particular, when $I^2=0$, the clearing denominator is $a^2$.
This step never divides by $I$ and remains meaningful for degenerate metrics.

All $D_k$ commute with $H$; $E'$ is central. Thus the displayed candidates
satisfy $AX=1$ whenever the characteristic identity holds and the denominator
is nonzero. The finite-dimensional argument above then gives $XA=1$.
Implementation still checks both products numerically.

Using ordinary backend products, the unshortened even path needs $L+1$
geometric products; the odd path needs $L+3$, including $E'E$ and $E'D$.
Residual checking adds two. For dimensions seven through eleven these are
respectively $7,9,11,17,19$ products before validation.

### Numerical reach and dimensions beyond eleven

Slide 2 reports successful numerical use for $4\leq n\leq11$, including
degenerate signatures, and loss of float64 precision at $n=12$, where the
reduced polynomial has degree 32. This is an empirical report about an
implementation, not a proof of uniform numerical accuracy or an algebraic
ceiling at eleven. Even within the reported range, cancellation can make an
individual candidate unusable under Galaga's existing tolerances.

The sign-block rule and order suggest further extensions, but dimensions
twelve and higher remain outside the proposed automatic path. Establish the
reduced characteristic identity for each extension, measure conditioning,
and investigate better evaluation or higher precision before enabling it.
The baseline continues to support those dimensions subject to resources and
its existing residual checks.

## Numerical acceptance and fallback

### Scale before taking products

Let $s=\max_i|A_i|$ in the native coefficient array and compute $B=A/s$.
Zero has no inverse. For nonzero finite $s$, compute a candidate $Y$ for
$B^{-1}$ and return the candidate $X=Y/s$ for $A^{-1}$.

This coefficient scale is positive, requires no metric assumption, and is not
the GA norm. For the unshortened formulas,

$$
d(tA)=t^4d(A)\quad(n\leq4),\qquad
d(tA)=t^8d(A)\quad(n=5,6).
$$

The generalized even-dimensional denominator scales as $t^{2L}$;
its odd-dimensional clearing denominator scales as $t^{4L}$.

Therefore a fixed absolute cutoff on $d$ is unsuitable. For example, in
Euclidean dimension six, $A=2+e_1$ has inverse $(2-e_1)/3$ and denominator
$d=-81$. For $0.01A$, the denominator is $-8.1\times10^{-15}$: the source's
`SMALL=1e-12` rejects it despite unchanged relative conditioning.

Divide arrays directly by $s$ and $d$; do not form their reciprocals or the
combined product $sd$ first. Those intermediate scalars can overflow or
underflow even when the desired quotient is representable. If normalization
turns any nonzero stored coefficient into zero, decline the fast path.
Scaling coefficients cannot prevent every failure caused by an extreme Gram
matrix; nonfinite intermediates must decline the path too.

### Check the denominator's scalar identity

For the nonscalar branch, retain the entire computed $D=CH$. Define

$$
m=\max_i|D_i|,\qquad
\eta=\frac{\max_{i>0}|D_i|}{m}.
$$

The proposed initial guard accepts the denominator only if $m>0$,
$d=D_0\neq0$, all coefficients are finite, and
$\eta\leq64\epsilon$, where $\epsilon$ is float64 machine epsilon.
The maximum of an empty nonscalar slice is zero. This conservative internal
guard detects unresolved cancellation; it is not a singularity criterion.
It may send otherwise invertible values to the fallback. Do not use the
caller's `atol` as an absolute determinant threshold.

For the generalized path, first check that $E$ lies in the distinguished
central subalgebra to the same relative $64\epsilon$ bound: exclude only
index zero for even dimensions, or indices zero and $2^n-1$ for odd ones.
Retain every coefficient while forming $E'$; do not erase a tolerated
noncentral tail. Then check the full scalar identity of $E'E$ in odd
dimensions. These guards can reject a value even when the final inverse
would pass the caller's tolerances. Keep the guards and record fallback
frequency before considering any separate change to their bounds.

### Check the inverse itself

Require finite candidate coefficients and verify on the **original** input

$$
AX\approx1,\qquad XA\approx1.
$$

Both complete coefficient arrays must satisfy `np.allclose` against the
identity with the caller's existing `rtol` and `atol`. Thus a nonscalar
residual has absolute allowance `atol`, while the scalar identity coefficient
has allowance `atol + rtol`. Keep this existing convention; do not replace
it with average error or a residual bound multiplied by the input's norm.

A zero denominator, excessive nonscalar denominator residue, overflow,
unrepresentable candidate, or failed inverse check declines the fast path.
The public operation then runs the existing solve on the original input.
Failure of that solve or its checks raises the existing
`ValueError("multivector is not invertible")`. Never return `None`, a
pseudoinverse, or a projected answer from the public operation.

## Complete reference Python

This block is executable against the current numeric core. `inverse_with_jones`
is a reference name for this document, not a proposed additional public API.
In production, keep the dispatcher named `inverse` and extract its present
solve into a private helper. The fallback below performs the solve directly,
so it cannot recursively re-enter the proposed dispatcher.

```python
import numpy as np

from galaga.core import Multivector


def scalar_rescale(value: Multivector, factor: float) -> Multivector:
    data = value.data.copy()
    data[0] *= factor
    return value.algebra.multivector(data)


def central_rescale(value: Multivector, factor: float) -> Multivector:
    data = value.data.copy()
    data[0] *= factor
    if value.algebra.n % 2:
        data[-1] *= factor
    return value.algebra.multivector(data)


def identity_residue_ok(value, *, allow_pseudoscalar=False):
    if not np.all(np.isfinite(value.data)):
        return False
    magnitude = float(np.max(np.abs(value.data)))
    if magnitude == 0.0:
        return False
    stop = -1 if allow_pseudoscalar else None
    tail = float(np.max(np.abs(value.data[1:stop]), initial=0.0))
    return tail / magnitude <= 64.0 * np.finfo(np.float64).eps


def scalar_denominator(value):
    if not identity_residue_ok(value):
        return None
    denominator = float(value.scalar_part)
    return denominator if denominator != 0.0 else None


def verified_inverse(value, candidate, *, rtol, atol):
    if not np.all(np.isfinite(candidate.data)):
        return False
    try:
        with np.errstate(over="raise", divide="raise", invalid="raise"):
            left = value * candidate
            right = candidate * value
        identity = value.algebra.identity.data
        return bool(
            np.allclose(left.data, identity, rtol=rtol, atol=atol)
            and np.allclose(right.data, identity, rtol=rtol, atol=atol)
        )
    except (FloatingPointError, OverflowError, ValueError):
        return False


def jones_candidate(value, *, rtol, atol):
    if value.algebra.n > 6:
        return None
    scale = float(np.max(np.abs(value.data)))
    if scale == 0.0 or not np.isfinite(scale):
        return None

    try:
        with np.errstate(
            over="raise", divide="raise", invalid="raise", under="ignore"
        ):
            normalized = value / scale
            if np.any((value.data != 0.0) & (normalized.data == 0.0)):
                return None
            reversed_value = ~normalized
            h = normalized * reversed_value

            if not np.any(h.data[1:] != 0.0):
                denominator = float(h.scalar_part)
                if denominator == 0.0:
                    return None
                candidate = reversed_value / denominator
            else:
                if value.algebra.n <= 4:
                    c = scalar_rescale(h, -1.0)
                else:
                    p = scalar_rescale(h, -3.0) * h
                    q = scalar_rescale(p, -1.0) * h
                    c = scalar_rescale(q, -1.0 / 3.0)

                d = c * h
                denominator = scalar_denominator(d)
                if denominator is None:
                    return None
                candidate = reversed_value * (c / denominator)

            candidate = candidate / scale
    except (FloatingPointError, OverflowError, ValueError, ZeroDivisionError):
        return None

    if verified_inverse(value, candidate, rtol=rtol, atol=atol):
        return candidate
    return None


def tau_signs(n):
    if not 4 <= n <= 11:
        raise ValueError("tau sign rule is specified for dimensions 4 through 11")
    flipped_count = max(0, (n - 5) // 2)
    flipped_mask = ((1 << flipped_count) - 1) << (n - flipped_count)
    signs = np.empty(1 << n, dtype=np.float64)
    for mask in range(1 << n):
        grade = mask.bit_count()
        parity = grade * (grade - 1) // 2 + (mask & flipped_mask).bit_count()
        signs[mask] = -1.0 if parity % 2 else 1.0
    return signs


def tau_fls_candidate(value, *, rtol, atol):
    algebra = value.algebra
    n = algebra.n
    if not 4 <= n <= 11:
        return None
    gram = algebra.gram
    if not np.array_equal(gram, np.diag(np.diag(gram))):
        return None
    scale = float(np.max(np.abs(value.data)))
    if scale == 0.0 or not np.isfinite(scale):
        return None

    try:
        with np.errstate(
            over="raise", divide="raise", invalid="raise", under="ignore"
        ):
            normalized = value / scale
            if np.any((value.data != 0.0) & (normalized.data == 0.0)):
                return None
            tau_value = algebra.multivector(tau_signs(n) * normalized.data)
            h = normalized * tau_value

            if not np.any(h.data[1:] != 0.0):
                denominator = float(h.scalar_part)
                if denominator == 0.0:
                    return None
                candidate = tau_value / denominator
            else:
                order = 1 << ((n - 2) // 2)
                d = central_rescale(h, -(order - 1))
                for k in range(2, order):
                    d = central_rescale(d * h, -(order - k) / k)
                e = d * h
                odd = bool(n % 2)
                if not identity_residue_ok(e, allow_pseudoscalar=odd):
                    return None

                if odd:
                    conjugate_data = e.data.copy()
                    conjugate_data[-1] *= -1.0
                    e_conjugate = algebra.multivector(conjugate_data)
                    denominator = scalar_denominator(e_conjugate * e)
                    if denominator is None:
                        return None
                    inverse_h = e_conjugate * (d / denominator)
                else:
                    denominator = scalar_denominator(e)
                    if denominator is None:
                        return None
                    inverse_h = d / denominator
                candidate = tau_value * inverse_h

            candidate = candidate / scale
    except (FloatingPointError, OverflowError, ValueError, ZeroDivisionError):
        return None

    if verified_inverse(value, candidate, rtol=rtol, atol=atol):
        return candidate
    return None


def left_regular_inverse(value, *, rtol, atol):
    try:
        with np.errstate(over="raise", divide="raise", invalid="raise"):
            coefficients = np.linalg.solve(
                value.algebra.left_action(value),
                value.algebra.identity.data,
            )
            candidate = value.algebra.multivector(coefficients)
    except (
        np.linalg.LinAlgError,
        FloatingPointError,
        OverflowError,
        TypeError,
        ValueError,
    ):
        raise ValueError("multivector is not invertible") from None
    if not verified_inverse(value, candidate, rtol=rtol, atol=atol):
        raise ValueError("multivector is not invertible")
    return candidate


def inverse_with_jones(value, *, rtol=1e-10, atol=1e-12):
    if not isinstance(value, Multivector):
        raise TypeError("inverse expects a Multivector")
    if value.algebra.n <= 6:
        candidate = jones_candidate(value, rtol=rtol, atol=atol)
    else:
        candidate = tau_fls_candidate(value, rtol=rtol, atol=atol)
    if candidate is not None:
        return candidate
    return left_regular_inverse(value, rtol=rtol, atol=atol)
```

Tolerance arguments have the same intended finite, nonnegative values as
the existing inverse. This proposal does not add a new tolerance-validation
API. `np.errstate` is local and must not change the process-wide NumPy policy.
Do not catch resource failures or arbitrary exceptions as numerical misses.

### Desk examples

Execute this block after the reference implementation:

```python
from galaga.core import Algebra

euclidean = Algebra(6)
e1 = euclidean.basis_vectors()[0]
a = 2 + e1
expected = (2 - e1) / 3
assert inverse_with_jones(a).almost_equal(expected)
assert inverse_with_jones(0.01 * a).almost_equal(expected / 0.01)

exterior = Algebra(0, 0, 6)
u, v, w, *_ = exterior.basis_vectors()
n = u + (v ^ w)
a = 2 + n
expected = 0.5 - n / 4 + (n * n) / 8
assert n * n == 2 * (u ^ v ^ w)
assert inverse_with_jones(a).almost_equal(expected)
assert a * expected == expected * a == exterior.identity

# Odd-dimensional clearing with a nonzero pseudoscalar coefficient.
odd = Algebra(7)
pseudoscalar_data = np.zeros(odd.dim)
pseudoscalar_data[-1] = 1.0
i7 = odd.multivector(pseudoscalar_data)
u7 = odd.basis_vectors()[0]
a7 = 2 + u7 / 8 + i7 / 16
x7 = tau_fls_candidate(a7, rtol=1e-10, atol=1e-12)
assert x7 is not None
assert verified_inverse(a7, x7, rtol=1e-10, atol=1e-12)
assert x7.almost_equal(left_regular_inverse(a7, rtol=1e-10, atol=1e-12))

# An 11D central input has an independently known inverse.
high = Algebra(11)
pseudoscalar_data = np.zeros(high.dim)
pseudoscalar_data[-1] = 1.0
i11 = high.multivector(pseudoscalar_data)
a11 = 2 + i11 / 16
i11_squared = float((i11 * i11).scalar_part)
expected11 = (2 - i11 / 16) / (4 - i11_squared / 256)
x11 = tau_fls_candidate(a11, rtol=1e-10, atol=1e-12)
assert x11 is not None
assert x11.almost_equal(expected11)
```

The 11D central example checks the clearing step; it does not exercise every
fixed-space slot. The broader implementation tests below are still required.

## Alternative polynomial for cross-checking the factorization

For the five/six-dimensional branch, define the nonscalar-negation operation
$\operatorname{bar}(X)=2\langle X\rangle_0\,1-X$. The Acus comparison
expression in the pinned source can be evaluated as follows:

```python
def acus_terms(h):
    def bar(x):
        return 2 * x.scalar_part - x

    hb = bar(h)
    s = h * bar(h * h) + 2 * bar(hb * bar(hb * hb))
    return s, s * h
```

Algebraic expansion gives $S_{\mathrm{Acus}}=-3C$ and
$S_{\mathrm{Acus}}H=-3d\,1$, so the ratio defining the inverse agrees.
Compare these intermediate identities, not just the final quotient: the two
formulations have different denominator signs and factors. This checks the
factorization; it is not an independent numeric product implementation.

## Required implementation validation

Adding the runtime path requires unit tests, not just notebook output.
Acceptance checks must exercise the real algebra and retain the solve as an
independent algorithmic oracle. Do not require every near-singular input to
produce identical acceptance decisions from differently conditioned methods.

| Area                       | Required cases and checks                                                                                                                                                                     |
| -------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Dimensions                 | Every $n=0,\ldots,11$; scalars, exact scalar shortcuts, lower-dimensional formula, five/six-dimensional formula, and every reduced FLS order                                                      |
| Six-dimensional signatures | All 28 triples $(p,q,r)$ with $p+q+r=6$, multiple seeded dense inputs per triple, and permutations of diagonal entries                                                                        |
| General Gram matrices      | Scaled diagonal, oblique nondegenerate, oblique degenerate, native-null CSTA, and native-null CGA                                                                                             |
| Algebraic intermediates    | Derive $H$ from products; check its reversion; compare factored $C$ with its power expansion; check the nonscalar part of $CH$; compare the Acus sign/factor identities                       |
| Anti-involution            | Reproduce slide 7 sign blocks; verify $\tau^2=1$ and $\tau(XY)=\tau(Y)\tau(X)$ using actual products; verify $H$ and its powers are fixed; cover vectors affected by every selected sign flip |
| Higher-dimensional metrics | Positive, indefinite, degenerate, all-null, nonunit, and permuted diagonal entries in dimensions seven through eleven; derive metric factors from the algebra                                   |
| Central recurrence         | Check $E$ has only permitted central coefficients; odd cases with nonzero pseudoscalar coefficient and positive, negative, zero, and nonunit $I^2$; check the complete product $E'E$           |
| Inverse correctness        | Check both products against identity; compare coefficients with the independently called solve on well-conditioned accepted inputs                                                            |
| Exterior oracle            | Positive and negative nonzero scalar parts; mixed-grade nilpotents with nonzero nonscalar square; compare with the terminating geometric series                                               |
| Singular inputs            | Zero, nonzero all-null values with zero scalar part, null vectors, and the Euclidean zero divisor $1+e_1$                                                                                     |
| Scale behavior             | Fixed well-conditioned values scaled by $\pm10^k$, including $k=\pm2,\pm100,\pm200$ when their inverses are representable; the deterministic $0.01(2+e_1)$ regression                         |
| Numerical misses           | Exactly zero or underflowed denominator, nonscalar denominator residue, extreme Gram entries, coefficient loss on normalization, unrepresentable output, and failure of either residual check |
| Fallback dispatch          | Prove a validated fast result avoids `left_action`/solve; prove each numerical miss invokes the baseline exactly once without recursive dispatch                                              |
| Unsupported domains        | Non-diagonal seven-dimensional metrics and dimensions twelve and above use the baseline; demonstrate failure of the raw sign rule for cross terms and of the old six-dimensional formula in dimension seven |
| Product backends           | Exercise every backend supporting each chosen metric; no private Euclidean multiplication tables or basis-order assumptions                                                                   |
| Public integration         | Facade `inverse`, division, negative integer powers, dependent duality calls, tracked operation IDs, named values, and annotation rendering retain their contracts                            |
| Ownership and environment  | Inputs and Gram matrices remain unchanged; result uses the same numeric algebra; Python 3.11 and 3.14; no dependency additions                                                                |

For basis changes, construct an invertible vector transformation, derive its
exterior lift from minors, and transport both the Gram matrix and coefficients.
Compute products before comparing the transported inverse. Renaming blades or
changing presentation order alone is not a numeric basis-change test.

For the planned non-diagonal extension, also check the exterior lift against
wedges of transformed basis vectors, transport both products, and compare the
returned inverse with an original-frame solve. Include indefinite and degenerate
Gram matrices, repeated eigenvalues, tiny nonzero eigenvalues, frame permutations,
and reflections. Test cache reuse and result ownership; the auxiliary algebra
must never become the returned value's algebra.

The denominator guard and inverse checks are separate: a scalar-looking $D$
does not establish that a floating-point inverse is accurate. Tests must
include candidates whose denominator passes but whose two-sided check fails.
Check error behavior and fallback ownership as well as successful outputs.

Include a deterministic high-order cancellation case that declines the
polynomial path while the baseline succeeds. Do not weaken either guard to
make every dense 10D/11D sample pass. For affordable independent high-dimensional
oracles, include sparse values with a known polynomial inverse and all-null
values with a terminating geometric-series inverse, alongside selected full
left-regular comparisons. Cases confined to an unaffected smaller subalgebra
do not establish the correctness of the higher-dimensional sign rule.

## Optional sparse multiplication from the talk

The reference uses ordinary products and does not require special tables.
Slides 8–10 describe a further optimization: retain only the $+1$ slots of
$\tau$ and compute a projected product on that fixed space. This is valid
as the full product for the commuting recurrence operands, not for arbitrary
multivectors or arbitrary pairs of fixed-space elements.

In a diagonal basis, $e_a e_b=\gamma_{ab}e_{a\mathbin{\oplus}b}$.
Derive every $\gamma_{ab}$ from the actual metric/product backend. It can
be zero or a nonunit real factor; a Euclidean sign table is insufficient.
For fixed-space output slots $c\neq0$, commuting basis pairs $a<b$ with
$a\mathbin{\oplus}b=c$ contribute

$$
Z_c=\sum_{a<b}\gamma_{ab}(X_aY_b+X_bY_a),
\qquad
Z_0=\sum_a\gamma_{aa}X_aY_a.
$$

The sums use only fixed-space input slots and pairs whose product is fixed.
Pairs whose products are anti-fixed contribute only to the omitted part;
that part vanishes for the exact commuting recurrence. Floating-point
projection changes the evaluation, so compare it against ordinary products
and retain the final full two-sided residual checks.

For six dimensions, slide 8 has 28 fixed slots and six commuting pairs for
each nonzero output row. Its restricted product therefore needs
$28+2\cdot6\cdot27=352$ real coefficient multiplications, compared with
$64^2=4096$ for a straightforward dense product. This count excludes object
handling, metric/backend setup, and residual checks.

Slide 9 also factors odd-dimensional fixed-space values as $u+wI$ using the
preceding even-dimensional storage. Since $I$ is central,

$$
(u_1+w_1I)(u_2+w_2I)
=(u_1u_2+I^2w_1w_2)+(u_1w_2+w_1u_2)I.
$$

This identity is valid, but using it as a coordinate representation requires
that the chosen $w\mapsto wI$ span the remaining slots. The construction
must check that assumption; in particular it fails for all-null metrics,
where $e_jI=0$. Restrict that storage optimization to validated nondegenerate
metrics. Derive orientation and metric factors from products rather than
dropping the highest bitmap bit. The full-product odd clearing step above
does not require this storage optimization or an invertible pseudoscalar.

Any optimized kernel needs independent product tests, including nonunit and
degenerate diagonal metrics, and checks that noncommuting operands never use
it as a general product. Its table construction must not depend on display
order, blade aliases, or Euclidean-only multiplication factors.

## Reference experiment record

Temporary tests of the executable reference and frame-transport prototypes
were run on 10 October 2026 against numeric core commit `1c3afb1`, on Python
3.11 and 3.14. All **54 checks passed on each interpreter**. These are
preliminary mathematical and implementation experiments; the production path
has not been added, and its required unit tests remain part of implementation.

The experiments covered:

- Dense inputs in every dimension four through eleven for positive,
  alternating-sign, and degenerate diagonal metrics. For reproducibility,
  the metrics used ones, ones with odd indices negated, or ones with
  `entries[1::3] = -1` and `entries[2::3] = 0`. The generator was
  `np.random.default_rng(6000 + n + offset)`, with offsets 0, 100, and 200
  respectively; input coefficients were uniform in $[-0.005,0.005]$ with
  2 added to the scalar. Each case checked the anti-involution against actual
  products and compared accepted candidates with the original solve.
- Odd clearing with a nonzero pseudoscalar coefficient and $I^2=-1,1,0,-32$;
  scales $\pm10^k$ for $k=-200,-100,-2,2,100,200$; singular inputs;
  normalization loss; unsupported-domain dispatch; and fallback ownership.
- Full exterior basis transport in dimension seven for non-diagonal indefinite
  and degenerate Gram matrices. Checks included independent mixed-grade product
  transport, explicit wedges of transformed vectors, original-frame inverse
  residuals, and comparison with the original solve. Coordinate plane rotations
  and reflections also matched the matrices of exterior minors.
- All executable Python blocks in this specification, including the 11D
  central example with an independently known inverse.

There were 24 dense recurrence cases: all 18 cases in dimensions four through
nine passed the candidate guards, while all six in dimensions ten and eleven
declined the polynomial path. The baseline succeeded for all 24. A separate
11D all-null input $2+e_0+e_1\wedge e_2$ also declined the polynomial guard,
while its solve agreed with the terminating inverse series.

Thus the full-product reference is a correct checked candidate strategy for
these experiments, but its high-order evaluation has substantial cancellation
under the proposed guard. Stable evaluation and measured fallback rates need
attention before automatic activation in 10D/11D. Passing these finite checks
does not establish the reduced characteristic identity for all inputs or
validate dimensions beyond eleven.

## Performance and activation

Benchmark the checked path, including normalization, scalar-identity checks,
and both inverse residuals. Compare with the current checked solve, reporting
dimension, metric, backend, dense/sparse coefficients, warm/cold caches, and
fallback frequency. A small product count does not guarantee a speedup on every
backend. Automatic activation must be justified by measured workloads.

The optimized Euclidean tables in the source's `InverseSupport_6D.py` and the
talk's sparse kernels are not part of the initial implementation. The
algorithm above is complete using ordinary backend products. Any later
specialized multiplication must derive its signs and metric factors and
receive its own correctness and timing review.

Slides 10–12 and 16 report operation counts and timings for the author's
engine compared with `clifford` 1.5.1 on Python 3.11 with Numba. They illustrate
the benefit of sparse multiplication and the cost of object overhead; they
are not Galaga benchmarks. In particular, the proposed reference retains
strict numerical guards and two full residual products, so its timing and
fallback rate must be measured separately.

Before activation, update [ADR-008](../adrs/008-left-regular-general-inverse.md)
to record the selected dispatch policy and update
[SPEC-003](SPEC-003-product-and-duality-conventions.md#norm-and-inverse)
to describe the implemented path.

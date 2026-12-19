"""Convert between Galaga CSTA and four-complex-component twistors."""

import marimo

__generated_with = "0.24.2"
app = marimo.App(width="medium")


@app.cell
def _():
    import marimo as mo
    import matplotlib.pyplot as plt
    import numpy as np
    from galaga_matrix import MatrixRepr

    import galaga_marimo as gm
    from galaga import Algebra, exp, grade, is_even, presets
    from galaga.models import ConformalSpacetimeModel

    return (
        Algebra,
        ConformalSpacetimeModel,
        MatrixRepr,
        exp,
        gm,
        grade,
        is_even,
        mo,
        np,
        plt,
        presets,
    )


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    # From Galaga spacetime to twistor space and back

    **Can you change both light rays and still recover the same event?**
    Move an event in real Minkowski spacetime, then change the two twistors
    used to describe it. Watch where the rays meet.

    A twistor $Z=(\omega,\pi)$ is **one column of four complex numbers**,
    split into two pairs $\omega,\pi\in\mathbb C^2$. Each nonzero column
    gives a point $[Z]$ of projective twistor space $\mathbb{CP}^3$.

    | Galaga CSTA | Twistor description |
    |:---|:---|
    | Spinor in a chosen eight-real-dimensional ideal | One column $Z\in\mathbb C^4$ |
    | Lightlike line through finite spacetime | One projective null twistor $[Z]$ with $\pi\ne0$ |
    | Finite event $X$ | A projective line $\mathbb{CP}^1$ spanned by two incident columns |
    | Arbitrary even multivector $A$ | A $4\times4$ complex matrix acting on columns |

    We use natural units with $c=1$ and the frame from
    [CSTA spinors and twistors](./csta_spinors_and_twistors.py).

    ## 1 · One event, many pairs
    """)
    return


@app.cell(hide_code=True)
def _(mo, np):
    event_inputs = mo.ui.array([
        mo.ui.slider(-2, 2, step=0.25, value=value, label=axis, show_value=True, full_width=True)
        for axis, value in zip("txyz", (1, 0.5, -0.5, 0.25), strict=True)
    ])
    pair_choice = mo.ui.radio(
        {
            "Standard pair": np.eye(2),
            "Change both rays": np.array([[1, 1], [1j, 1]]),
            "Multiply the first column by i": np.diag([1j, 1]),
        },
        value="Standard pair",
        inline=True,
        label="Basis of the same line",
    )
    mo.vstack([
        mo.hstack([event_inputs[0], event_inputs[1]], widths="equal", gap=2),
        mo.hstack([event_inputs[2], event_inputs[3]], widths="equal", gap=2),
        pair_choice,
    ])
    return event_inputs, pair_choice


@app.cell
def _(event_inputs, event_to_line, line_to_event, model, pair_choice):
    X = model.event(*event_inputs.value)
    line = event_to_line(X) @ pair_choice.value
    recovered = line_to_event(line)
    return X, line, recovered


@app.cell(hide_code=True)
def _(MatrixRepr, X, gm, line, mo, model, np, recovered, to_spinor):
    incidence_error = max(np.max(np.abs((X * to_spinor(z)).data)) for z in line.T)
    event_error = np.max(np.abs((recovered - X).data))
    mo.vstack([
        gm.md(t"""**Lifted event** $X=$ {X}"""),
        mo.hstack([
            gm.md(t"""**Twistors** $[Z_1\\;Z_2]$

            {gm.block_latex(MatrixRepr(line))}"""),
            gm.md(t"""**Recovered** $(t,x,y,z)^T$

            {gm.block_latex(MatrixRepr(model.coordinates(recovered)[:, None]))}"""),
        ], widths="equal"),
        gm.md(t"""
        Maximum coefficient error **{event_error:.2g}** · Incidence error **{incidence_error:.2g}**
        """),
    ])
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    Each column solves $X\psi(Z)=0$, where $\psi$ converts a column to a
    Galaga spinor. Every nonzero complex combination of the two columns
    also solves it. Identifying $Z$ with $\lambda Z$ for $\lambda\ne0$
    turns this two-dimensional complex subspace into a projective line.

    **Try the last option.** Multiplying one column by $i$ changes its
    components while preserving its projective point. Changing both rays
    selects two different points on the same line.

    ## 2 · Read each column as a light ray

    For a single column the incidence equation leaves one real parameter
    free. We choose time. Each trace below comes from solving for the
    spatial position using only that column. The black dots mark the event
    recovered from the pair.
    """)
    return


@app.cell(hide_code=True)
def _(line, model, np, plt, recovered, twistor_to_ray):
    def plot_rays(columns, event):
        q = model.coordinates(event)
        times = q[0] + np.linspace(-1.5, 1.5, 61)
        fig, axes = plt.subplots(1, 3, figsize=(8.4, 3.25), sharex=True, layout="constrained")
        for j, (column, color, style) in enumerate(zip(columns.T, ("#00776e", "#c35319"), ("-", "--"), strict=True)):
            anchor, velocity = twistor_to_ray(column)
            positions = anchor + times[:, None] * velocity
            for k, ax in enumerate(axes):
                ax.plot(times, positions[:, k], style, color=color, lw=2.4, label=rf"$Z_{j+1}$")
        for k, ax in enumerate(axes):
            ax.scatter(q[0], q[k + 1], s=55, color="#172234", edgecolors="white", zorder=4)
            ax.set(xlabel="time  t", ylabel="xyz"[k], ylim=q[k + 1] + np.array([-1.7, 1.7]))
            ax.spines[["top", "right"]].set_visible(False)
            ax.grid(color="#94a3b8", alpha=0.25)
        axes[0].legend(frameon=False, ncol=2, loc="upper center", bbox_to_anchor=(0.5, 1.22))
        plt.close(fig)
        return fig

    plot_rays(line, recovered)
    return


@app.cell
def _(MatrixRepr, gm, line, model, np, ray_to_twistor, twistor_to_ray):
    anchor, velocity = twistor_to_ray(line[:, 0])
    A = model.event(0, *anchor)
    B = model.event(1, *(anchor + velocity))
    ray_blade = A ^ B
    back = ray_to_twistor(A, B)
    factor = np.vdot(back, line[:, 0]) / np.vdot(back, back)
    ray_error = np.max(np.abs(factor * back - line[:, 0]))
    gm.md(t"""
    The first column gives spatial velocity {MatrixRepr(velocity[None, :])}.
    Taking events $A,B$ on that ray at $t=0,1$ gives a Galaga blade
    $A\\wedge B$ classified as **{model.classify(ray_blade).kind}**.

    In reverse, the two event lines in twistor space intersect at $[Z_1]$.
    After matching their complex scale, the column error is **{ray_error:.2g}**.
    """)
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## 3 · Enter a twistor by hand

    Start with the first column above. Edit its real and imaginary parts
    to see the corresponding CSTA spinor. The round trip works for every
    column, even those with no real light ray. Changing the event or pair
    reloads the first column. A blank entry counts as zero.

    The pairing in this frame is $h(Z,Z)=2\operatorname{Re}(\omega^\dagger\pi)$.
    Set the last two entries to zero to explore the boundary, or try
    $(1,0,1,0)^T$ for a non-null example.
    """)
    return


@app.cell(hide_code=True)
def _(line, mo):
    def component_row(values, label):
        return mo.ui.array([
            mo.ui.number(value=round(float(v), 10), step=0.25, label=f"{label} {j}", full_width=True)
            for j, v in enumerate(values)
        ])

    real_inputs = component_row(line[:, 0].real, "Re")
    imag_inputs = component_row(line[:, 0].imag, "Im")
    mo.vstack([mo.hstack(list(row), widths="equal") for row in (real_inputs, imag_inputs)])
    return imag_inputs, real_inputs


@app.cell
def _(imag_inputs, np, real_inputs, to_column, to_spinor):
    Z = np.array([complex(r or 0, i or 0) for r, i in zip(real_inputs.value, imag_inputs.value, strict=True)])
    psi = to_spinor(Z)
    decoded = to_column(psi)
    return Z, decoded, psi


@app.cell(hide_code=True)
def _(
    MatrixRepr,
    Z,
    decoded,
    gm,
    grade,
    mo,
    np,
    psi,
    twistor_kind,
    twistor_norm,
):
    _description = {
        "zero": "Zero · no projective point",
        "boundary": "Boundary · no finite event",
        "non-null": "Non-null · no real ray",
        "null": "Null · finite light ray",
    }
    mo.vstack([
        gm.md(t"""
        **{_description[twistor_kind(Z)]}** · $h(Z,Z)=$ {twistor_norm(Z):.4g} · Column error **{np.max(np.abs(decoded - Z)):.2g}**
        """),
        mo.hstack([
            gm.md(t"""**Decoded column**

            {gm.block_latex(MatrixRepr(decoded[:, None]))}"""),
            gm.md(t"""
            **Galaga spinor by grade**

            | Grade | Part of $\\psi$ |
            |:---|:---|
            | 0 | {grade(psi, 0)} |
            | 2 | {grade(psi, 2)} |
            | 4 | {grade(psi, 4)} |
            | 6 | {grade(psi, 6)} |
            """),
        ], widths=[1, 3]),
    ])
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## 4 · What do four twistor columns encode?

    Keep all four columns $M(A)_j=Z(Af_j)$, one for the image of each
    spinor basis element $f_j$. This records the action of **any even
    CSTA multivector**. To invert it, express the matrix as a real linear
    combination of the matrices of the even basis blades.

    Try a boost along $x$. Acting on both twistors by $M(R)$ should give
    the same event as the CSTA sandwich $RX\widetilde R$.
    """)
    return


@app.cell(hide_code=True)
def _(mo):
    rapidity = mo.ui.slider(-1.5, 1.5, step=0.1, value=0.6, label="Boost rapidity", show_value=True)
    mo.hstack([rapidity], justify="start")
    return (rapidity,)


@app.cell
def _(X, exp, from_matrix, g0, g1, line, line_to_event, rapidity, to_matrix):
    R = exp(rapidity.value * g1 * g0 / 2)
    action = to_matrix(R)
    recovered_rotor = from_matrix(action)
    boosted_event = R * X * ~R
    boosted_from_line = line_to_event(action @ line)
    return R, action, boosted_event, boosted_from_line, recovered_rotor


@app.cell(hide_code=True)
def _(
    MatrixRepr,
    R,
    action,
    action_basis,
    boosted_event,
    boosted_from_line,
    gm,
    mo,
    model,
    np,
    recovered_rotor,
):
    mo.vstack([
        gm.md(t"""
        The real rank of the blade-to-matrix map is **{np.linalg.matrix_rank(action_basis)}**
        for **{action_basis.shape[1]}** even blades. The boost gives $R=$ {R}.
        """),
        mo.hstack([
            gm.md(t"""**Four columns of** $M(R)$

            {gm.block_latex(MatrixRepr(action))}"""),
            gm.md(t"""**Boosted coordinates**

            {gm.block_latex(MatrixRepr(model.coordinates(boosted_from_line)[:, None]))}"""),
        ], widths=[2, 1]),
        gm.md(t"""
        Recovered $R=$ {recovered_rotor} · Rotor error **{np.max(np.abs((R - recovered_rotor).data)):.2g}**

        Event error between the two actions **{np.max(np.abs((boosted_event - boosted_from_line).data)):.2g}**
        """),
    ])
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## How the conversions work

    ### The frame fixes the meaning of $i$

    In Galaga's $\mathrm{Cl}(2,4)$ let $I$ be the six-dimensional
    pseudoscalar. We choose a projector $P$ and a basis of the even left
    ideal $S=\mathrm{Cl}^+(2,4)P$.

    $$
    P=\tfrac14(1+\gamma_1\gamma_0)(1+n_o\wedge n_\infty),\qquad
    (f_0,f_1,f_2,f_3)=(P,\gamma_0\gamma_2P,I\gamma_0n_oP,I\gamma_2n_oP).
    $$

    Multiplication by $I$ commutes with even elements and squares to $-1$.
    So $\psi(Z)=\sum_j(\operatorname{Re}Z_j+I\operatorname{Im}Z_j)f_j$.
    Solving in the real basis $(f_0,If_0,\ldots,f_3,If_3)$ reverses the map.
    """)
    return


@app.cell
def _(Algebra, ConformalSpacetimeModel, gm, np, presets):
    algebra = Algebra(config=presets.csta(), user_config_files=False)
    model = ConformalSpacetimeModel(algebra)
    g0, g1, g2, _ = model.spacetime_basis_vectors()
    no, ni, I = model.origin, model.infinity, algebra.I
    P = (1 + g1 * g0) * (1 + (no ^ ni)) / 4
    frame = (P, g0 * g2 * P, I * g0 * no * P, I * g2 * no * P)
    spin_basis = np.column_stack([v.data for f in frame for v in (f, I * f)])
    gm.md(t"""
    $I^2=$ {I * I} · $P^2-P=$ {P * P - P} · Real frame rank **{np.linalg.matrix_rank(spin_basis)}**
    """)
    return I, algebra, frame, g0, g1, model, ni, no, spin_basis


@app.cell
def _(algebra, frame, is_even, np, spin_basis):
    def complex_array(value, shape):
        a = np.asarray(value, dtype=complex)
        if a.shape != shape or not np.isfinite(a).all():
            raise ValueError(f"Expected finite complex data of shape {shape}")
        return a

    def to_spinor(column):
        z = complex_array(column, (4,))
        parts = np.column_stack([z.real, z.imag]).ravel()
        return algebra.multivector(spin_basis @ parts)

    def to_column(spinor):
        if spinor.algebra is not algebra:
            raise ValueError("Use the CSTA algebra of this frame")
        scale = np.max(np.abs(spinor.data))
        if scale == 0:
            return np.zeros(4, dtype=complex)
        data = spinor.data / scale
        parts = np.linalg.lstsq(spin_basis, data, rcond=None)[0]
        if np.max(np.abs(spin_basis @ parts - data)) > 1e-10:
            raise ValueError("Expected a spinor in the chosen even ideal")
        return scale * (parts[::2] + 1j * parts[1::2])

    def to_matrix(operator):
        if operator.algebra is not algebra or not is_even(operator, atol=0):
            raise ValueError("Expected an even element of this CSTA algebra")
        return np.column_stack([to_column(operator * f) for f in frame])

    return complex_array, to_column, to_matrix, to_spinor


@app.cell
def _(I, MatrixRepr, frame, g0, gm, grade, ni, no, np):
    # Compute the Hermitian pairing from the geometric product in this frame.
    connector = I * g0 * (no - ni / 2)

    def pairing(u, v):
        real = 4 * float(grade(~u * v * connector, 0))
        imag = -4 * float(grade(~u * I * v * connector, 0))
        return complex(real, imag)

    H = np.array([[pairing(u, v) for v in frame] for u in frame])

    def twistor_norm(z):
        return float((z.conj() @ H @ z).real)

    gm.md(t"""The computed pairing matrix in $h(Z,Z)=Z^\\dagger H Z$ is

    {gm.block_latex(MatrixRepr(H))}""")
    return (twistor_norm,)


@app.cell
def _(algebra, complex_array, np, to_matrix):
    def real_entries(matrix):
        return np.concatenate([matrix.real.ravel(), matrix.imag.ravel()])

    even_blades = [b for k in (0, 2, 4, 6) for b in algebra.basis_blades(k)]
    action_basis = np.column_stack([real_entries(to_matrix(b)) for b in even_blades])
    blade_basis = np.column_stack([b.data for b in even_blades])

    def from_matrix(matrix):
        entries = real_entries(complex_array(matrix, (4, 4)))
        coefficients = np.linalg.solve(action_basis, entries)
        return algebra.multivector(blade_basis @ coefficients)

    return action_basis, from_matrix


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ### From an event to a line and back

    Lift $q=(t,x,y,z)$ to $X=n_o+q+\frac12q^2n_\infty$.
    The translator $T=1-\frac12q n_\infty$ sends $n_o$ to $X$ by a
    sandwich. Its last two matrix columns translate the two spinors at
    the origin. In this frame they form the graph

    $$
    L(q)=\begin{pmatrix}-iQ(q)\\ \mathbf1_2\end{pmatrix},\qquad
    Q(q)=\begin{pmatrix}t+x&-y+iz\\-y-iz&t-x\end{pmatrix}.
    $$

    The code computes the four coefficient matrices of $Q$ from Galaga
    products. For any pair of columns $\binom{\Omega}{\Pi}=L(q)C$ with
    invertible $C$, the lower block is $\Pi=C$. Thus
    $Q=i\Omega\Pi^{-1}$ cancels the basis change. Solving for **real**
    coefficients rejects lines outside real spacetime.
    """)
    return


@app.cell
def _(model, ni, np, to_matrix):
    def translated_line(q):
        translator = 1 - model.spacetime_vector(q) * ni / 2
        return to_matrix(translator)[:, 2:]

    def event_to_line(event):
        if model.classify(event, representation="direct").kind != "event":
            raise ValueError("Expected a finite null CSTA event")
        return translated_line(model.coordinates(event))

    Q_basis = np.stack([1j * translated_line(unit)[:2] for unit in np.eye(4)])
    return Q_basis, event_to_line


@app.cell
def _(Q_basis, complex_array, model, np):
    def real_solve(matrix, target):
        # Stack real and imaginary equations so the unknowns stay real.
        lhs = np.vstack([matrix.real, matrix.imag])
        rhs = np.concatenate([target.real, target.imag])
        solution, _, rank, _ = np.linalg.lstsq(lhs, rhs, rcond=None)
        if rank != lhs.shape[1] or not np.allclose(lhs @ solution, rhs, atol=1e-10, rtol=1e-10):
            raise ValueError("No unique real solution for this incidence problem")
        return solution

    def line_to_event(columns):
        pair = complex_array(columns, (4, 2))
        scales = np.max(np.abs(pair), axis=0)
        if np.any(scales == 0):
            raise ValueError("Zero has no projective meaning")
        pair = pair / scales
        omega, pi = pair[:2], pair[2:]
        if np.linalg.svd(pi, compute_uv=False)[-1] < 1e-10:
            raise ValueError("Need independent columns spanning a finite event line")
        Q = 1j * np.linalg.solve(pi.T, omega.T).T
        q = real_solve(Q_basis.reshape(4, 4).T, Q.ravel())
        return model.event(q)

    return line_to_event, real_solve


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ### From a single column to a ray and back

    Solve $Q(q)\pi=i\omega$ at fixed time. The right side of the spatial
    system is $i\omega-tQ_0\pi$, so two right-hand sides give the position
    at zero and the velocity. In reverse, distinct events $a,b$ on the
    same ray have a common $\pi$ in the kernel of $Q(a)-Q(b)$.

    A nonzero determinant would rule out such a kernel. Here
    $\det Q(a-b)=(a-b)^2$, so the kernel tests lightlike separation.
    """)
    return


@app.cell
def _(Q_basis, complex_array, event_to_line, np, real_solve, twistor_norm):
    def twistor_kind(column):
        z = complex_array(column, (4,))
        scale = np.max(np.abs(z))
        if scale == 0:
            return "zero"
        z = z / scale
        if not np.any(z[2:]):
            return "boundary"
        if abs(twistor_norm(z)) > 1e-10:
            return "non-null"
        return "null"

    def twistor_to_ray(column):
        z = complex_array(column, (4,))
        if twistor_kind(z) != "null":
            raise ValueError("A finite ray requires a nonzero null twistor with nonzero pi")
        omega, pi = np.split(z / np.max(np.abs(z)), 2)
        matrices = Q_basis @ pi
        targets = np.column_stack([1j * omega, -matrices[0]])
        anchor, velocity = real_solve(matrices[1:].T, targets).T
        return anchor, velocity

    def ray_to_twistor(first, second):
        left, right = event_to_line(first), event_to_line(second)
        difference = left[:2] - right[:2]
        _, singular_values, vh = np.linalg.svd(difference)
        if np.count_nonzero(singular_values > 1e-10) != 1:
            raise ValueError("Expected distinct lightlike-separated events")
        pi = vh[-1].conj()
        return left @ pi

    return ray_to_twistor, twistor_kind, twistor_to_ray


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    These are numerical conversions for the indicated frame and the finite
    Lorentzian chart. Near-dependent columns and events near infinity can
    be ill-conditioned. The matrix displays use `MatrixRepr` for typesetting.
    Use `from_matrix` for the inverse in this frame.

    See [Tim Adamo, *Lectures on twistor theory*, sections 1.4–2.1](https://arxiv.org/html/1712.02196v2)
    for projective incidence and Lorentzian reality, and
    [ADR-176](../../docs/adrs/176-csta-object-and-operator-classification.md)
    for Galaga's signs and spinor conventions.
    """)
    return


if __name__ == "__main__":
    app.run()

from __future__ import annotations

import ast
import subprocess
import sys
from pathlib import Path

import pytest

from galaga.display import emit, render
from galaga.expression import Call as ExpressionCall
from galaga.expression import Symbol
from galaga.names import Name
from galaga.presentation import default_presentation
from galaga.rendering import (
    Accent,
    Call,
    Decorated,
    Delimited,
    Equality,
    Fraction,
    Group,
    Identifier,
    Infix,
    Literal,
    MathClass,
    Postfix,
    Power,
    Prefix,
    Product,
    Subscript,
    Sum,
    SumTerm,
    Text,
    Underset,
    Wrapper,
)


@pytest.mark.parametrize(
    ("node", "ascii", "unicode", "latex"),
    (
        (Identifier(Name("alpha", "α", r"\alpha")), "alpha", "α", r"\alpha"),
        (Literal(2.5), "2.5", "2.5", "2.5"),
        (Text("a_b%"), "a_b%", "a_b%", r"a\_b\%"),
        (
            Group(Infix((Identifier("a"), Identifier("b")), "+")),
            "(a + b)",
            "(a + b)",
            r"\left(a + b\right)",
        ),
        (Sum((SumTerm(Identifier("a")), SumTerm(Identifier("b"), True))), "a - b", "a - b", "a - b"),
        (
            Product((Literal(2), Identifier(Name("e1", "e₁", r"e_{1}")))),
            "2e1",
            "2e₁",
            r"2 e_{1}",
        ),
        (Fraction(Identifier("a"), Identifier("b")), "a / b", "a / b", r"\frac{a}{b}"),
        (Power(Identifier("x"), Literal(2)), "x^2", "x²", r"x^2"),
        (Subscript(Identifier("x"), Literal(2)), "x[2]", "x₂", r"x_{2}"),
        (
            Call("metric_inner_product", (Identifier("a"), Identifier("b"))),
            "metric_inner_product(a, b)",
            "metric_inner_product(a, b)",
            r"\operatorname{metric\_inner\_product}\left(a, b\right)",
        ),
        (Prefix("-", Identifier("x")), "-x", "-x", "-x"),
        (Postfix(Identifier("x"), Name("dag", "†", r"^{\dagger}")), "xdag", "x†", r"x^{\dagger}"),
        (
            Infix((Identifier("a"), Identifier("b")), Name("^", "∧", r"\wedge")),
            "a ^ b",
            "a ∧ b",
            r"a \wedge b",
        ),
        (Accent(Identifier("x"), Name("~", "\u0303", r"\widetilde")), "~x", "x̃", r"\widetilde{x}"),
        (
            MathClass(Underset(Identifier(Name("wedge", "⩓", r"\text{⩓}")), Literal(1)), "binary"),
            "wedge[1]",
            "⩓₁",
            r"\mathbin{\underset{1}{\text{⩓}}}",
        ),
        (
            Wrapper(
                Identifier("x"),
                Name("|", "|", r"\lvert"),
                Name("|", "|", r"\rvert"),
            ),
            "|x|",
            "|x|",
            r"\left\lvert x \right\rvert",
        ),
        (
            Delimited((Literal(1), Literal(2)), opening="[", closing="]"),
            "[1, 2]",
            "[1, 2]",
            r"\left[1, 2\right]",
        ),
        (
            Equality((Identifier("x"), Literal(2))),
            "x = 2",
            "x = 2",
            r"x \quad = \quad 2",
        ),
    ),
)
def test_every_semantic_node_is_consumed_by_all_three_emitters(
    node: object,
    ascii: str,
    unicode: str,
    latex: str,
) -> None:
    assert emit(node, "ascii") == ascii  # type: ignore[arg-type]
    assert emit(node, "unicode") == unicode  # type: ignore[arg-type]
    assert emit(node, "latex") == latex  # type: ignore[arg-type]


def test_sum_term_sign_override_replaces_only_the_emitted_glyph() -> None:
    body = Sum((SumTerm(Identifier("a")), SumTerm(Identifier("b"), negative=True)))
    assert emit(body, "latex") == "a - b"
    assert emit(body, "ascii") == "a - b"
    decorated = Sum(
        (
            SumTerm(Identifier("a")),
            SumTerm(Identifier("b"), negative=True, sign=Decorated(Text("-"), r"\textcolor{red}{", "}")),
        )
    )
    assert emit(decorated, "latex") == r"a \textcolor{red}{-} b"
    # Decoration is renderer-specific; plain text keeps the semantic sign.
    assert emit(decorated, "ascii") == "a - b"


def test_teaching_equality_deduplicates_after_target_specific_rendering() -> None:
    equality = Equality(
        (
            Identifier(Name("x", "same", "x")),
            Identifier(Name("y", "same", "y")),
            Literal(2),
            Literal(2),
        )
    )

    assert emit(equality, "ascii") == "x = y = 2"
    assert emit(equality, "unicode") == "same = 2"
    assert emit(equality, "latex") == r"x \quad = \quad y \quad = \quad 2"


def test_compact_calls_and_fraction_bars_own_their_target_specific_grouping() -> None:
    compact = Call("f", (Identifier("a"), Identifier("b")), scalable=False)
    numerator = Infix((Identifier("a"), Identifier("b")), "+", precedence=20)
    fraction = Fraction(numerator, Literal(3))

    assert emit(compact, "latex") == r"\operatorname{f}(a,\, b)"
    assert emit(fraction, "latex") == r"\frac{a + b}{3}"
    assert emit(fraction, "ascii") == "(a + b) / 3"


@pytest.mark.parametrize("sequence", (False, True), ids=("wrapper", "sequence"))
@pytest.mark.parametrize("target", ("ascii", "unicode", "latex"))
@pytest.mark.parametrize("scalable", (False, True), ids=("compact", "scalable"))
@pytest.mark.parametrize(
    "opening, closing, plain, compact, scaled",
    (
        (Name("(", "(", "("), Name(")", ")", ")"), "(x)", "({x})", r"\left({x}\right)"),
        (
            Name("|", "|", r"\lvert"),
            Name("|", "|", r"\rvert"),
            "|x|",
            r"\lvert{x}\rvert",
            r"\left\lvert {x} \right\rvert",
        ),
        (Name("<", "⟨", r"\langle"), Name("]", "]", "]"), None, r"\langle{x}]", r"\left\langle {x}\right]"),
    ),
)
def test_wrapper_and_sequence_delimiters_share_target_and_sizing_rules(
    sequence, target, scalable, opening, closing, plain, compact, scaled
):
    body = Identifier(Name("x", "x", "{x}"))
    node = (
        Delimited((body,), opening=opening, closing=closing, scalable=scalable)
        if sequence
        else Wrapper(body, opening, closing, scalable=scalable)
    )
    expected = scaled if scalable else compact
    if target != "latex":
        expected = plain if plain is not None else ("<x]" if target == "ascii" else "⟨x]")
    assert emit(node, target) == expected


def test_latex_fractions_are_inline_only_inside_superscripts() -> None:
    fraction = Fraction(Identifier("theta"), Literal(2))

    assert emit(fraction, "latex") == r"\frac{theta}{2}"
    assert emit(Power(Identifier("e"), fraction), "latex") == r"e^{theta/2}"


def test_script_fraction_context_is_inherited_without_changing_later_renders() -> None:
    fraction = Fraction(Identifier("a"), Identifier("b"))
    subscript = Subscript(Identifier("x"), fraction)

    assert emit(subscript, "latex") == r"x_{\frac{a}{b}}"
    assert emit(Power(Identifier("x"), fraction), "latex") == r"x^{a/b}"
    assert emit(Power(Identifier("z"), subscript), "latex") == r"z^{x_{a/b}}"
    assert emit(subscript, "latex") == r"x_{\frac{a}{b}}"


def test_latex_groups_an_inline_fraction_that_is_one_factor_in_an_exponent() -> None:
    fraction = Fraction(Prefix("-", Identifier("theta"), precedence=40), Literal(2))
    exponent = Product((fraction, Identifier("B")))

    assert emit(Power(Identifier("e"), exponent), "latex") == r"e^{\left(-theta/2\right) B}"


@pytest.mark.parametrize(
    ("target", "expected"),
    (
        ("ascii", "x^(a - b) / 2c"),
        ("unicode", "x^((a - b) / 2c)"),
        ("latex", r"x^{\left(\left(a - b\right)/2\right) c}"),
    ),
)
def test_nested_sum_and_product_keep_term_lists_separate_from_rendered_factors(target, expected) -> None:
    summation = Sum((SumTerm(Identifier("a")), SumTerm(Identifier("b"), True)))
    exponent = Product((Fraction(summation, Literal(2)), Identifier("c")))

    assert emit(Power(Identifier("x"), exponent), target) == expected


def test_unicode_preserves_position_for_symbols_without_script_codepoints() -> None:
    star = Identifier(Name("star", "★", r"\text{★}"))
    bulk = Identifier(Name("bulk", "●", r"\text{●}"))

    assert emit(Power(Identifier("a"), star), "unicode") == "a^★"
    assert emit(Subscript(Identifier("a"), star), "unicode") == "a_★"
    assert emit(Subscript(Identifier("a"), bulk), "unicode") == "a_●"


def test_latex_groups_a_scripted_identifier_before_adding_another_subscript() -> None:
    blade = Identifier(Name("e1", "e₁", r"\mathbf{e}_{1}"))
    star = Identifier(Name("star", "★", r"\text{★}"))

    assert emit(Subscript(blade, star), "latex") == r"{\mathbf{e}_{1}}_{\text{★}}"


@pytest.mark.parametrize(
    ("expression", "expected"),
    (
        (
            ExpressionCall(
                "geometric_product",
                (ExpressionCall("add", (Symbol("a"), Symbol("b"))), Symbol("c")),
            ),
            "(a + b)c",
        ),
        (
            ExpressionCall(
                "subtract",
                (Symbol("a"), ExpressionCall("subtract", (Symbol("b"), Symbol("c")))),
            ),
            "a - (b - c)",
        ),
        (
            ExpressionCall(
                "subtract",
                (ExpressionCall("subtract", (Symbol("a"), Symbol("b"))), Symbol("c")),
            ),
            "a - b - c",
        ),
        (
            ExpressionCall(
                "outer_product",
                (Symbol("a"), ExpressionCall("geometric_product", (Symbol("b"), Symbol("c")))),
            ),
            "a ^ (bc)",
        ),
        (
            ExpressionCall("reverse", (ExpressionCall("add", (Symbol("a"), Symbol("b"))),)),
            "~(a + b)",
        ),
    ),
)
def test_golden_ascii_parenthesization_preserves_expression_meaning(
    expression: ExpressionCall,
    expected: str,
) -> None:
    assert render(expression, target="ascii", presentation=default_presentation(1)) == expected


def test_scientific_literals_and_ordinary_text_are_rewritten_only_by_emitters() -> None:
    assert emit(Literal(1.25e20), "ascii") == "1.25e+20"
    assert emit(Literal(1.25e20), "latex") == r"1.25 \times 10^{20}"
    assert emit(Text(r"x_1 & 50%"), "latex") == r"x\_1 \& 50\%"


def test_emitters_have_no_dependency_on_legacy_numeric_or_rendering_modules() -> None:
    package = Path(__file__).parents[2] / "galaga" / "rendering"
    forbidden = {"algebra", "latex_build", "latex_emit", "render"}

    for source_path in (package / "_emit.py", package / "ascii.py", package / "unicode.py", package / "latex.py"):
        tree = ast.parse(source_path.read_text())
        imports: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imports.update(alias.name.rsplit(".", 1)[-1] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imports.add(node.module.rsplit(".", 1)[-1])
        assert imports.isdisjoint(forbidden), source_path.name


@pytest.mark.parametrize(
    "program",
    (
        "from galaga.rendering.tree import Identifier; assert Identifier('x').name.ascii == 'x'",
        "import galaga.rendering; import galaga.facade; import galaga.display",
        "import galaga.facade; import galaga.display; import galaga.rendering",
    ),
)
def test_rendering_facade_and_display_modules_import_in_either_direction(program: str) -> None:
    result = subprocess.run(
        [sys.executable, "-c", program],
        check=False,
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0, result.stderr

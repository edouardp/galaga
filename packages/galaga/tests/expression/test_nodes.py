from __future__ import annotations

import ast
from dataclasses import FrozenInstanceError
from pathlib import Path

import pytest

from galaga.expression import BladeLiteral, Call, Expr, MultivectorLiteral, ScalarLiteral, Symbol
from galaga.names import Name


@pytest.mark.parametrize(
    "node",
    [
        Symbol(Name("x", "𝑥", "x")),
        ScalarLiteral(2),
        BladeLiteral(3, -1),
        MultivectorLiteral((1, 2, 3, 4)),
        Call("add", (Symbol("x"), ScalarLiteral(1))),
        Call("grade", (Symbol("x"),), {"target": 2}),
    ],
)
def test_nodes_have_structural_equality_and_hashing(node: Expr) -> None:
    assert node == node
    assert hash(node) == hash(node)
    assert len({node, node}) == 1


def test_symbol_preserves_all_target_spellings_without_selecting_one() -> None:
    name = Name("alpha", "α", r"\alpha")

    symbol = Symbol(name)

    assert symbol.name is name
    assert symbol.identifier == "alpha"
    assert not hasattr(symbol, "format")
    assert not hasattr(symbol, "target")


def test_symbol_inspection_metadata_is_immutable_and_not_symbolic_identity() -> None:
    definition = Call("add", (ScalarLiteral(1), ScalarLiteral(2)))
    symbol = Symbol("x", snapshot=ScalarLiteral(3), definition=definition)
    plain = Symbol("x")
    assert symbol == plain
    assert hash(symbol) == hash(plain)
    assert repr(symbol) == repr(plain)
    assert symbol.snapshot == ScalarLiteral(3)
    assert symbol.definition is definition
    with pytest.raises(FrozenInstanceError):
        symbol.snapshot = ScalarLiteral(4)


@pytest.mark.parametrize("snapshot", [ScalarLiteral(3), BladeLiteral(2, -1), MultivectorLiteral((1, 2, 3, 4))])
def test_symbol_snapshot_accepts_only_immutable_literal_values(snapshot) -> None:
    assert Symbol("x", snapshot=snapshot).snapshot is snapshot
    with pytest.raises(TypeError, match="snapshot"):
        Symbol("x", snapshot=Call("negate", (ScalarLiteral(1),)))
    with pytest.raises(TypeError, match="definition"):
        Symbol("x", definition="x + 1")


@pytest.mark.parametrize(
    ("factory", "error"),
    [
        (lambda: Symbol(1), TypeError),
        (lambda: ScalarLiteral(True), TypeError),
        (lambda: ScalarLiteral(float("inf")), ValueError),
        (lambda: BladeLiteral("1"), TypeError),
        (lambda: BladeLiteral(-1), ValueError),
        (lambda: BladeLiteral(1, "positive"), TypeError),
        (lambda: BladeLiteral(1, 0), ValueError),
        (lambda: MultivectorLiteral("12"), TypeError),
        (lambda: MultivectorLiteral(()), ValueError),
        (lambda: MultivectorLiteral((1, 2, 3)), ValueError),
        (lambda: Call("missing", (ScalarLiteral(1),)), ValueError),
        (lambda: Call("", (ScalarLiteral(1),)), ValueError),
        (lambda: Call("add", (ScalarLiteral(1),)), ValueError),
        (lambda: Call("add", (object(), ScalarLiteral(1))), TypeError),
        (lambda: Call("grade", (ScalarLiteral(1),)), ValueError),
        (lambda: Call("grade", (ScalarLiteral(1),), {"target": []}), TypeError),
        (lambda: Call("grade", (ScalarLiteral(1),), {"target": 1, "extra": 2}), ValueError),
    ],
)
def test_invalid_nodes_are_rejected(factory: object, error: type[Exception]) -> None:
    with pytest.raises(error):
        factory()  # type: ignore[operator]


def test_call_parameters_are_normalized_and_hashable() -> None:
    call = Call("grades", (Symbol("x"),), {"targets": [3, 1]})

    assert call.parameters == (("targets", (3, 1)),)
    assert hash(call)


def test_node_module_has_no_direct_numeric_or_rendering_import() -> None:
    source_path = Path(__file__).parents[2] / "galaga" / "expression" / "_nodes.py"
    tree = ast.parse(source_path.read_text())
    imports = {
        alias.name for node in ast.walk(tree) if isinstance(node, (ast.Import, ast.ImportFrom)) for alias in node.names
    }

    assert "core" not in imports
    assert "numpy" not in imports
    assert "render" not in imports

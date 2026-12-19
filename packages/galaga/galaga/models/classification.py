"""Immutable results for geometric and operator classification."""

from dataclasses import dataclass, field
from html import escape
from numbers import Integral, Real
from typing import Literal

from ..presentation import DisplayPolicy
from ..rendering._emit import _number

CausalKind = Literal["timelike", "null", "spacelike"]


@dataclass(frozen=True, slots=True)
class ObjectClassification:
    """Geometric interpretation established by a validated runtime model."""

    model: str
    kind: str
    grade: int | None
    representation: str | None
    simple: bool | None
    finite: bool | None
    properties: tuple[tuple[str, object], ...] = ()


@dataclass(frozen=True, slots=True)
class CGAClassification(ObjectClassification):
    """Euclidean conformal classification, including direct flat incidence."""

    flat: bool | None = None
    _display: DisplayPolicy = field(default_factory=DisplayPolicy, kw_only=True, repr=False, compare=False)

    def _repr_markdown_(self) -> str:
        """Render the classification and its properties as a notebook table."""
        rows = (
            ("Grade", self.grade),
            ("Representation", self.representation),
            ("Simple", self.simple),
            ("Finite", self.finite),
            ("Flat", self.flat),
            *((key.replace("_", " ").capitalize(), value) for key, value in self.properties),
        )
        heading = f"**{_markdown_cell(self.model.upper())} classification: {_markdown_cell(self.kind)}**"
        table = ["| Property | Value |", "| --- | --- |"]
        table.extend(
            f"| {_markdown_cell(key)} | {_markdown_cell(_property_text(value, self._display))} |" for key, value in rows
        )
        return heading + "\n\n" + "\n".join(table)


def _property_text(value: object, display: DisplayPolicy) -> str:
    """Apply algebra display rounding recursively without changing stored data."""
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, Integral):
        return _number(int(value), "ascii", display.coefficient_precision)
    if isinstance(value, Real):
        number = float(value)
        if abs(number) < display.zero_tolerance:
            number = 0.0
        return _number(number, "ascii", display.coefficient_precision)
    if isinstance(value, (tuple, list)):
        body = ", ".join(_property_text(item, display) for item in value)
        if isinstance(value, tuple):
            return "(" + body + ("," if len(value) == 1 else "") + ")"
        return "[" + body + "]"
    return "Not determined" if value is None else str(value)


def _markdown_cell(value: object) -> str:
    """Keep classification text literal inside Markdown headings and cells."""
    text = "Not determined" if value is None else str(value)
    text = escape(text, quote=False)
    for character in "\\`*_[]|$":
        text = text.replace(character, "\\" + character)
    return text.replace("\r\n", "\n").replace("\r", "\n").replace("\n", "<br>")


@dataclass(frozen=True, slots=True)
class CSTAClassification:
    """Structure and causal interpretation of a homogeneous CSTA object.

    Carrier and tangent inertias are ``(positive, negative, zero)`` counts.
    ``causal`` describes a carrier for flats, tangents for curves, and radial
    intervals for full signed rounds. Surface tangent metrics are in properties.
    """

    kind: str
    grade: int | None
    representation: str | None
    simple: bool | None
    finite: bool | None

    causal: CausalKind | None = None
    properties: tuple[tuple[str, object], ...] = ()
    model: str = field(default="csta", init=False)


@dataclass(frozen=True, slots=True)
class CSTAOperatorClassification:
    """Overlapping algebraic traits and a verified conformal action.

    ``nilpotency_index=None`` means no vanishing power was found within the
    requested bound. Transformation names describe the normalized twisted
    adjoint action; an arbitrary scalar multiple has the same action, though
    its idempotency and involution traits can differ.
    """

    traits: tuple[str, ...]
    transformation: str | None = None
    nilpotency_index: int | None = None
    properties: tuple[tuple[str, object], ...] = ()


__all__ = [
    "ObjectClassification",
    "CGAClassification",
    "CSTAClassification",
    "CSTAOperatorClassification",
    "CausalKind",
]

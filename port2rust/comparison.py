"""Oriented IEEE binary64 comparisons with explicit evaluation order."""

from dataclasses import dataclass
from math import isfinite
from struct import Struct

from ._validation import fields, flag

_WORD = Struct(">Q")
_REAL = Struct(">d")
_PARAMETERS = {"scaled": ("tolerance",), "absolute_relative": ("atol", "rtol")}


def decode_f64(word):
    if type(word) is not int or not 0 <= word < 1 << 64:
        raise ValueError("Expected an unsigned 64-bit integer")
    return _REAL.unpack(_WORD.pack(word))[0]


def encode_f64(value):
    """Return the binary64 word, preserving signed zero."""
    return _WORD.unpack(_REAL.pack(value))[0]


def _parameter(number):
    if type(number) in (int, float):
        try:
            value = float(number)
            if isfinite(value) and value >= 0:
                return value
        except OverflowError:
            pass
    raise ValueError("Tolerances must be finite and nonnegative")


@dataclass(frozen=True, slots=True, init=False)
class Rule:
    """A validated tolerance rule that can be reused for a stream of values."""

    kind: str
    parameters: tuple[float, ...]

    def __init__(self, kind=None, **parameters):
        if not isinstance(kind, str) or kind not in _PARAMETERS:
            raise ValueError("Unknown comparison rule")
        keys = _PARAMETERS[kind]
        fields(parameters, keys)
        object.__setattr__(self, "kind", kind)
        object.__setattr__(self, "parameters", tuple(_parameter(parameters[k]) for k in keys))

    def bound(self, reference):
        if self.kind == "scaled":
            return self.parameters[0] * (1.0 + abs(reference))
        absolute, relative = self.parameters
        return absolute + relative * abs(reference)


@dataclass(frozen=True, slots=True)
class Comparison:
    status: str
    error: float

    @property
    def passed(self):
        return self.status == "match"


def compare_f64(
    reference_bits: int, candidate_bits: int, *, rule: Rule, exact_zero: bool
) -> Comparison:
    """Compare two bit patterns. The first is the reference for both bounds."""
    if not isinstance(rule, Rule):
        raise ValueError("Expected a Rule")
    flag(exact_zero)
    reference = decode_f64(reference_bits)
    candidate = decode_f64(candidate_bits)
    error = abs(candidate - reference)
    if not isfinite(reference) or not isfinite(candidate):
        return Comparison("nonfinite_input", error)
    if not isfinite(error):
        return Comparison("error_overflow", error)
    if exact_zero and (reference == 0.0 or candidate == 0.0):
        status = "match" if reference_bits == candidate_bits else "zero_mismatch"
    else:
        status = "match" if error <= rule.bound(reference) else "outside_tolerance"
    return Comparison(status, error)

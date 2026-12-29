"""Validation shared by the record-based interfaces."""

from collections.abc import Mapping


def text(value):
    if not isinstance(value, str) or not value.strip() or not value.isprintable():
        raise ValueError("Expected nonempty printable text")
    return value


def sequence(items):
    if not isinstance(items, (list, tuple)):
        raise ValueError("Expected an array")
    return items


def names(items, *, unique=True):
    result = [text(item) for item in sequence(items)]
    if unique and len(set(result)) != len(result):
        raise ValueError("Duplicate identifier")
    return result


def fields(row, required, optional=()):
    if not isinstance(row, Mapping) or not set(required) <= row.keys() <= set(required).union(optional):
        raise ValueError("Expected fields: " + ", ".join(sorted(required)))
    return row


def flag(value):
    if type(value) is not bool:
        raise ValueError("Expected an explicit boolean")
    return value

"""Aggregate evidence once per original path, independent of target count."""

from pathlib import PureWindowsPath

from ._validation import fields, sequence, text


def _path(value):
    path = text(value)
    if (
        PureWindowsPath(path).drive
        or "\\" in path
        or any(p in {"", ".", ".."} for p in path.split("/"))
    ):
        raise ValueError("Expected a normalized package-relative path")
    return path


def summarize(units, mappings):
    """Return file and line counts, with unknown line totals represented by None."""
    originals = {}
    total = 0
    weighted = True
    for unit in sequence(units):
        fields(unit, ("path", "content"), ("lines",))
        path = _path(unit["path"])
        if path in originals:
            raise ValueError("Duplicate original path")
        weight = unit.get("lines", 0)
        if type(weight) is not int or weight < 0:
            raise ValueError("Invalid line count")
        weighted &= "lines" in unit
        total += weight
        originals[path] = (text(unit["content"]), weight)
    if not originals:
        raise ValueError("Empty inventory")

    checks = dict.fromkeys(("none", "subset", "mapped", "unit"), 0)
    files = dict(total=len(originals), mapped=0, unit_checked=0)
    lines = dict(total=total, mapped=0, unit_checked=0)
    seen = set()
    for row in sequence(mappings):
        fields(row, ("path", "content", "rust", "extent", "checked"))
        path = _path(row["path"])
        if path not in originals or path in seen:
            raise ValueError("Unknown or repeated original path")
        seen.add(path)
        content, weight = originals[path]
        if row["content"] != content:
            raise ValueError("Source identity changed")
        targets = sequence(row["rust"])
        if not targets or len({_path(p) for p in targets}) != len(targets):
            raise ValueError("Expected distinct Rust target paths")
        extent, scope = text(row["extent"]), text(row["checked"])
        if extent not in ("partial", "complete", "unspecified") or scope not in checks:
            raise ValueError("Unknown extent or check scope")
        if scope == "unit" and extent != "complete":
            raise ValueError("Whole-unit checks require complete implementation")
        checks[scope] += 1
        files["mapped"] += 1
        lines["mapped"] += weight
        if scope == "unit":
            files["unit_checked"] += 1
            lines["unit_checked"] += weight
    return dict(files=files, lines=lines if weighted and total else None, checks=checks)

"""Aggregate evidence once per original path, independent of target count."""

from ._validation import fields, relative_path, sequence, text


def tally(rows):
    """Count already grouped units and their weights by a project-defined bucket."""
    counts = {}
    for key, weight in rows:
        if type(weight) is not int or weight < 0:
            raise ValueError("Invalid line count")
        files, lines = counts.get(key, (0, 0))
        counts[key] = files + 1, lines + weight
    return counts


def summarize(units, mappings):
    """Return file and line counts, with unknown line totals represented by None."""
    originals = {}
    weighted = True
    for unit in sequence(units):
        fields(unit, ("path", "content"), ("lines",))
        path = relative_path(unit["path"])
        if path in originals:
            raise ValueError("Duplicate original path")
        weight = unit.get("lines", 0)
        weighted &= "lines" in unit
        originals[path] = (text(unit["content"]), weight)
    if not originals:
        raise ValueError("Empty inventory")

    checks = dict.fromkeys(("none", "subset", "mapped", "unit"), 0)
    seen = {}
    for row in sequence(mappings):
        fields(row, ("path", "content", "rust", "extent", "checked"))
        path = relative_path(row["path"])
        if path not in originals or path in seen:
            raise ValueError("Unknown or repeated original path")
        content, _ = originals[path]
        if row["content"] != content:
            raise ValueError("Source identity changed")
        targets = sequence(row["rust"])
        if not targets or len({relative_path(p) for p in targets}) != len(targets):
            raise ValueError("Expected distinct Rust target paths")
        extent, scope = text(row["extent"]), text(row["checked"])
        if extent not in ("partial", "complete", "unspecified") or scope not in checks:
            raise ValueError("Unknown extent or check scope")
        if scope == "unit" and extent != "complete":
            raise ValueError("Whole-unit checks require complete implementation")
        seen[path] = scope

    totals = tally((seen.get(path), weight) for path, (_, weight) in originals.items())
    for scope in checks:
        checks[scope] = totals.get(scope, (0, 0))[0]

    def measure(index):
        total = sum(pair[index] for pair in totals.values())
        return dict(total=total, mapped=total - totals.get(None, (0, 0))[index],
                    unit_checked=totals.get("unit", (0, 0))[index])

    lines = measure(1) if weighted else None
    return dict(files=measure(0), lines=lines if lines and lines["total"] else None, checks=checks)

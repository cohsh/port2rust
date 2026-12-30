"""Check explicit declaration bindings after language-specific resolution."""

from ._validation import count, fields, names, sequence, text


def _declaration(row, optional=()):
    fields(row, ("id", "category", "spelling"), optional)
    return text(row["id"]), text(row["category"]), text(row["spelling"])


def check_bindings(originals, bindings, *, approved):
    """Return one finding per original. Pass only prefiltered exception IDs."""
    permitted = set(names(approved))
    declarations = {}
    for row in sequence(originals):
        key, category, spelling = _declaration(row)
        if key in declarations:
            raise ValueError("Duplicate declaration ID")
        declarations[key] = (category, spelling)

    findings = {}
    for row in sequence(bindings):
        key, category, spelling = _declaration(row, ("exception",))
        if key not in declarations:
            raise ValueError("Unknown declaration ID")
        if "exception" in row and text(row["exception"]) not in permitted:
            raise ValueError("Unapproved exception")
        original_category, original_name = declarations[key]
        if key in findings:
            result = "ambiguous"
        elif category != original_category:
            result = "category_mismatch"
        elif spelling == original_name:
            result = "match"
        elif "exception" in row:
            result = "exception"
        else:
            result = "renamed"
        findings[key] = result
    return [findings.get(key, "missing") for key in declarations]


def _arities(records, *, sites):
    required = ("id", "arity", "declaration") if sites else ("id", "arity")
    seen = set()
    for row in sequence(records):
        fields(row, required)
        key = text(row["id"])
        if key in seen:
            raise ValueError("Duplicate call site ID" if sites else "Duplicate declaration ID")
        seen.add(key)
        yield key, count(row["arity"], "argument"), row


def check_call_arity(declarations, calls):
    """Check resolved calls to fixed-arity procedures in the supplied order."""
    expected = {key: size for key, size, _ in _arities(declarations, sites=False)}
    mismatches = []
    for site, actual, row in _arities(calls, sites=True):
        target = text(row["declaration"])
        if target not in expected:
            raise ValueError(f"Unknown declaration ID at {site}: {target}")
        if actual != expected[target]:
            mismatches.append(dict(id=site, declaration=target, expected=expected[target], actual=actual))
    if not calls:
        raise ValueError("No calls to check")
    return dict(checked=len(calls), mismatches=mismatches)

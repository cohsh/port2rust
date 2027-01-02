"""Read one JSON request and emit a single JSON result."""

import argparse
import json
import math
from pathlib import Path
import re
import sys

from . import (Rule, assess, check_bindings, check_call_arity, compare_f64, compare_runs,
               evaluate, pending, plan, select_cases, summarize, summarize_cases)
from ._validation import fields, text
from .comparison import decode_f64, encode_f64


def _word(value):
    if not re.fullmatch("[0-9a-f]{16}", text(value)):
        raise ValueError("Expected a 16-digit lowercase hexadecimal word")
    return int(value, 16)


def _unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Duplicate JSON key")
    return obj


def _compare(data):
    fields(data, ("reference", "candidate", "rule", "exact_zero"))
    raw = data["rule"]
    fields(raw, ("kind",), ("tolerance", "atol", "rtol"))
    rule = Rule(raw["kind"], **{k: decode_f64(_word(v)) for k, v in raw.items() if k != "kind"})
    result = compare_f64(
        _word(data["reference"]), _word(data["candidate"]), rule=rule, exact_zero=data["exact_zero"]
    )
    output = {"status": result.status, "error": None}
    if math.isfinite(result.error):
        output["error"] = f"{encode_f64(result.error):016x}"
    else:
        output["error_class"] = "nan" if math.isnan(result.error) else "infinity"
    return output, result.passed


def dispatch(command, data):
    if command == "compare":
        return _compare(data)
    if command == "compare-runs":
        result = compare_runs(**fields(data, ("base", "current")))
        return result, result["ready"]
    if command == "inventory":
        return summarize(**fields(data, ("units", "mappings"))), True
    if command == "bindings":
        findings = check_bindings(**fields(data, ("originals", "bindings", "approved")))
        return findings, all(item in ("match", "exception") for item in findings)
    if command == "arity":
        result = check_call_arity(**fields(data, ("declarations", "calls")))
        return result, not result["mismatches"]
    if command in ("assess", "pending"):
        check = assess if command == "assess" else pending
        fields(data, ("project", "evidence"), ("triage",) if command == "pending" else ())
        if "triage" in data and data["triage"] is None:
            raise ValueError("Omit unused triage records")
        result = check(**data)
        return result, result["ready"]
    if command == "plan":
        return plan(**fields(data, ("project",), ("changed",))), True
    if command == "summarize-cases":
        result = summarize_cases(**fields(data, ("cases", "configurations", "runs"),
                                          ("reference_kind", "focused")))
        return result, result["passed"]
    if command == "select-cases":
        fields(data, ("required",), ("only", "retry", "interrupted"))
        if any(value is None for value in data.values()):
            raise ValueError("Omit unused case selectors")
        return select_cases(**data), True
    if command == "workflow":
        result = evaluate(data)
        return result, result["eligible"]
    raise ValueError("Unknown command")


def main(argv=None):
    parser = argparse.ArgumentParser(prog="port2rust", description=__doc__)
    parser.add_argument("command", choices=("arity", "assess", "compare", "compare-runs", "inventory",
                                            "bindings", "pending", "plan", "select-cases", "summarize-cases", "workflow"))
    parser.add_argument("request", nargs="?", default="-", help="JSON file, or - for standard input")
    options = parser.parse_args(argv)
    try:
        raw = (
            sys.stdin.read()
            if options.request == "-"
            else Path(options.request).read_text(encoding="utf-8")
        )
        result, passed = dispatch(options.command, json.loads(raw, object_pairs_hook=_unique))
        print(json.dumps(result, allow_nan=False))
        return 0 if passed else 1
    except OSError:
        parser.error("Cannot read the request or write the result")
    except ValueError as exc:
        parser.error(str(exc))

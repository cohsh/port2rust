"""Verification tools for maintaining Rust ports."""

from .bindings import check_bindings
from .comparison import Comparison, Rule, compare_f64, decode_f64, encode_f64
from .evidence import assess, pending
from .inventory import summarize, tally
from .planning import plan
from .regeneration import advance, connect_ready, regenerate
from .runs import compare_runs, reference_reuse
from .workflow import case_coverage, evaluate

__version__ = "0.2.0"
CONTRACT_VERSION = 1

__all__ = [
    "case_coverage", "connect_ready", "decode_f64", "encode_f64", "tally",
    "Comparison", "Rule", "advance", "assess", "check_bindings", "compare_f64",
    "compare_runs", "evaluate", "pending", "plan", "reference_reuse", "regenerate", "summarize",
]

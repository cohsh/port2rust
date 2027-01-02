"""Verification tools for maintaining Rust ports."""

from .bindings import check_bindings, check_call_arity
from .comparison import Comparison, Rule, compare_f64, decode_f64, encode_f64
from .evidence import assess, pending
from .inventory import summarize, tally
from .planning import plan
from .regeneration import advance, connect_ready, regenerate, run_cases
from .runs import compare_runs, reference_reuse
from .workflow import case_coverage, evaluate, execution_coverage, select_cases, select_targets, summarize_cases

__version__ = "0.3.7"
CONTRACT_VERSION = 1

__all__ = [
    "case_coverage", "connect_ready", "decode_f64", "encode_f64", "execution_coverage", "tally",
    "Comparison", "Rule", "advance", "assess", "check_bindings", "check_call_arity", "compare_f64",
    "compare_runs", "evaluate", "pending", "plan", "reference_reuse", "regenerate", "run_cases", "select_cases",
    "select_targets", "summarize", "summarize_cases",
]

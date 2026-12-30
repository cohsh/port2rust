"""Combine synthetic hit sets from independent comparisons."""

import unittest

from port2rust import execution_coverage


class ExecutionCoverageTests(unittest.TestCase):
    def test_distinct_items_across_overlapping_cases(self):
        items = [1, "1", ("edge", 5, 0), ("edge", 5, 1), "fold"]
        cases = [("first", True, iter([1, 1, "1", ("edge", 5, 0)])),
                 (("second", 2), True, [1, ("edge", 5, 1), "fold"])]
        self.assertEqual(execution_coverage(iter(items), iter(cases)),
                         dict(complete=True, covered=set(items), unreached=set(),
                              failed_only=set(), failed=set(), unexpected=set()))

    def test_diagnose_missing_failed_and_foreign_items(self):
        cases = [("a", True, [3, 9]), ("b", False, [3, 5, 11]), ("c", False, [])]
        result = execution_coverage([3, 4, 5], cases)
        self.assertEqual(result, dict(complete=False, covered={3}, unreached={4},
                                      failed_only={5}, failed={"b", "c"}, unexpected={9, 11}))
        self.assertEqual(execution_coverage([3, 4, 5], reversed(cases)), result)

    def test_failure_blocks_even_if_every_item_also_passed(self):
        for hits in ([], [2]):
            result = execution_coverage([2], [("ok", True, [2]), ("failed", False, hits)])
            self.assertFalse(result["complete"])
            self.assertEqual(result["failed"], {"failed"})
            self.assertEqual(result["covered"], {2})
            self.assertFalse(result["failed_only"])

    def test_empty_or_inexact_evidence_is_incomplete(self):
        for items, cases in [([], []), ([], [("a", True, [])]), ([1], []),
                             ([1], [("b", True, [])]), ([1], [("c", True, [1, 2])])]:
            with self.subTest(items=items, cases=cases):
                self.assertFalse(execution_coverage(items, cases)["complete"])

    def test_reject_ambiguous_records(self):
        for items, cases in [
            ([1, 1], []), ([1], [("a", True, [1]), ("a", False, [])]),
            ([1], [("a", 1, [1])]), ([1], [("a", True)]),
            ("id", []), ([1], [("a", True, "id")]), ([1], [("a", True, None)]),
        ]:
            with self.subTest(items=items, cases=cases), self.assertRaises(ValueError):
                execution_coverage(items, cases)
        for key in (True, None, 1.0, "", " ", (), ("edge", False), ["item"]):
            with self.subTest(key=key):
                with self.assertRaises(ValueError):
                    execution_coverage([key], [])
                with self.assertRaises(ValueError):
                    execution_coverage([1], [(key, True, [1])])
                with self.assertRaises(ValueError):
                    execution_coverage([1], [("a", True, [key])])

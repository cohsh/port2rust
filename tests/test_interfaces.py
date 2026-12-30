"""Contracts for project-owned scheduling, report readers and status tables."""

import unittest

from port2rust import case_coverage, connect_ready, decode_f64, encode_f64, tally


class AdapterTests(unittest.TestCase):
    def test_ordered_connections(self):
        calls = []
        order = [("a", "v2"), ("b", "v1"), ("a", "v1")]
        results = connect_ready({"a": ["v1", "v2"], "b": ["v1"]}, order,
                                lambda name, key: calls.append((name, key)),
                                lambda name: calls.append(name))
        self.assertEqual(calls, [order[0], order[1], "b", order[2], "a"])
        self.assertEqual(list(results), ["a", "b"])
        with self.assertRaises(ValueError):
            connect_ready({"a": ["same"]}, [("a", "same")] * 2, None, None)

    def test_matrix_and_tally(self):
        cases = [(None, "debug"), ("other", "release")]
        self.assertTrue(case_coverage(cases, reversed(cases))["complete"])
        self.assertFalse(case_coverage(cases, cases[:1] * 2)["complete"])
        self.assertFalse(case_coverage([], [])["complete"])
        self.assertFalse(case_coverage({"a": 0}, [])["complete"])
        self.assertEqual(tally([(("a", 1), 2), (("a", 1), 3)]), {("a", 1): (2, 5)})
        with self.assertRaises(ValueError):
            tally([("a", -1)])

    def test_binary64_helpers(self):
        for bits in (0, 1, 1 << 63, 0x7FF0000000000000):
            self.assertEqual(encode_f64(decode_f64(bits)), bits)

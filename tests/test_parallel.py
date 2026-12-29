"""Run only in an environment suitable for concurrent tests."""

import unittest

from port2rust import advance, regenerate
from test_regeneration import Adapter


class ConcurrentTests(unittest.TestCase):
    def test_parallel_evidence_matches_serial(self):
        adapter = Adapter()
        project = adapter.snapshot()
        serial = advance(project, {}, adapter)
        adapter.calls.clear()
        parallel = advance(project, {}, adapter, workers=3)
        self.assertEqual(parallel, serial)
        self.assertEqual(adapter.calls[-1], ("step", "verify"))
        self.assertEqual(regenerate(project, adapter, workers=2), {"field": {
            "generation": serial["evidence"]["field"]["generation"]
        }})

    def test_frontend_exception_prevents_connection(self):
        adapter = Adapter()

        def broken(name, product):
            if product["request"] == "vector":
                raise RuntimeError("broken variant")
            return b"ok"

        adapter.translate = broken
        with self.assertRaisesRegex(RuntimeError, "broken variant"):
            advance(adapter.snapshot(), {}, adapter, workers=2)
        self.assertFalse(adapter.calls)

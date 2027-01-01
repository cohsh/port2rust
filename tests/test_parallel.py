"""Run only in an environment suitable for concurrent tests."""

from threading import Event, get_ident
import unittest

from port2rust import advance, regenerate, run_cases
from test_regeneration import Adapter


class ConcurrentTests(unittest.TestCase):
    def test_fast_case_is_saved_while_first_case_waits(self):
        saved = []
        ready = Event()
        caller = get_ident()

        def run(name):
            if name == "slow":
                self.assertTrue(ready.wait(10))
            return {"name": name}

        def checkpoint(index, value):
            self.assertEqual(get_ident(), caller)
            saved.append((index, value.pop("name")))
            ready.set()

        cases = run_cases(iter(["slow", "fast"]), run, workers=2, checkpoint=checkpoint)
        self.assertEqual(saved, [(1, "fast"), (0, "slow")])
        self.assertEqual(cases, [{"name": "slow"}, {"name": "fast"}])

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

    def test_connector_can_release_an_unrelated_frontend(self):
        from hashlib import sha256

        adapter = Adapter()
        io = adapter.project["groups"][2]
        io["generation"] = dict(toolchain="other", rules=["join"], products=[
            dict(source="io.c", request="io", variant="normal", output="src/io.rs")
        ])
        io["outputs"] = {"src/io.rs": sha256(b"io").hexdigest()}
        connected = Event()
        translate, connect = adapter.translate, adapter.connect

        def frontend(name, product):
            if name == "io":
                # A bounded observation makes a scheduling regression fail instead of hanging.
                self.assertTrue(connected.wait(10))
                return b"io"
            return translate(name, product)

        def connector(name, recipe, raw):
            if name == "io":
                return {"src/io.rs": raw["io"]}
            self.assertEqual(list(raw), ["scalar", "vector"])
            connected.set()
            return connect(name, recipe, raw)

        adapter.translate, adapter.connect = frontend, connector
        records = regenerate(adapter.snapshot(), adapter, workers=3)
        self.assertEqual(list(records), ["field", "io"])

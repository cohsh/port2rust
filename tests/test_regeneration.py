"""Synthetic frontend records and a connector operating entirely in memory."""

from copy import deepcopy
from hashlib import sha256
import unittest

from port2rust import advance, assess, regenerate
from test_evidence import passing_run
from test_planning import example


class Adapter:
    def __init__(self):
        self.project = example()
        self.files = {"src/field.rs": b"plain\nvector-enabled\n", "src/limits.rs": b"constant\n"}
        self.project["groups"][1]["outputs"] = {
            path: sha256(value).hexdigest() for path, value in self.files.items()
        }
        self.calls = []

    def snapshot(self):
        return deepcopy(self.project)

    def translate(self, name, product):
        self.calls.append((name, product["request"]))
        return product["variant"].encode() + b"\n"

    def verify(self, name, group, *, reuse_observation):
        self.calls.append((name, "recompare" if reuse_observation else "verify"))
        return passing_run(group)

    def connect(self, name, recipe, raw):
        self.calls.append((name, recipe["rules"][-1][0]))
        return {**self.files, "src/field.rs": b"".join(raw.values())}


class RegenerationTests(unittest.TestCase):
    def setUp(self):
        self.adapter = Adapter()
        self.project = self.adapter.snapshot()

    def run_group(self):
        evidence = regenerate(self.project, self.adapter, changed={"sources": ["limits.h"]})
        self.assertEqual(list(evidence), ["field"])
        return assess(self.project, evidence)["groups"]["field"]

    def test_order_and_coverage(self):
        result = self.run_group()
        self.assertEqual(result["reproduction"], "match")
        self.assertEqual(self.adapter.calls, [("field", key) for key in ("scalar", "vector", "join")])
        self.assertEqual(result["cases"]["missing"], ["scalar", "vector"])
        self.assertFalse(result["eligible"])
        self.assertEqual(regenerate(self.project, None, changed={"sources": ["step.f90"]}), {})

    def test_difference_is_not_a_write(self):
        self.adapter.files["src/limits.rs"] = b"constant\r\n"
        result = self.run_group()
        self.assertEqual(result["reproduction"], "different")
        self.assertEqual(result["products"]["different"], ["src/limits.rs"])
        self.assertEqual(self.project, self.adapter.snapshot())

    def test_wrong_product_set(self):
        self.adapter.files["src/extra.rs"] = self.adapter.files.pop("src/limits.rs")
        result = self.run_group()
        self.assertEqual(result["reproduction"], "incomplete")
        self.assertEqual(result["products"]["missing"], ["src/limits.rs"])
        self.assertEqual(result["products"]["unexpected"], ["src/extra.rs"])

    def test_failed_stage_stops_collection(self):
        self.adapter.translate = lambda *args: None
        with self.assertRaisesRegex(ValueError, "field/scalar"):
            self.run_group()
        self.assertFalse(self.adapter.calls)

    def test_changed_before_or_during_generation(self):
        self.adapter.project["rules"]["join"] = "changed"
        with self.assertRaisesRegex(ValueError, "Project changed"):
            self.run_group()
        self.assertFalse(self.adapter.calls)
        self.project = self.adapter.snapshot()

        def changed(name, recipe, raw):
            self.adapter.project["sources"]["limits.h"] = "changed"
            return self.adapter.files

        self.adapter.connect = changed
        with self.assertRaisesRegex(ValueError, "Project changed"):
            self.run_group()

    def test_invalid_connector_outputs(self):
        for path, value in (("../bad.rs", b""), ("src/f.rs", "text")):
            self.adapter.files[path] = value
            with self.subTest(path=path), self.assertRaises(ValueError):
                self.run_group()
            del self.adapter.files[path]

    def test_incremental_run(self):
        result = advance(self.project, {}, self.adapter)
        records = result["evidence"]
        self.assertTrue(result["report"]["ready"])
        self.assertEqual(result["report"], assess(self.project, records))
        self.assertEqual(result["executed"], dict(field=["generate", "verify"],
                                                  step=["verify"], io=["verify"]))
        self.adapter.calls.clear()
        repeat = advance(self.project, records, self.adapter)
        self.assertEqual(repeat["executed"], {})
        self.assertFalse(self.adapter.calls)
        old = deepcopy(records)
        self.adapter.project["groups"][1]["policy"] = "new"
        again = advance(self.adapter.snapshot(), records, self.adapter)
        self.assertEqual(self.adapter.calls, [("field", "recompare")])
        self.assertTrue(again["report"]["ready"])
        self.assertEqual(records, old)
        self.adapter.project["rules"]["lower"] = "new"
        rerun = advance(self.adapter.snapshot(), again["evidence"], self.adapter)
        self.assertEqual(rerun["executed"], dict(field=["generate", "verify"], step=["verify"]))
        self.assertTrue(rerun["report"]["ready"])

    def test_failure_blocks_only_affected_path(self):
        self.adapter.files["src/limits.rs"] = b"different"
        attempt = advance(self.project, {}, self.adapter)
        self.assertEqual(attempt["executed"], dict(field=["generate"], io=["verify"]))
        self.assertFalse(attempt["report"]["ready"])
        self.assertEqual(attempt["report"]["groups"]["step"]["blocked_by"], ["field"])
        self.assertFalse(advance(self.project, attempt["evidence"], self.adapter)["executed"])

    def test_stale_verdict_is_never_relabeled(self):
        result = advance(self.project, {}, self.adapter)
        records = result["evidence"]
        self.adapter.project["groups"][1]["policy"] = "new"
        self.adapter.verify = lambda *args, **kwargs: records["field"]["verification"]
        report = advance(self.adapter.snapshot(), records, self.adapter)["report"]
        self.assertFalse(report["ready"])
        self.assertEqual(report["groups"]["field"]["stale"], ["verdict"])

    def test_missing_stage_and_current_failure(self):
        records = advance(self.project, {}, self.adapter)["evidence"]
        del records["field"]["generation"]
        records["io"]["verification"]["declarations"] = "fail"
        fresh = advance(self.project, records, self.adapter)
        self.assertEqual(fresh["executed"], dict(field=["generate"]))
        self.assertFalse(fresh["report"]["ready"])
        self.assertTrue(fresh["report"]["groups"]["step"]["ready"])

    def test_changed_during_verification(self):
        def change(name, group, **kwargs):
            self.adapter.project["groups"][0]["configuration"] = "changed"
            return passing_run(group)

        self.adapter.verify = change
        with self.assertRaisesRegex(ValueError, "Project changed"):
            advance(self.project, {}, self.adapter)

    def test_worker_validation(self):
        for value in (0, -1, True, 1.5):
            with self.subTest(value=value), self.assertRaises(ValueError):
                advance(self.project, {}, self.adapter, workers=value)
        self.assertFalse(self.adapter.calls)

    def test_adapter_can_reuse_a_scratch_record(self):
        scratch = {}

        def verify(name, group, **kwargs):
            scratch.update(passing_run(group))
            return scratch

        self.adapter.verify = verify
        result = advance(self.project, {}, self.adapter)
        previous = result["evidence"]
        repeated = advance(self.project, previous, self.adapter)
        scratch.clear()
        self.assertEqual(result["report"], assess(self.project, previous))
        previous["io"]["verification"]["observed"].clear()
        self.assertEqual(repeated["report"], assess(self.project, repeated["evidence"]))
        self.assertTrue(repeated["report"]["ready"])

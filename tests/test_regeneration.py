"""Synthetic frontend records and a connector operating entirely in memory."""

from copy import deepcopy
from hashlib import sha256
import unittest

from port2rust import assess, regenerate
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

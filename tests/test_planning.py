"""A two-variant generator, a handwritten caller and an unrelated file."""

from copy import deepcopy
import json
from pathlib import Path
import unittest

from port2rust import plan


def example():
    path = Path(__file__).resolve().parents[1] / "examples" / "plan.json"
    return json.loads(path.read_bytes())["project"]


class PlanTests(unittest.TestCase):
    def setUp(self):
        self.project = example()
        self.step, self.field, self.io = self.project["groups"]
        self.recipe = self.field["generation"]

    def test_connected_selection(self):
        original = deepcopy(self.project)
        full = plan(self.project)
        self.assertEqual(full["waves"], [["field", "io"], ["step"]])
        field = full["groups"]["field"]
        self.assertEqual(field["requests"], ["scalar", "vector"])
        self.assertEqual(len(field["outputs"]), 2)
        self.assertIsNone(full["groups"]["step"]["keys"]["generation"])
        for change in (dict(rules=["lower"]), dict(sources=["limits.h"]), dict(outputs=["src/field.rs"])):
            partial = plan(self.project, changed=change)
            self.assertEqual(partial["waves"], [["field"], ["step"]])
            self.assertEqual(partial["groups"]["field"], field)
        self.assertEqual(self.project, original)
        self.project["groups"].reverse()
        self.assertEqual(plan(self.project), full)

    def test_transitive_and_shared(self):
        self.io["depends"] = ["step"]
        result = plan(self.project, changed={"rules": ["join"]})
        self.assertEqual(result["waves"], [["field"], ["step"], ["io"]])
        self.io["depends"] = []
        self.io["inputs"].append("limits.h")
        self.assertEqual(plan(self.project, changed={"sources": ["limits.h"]}), plan(self.project))

    def test_revision_boundaries(self):
        def keys():
            return {k: v["keys"] for k, v in plan(self.project)["groups"].items()}

        old = keys()
        self.field["policy"] = "revised"
        new = keys()
        self.assertEqual(old["field"]["observation"], new["field"]["observation"])
        self.assertNotEqual(old["field"]["verdict"], new["field"]["verdict"])
        self.assertEqual(old["step"], new["step"])
        for target, field in ((self.project["sources"], "limits.h"), (self.project["rules"], "join"),
                              (self.field["outputs"], "src/field.rs"), (self.recipe, "toolchain"),
                              (self.recipe["products"][0], "variant")):
            old = keys()
            target[field] += "x"
            new = keys()
            self.assertNotEqual(old["field"]["generation"], new["field"]["generation"])
            self.assertNotEqual(old["step"]["observation"], new["step"]["observation"])
            self.assertEqual(old["io"], new["io"])
        self.recipe["products"].reverse()
        self.assertNotEqual(new["field"], keys()["field"])

    def test_reject_inconsistent_manifest(self):
        first, second, header = self.recipe["products"]
        for row, field, value in (
            (self.project, "groups", []), (self.step, "id", "field"),
            (self.field, "depends", ["step"]), (self.step, "depends", ["missing"]),
            (self.io, "outputs", {"src/step.rs": "v"}), (self.io, "outputs", {"../io.rs": "v"}),
            (self.step, "inputs", ["unknown"]), (self.step, "required", []),
            (self.recipe, "rules", ["absent"]), (self.recipe, "products", [first]),
            (second, "request", "scalar"), (second, "variant", "plain"),
            (header, "variant", "unpaired"), (header, "output", "src/field.rs"),
        ):
            with self.subTest(field=field, value=value):
                saved = dict(row)
                row[field] = value
                with self.assertRaises(ValueError):
                    plan(self.project, changed={"outputs": ["src/io.rs"]})
                row.clear()
                row.update(saved)

    def test_unknown_selection(self):
        for change in ({}, {"outputs": []}, {"rules": ["join", "unknown"]}, {"typo": []}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                plan(self.project, changed=change)

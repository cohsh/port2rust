"""A two-variant generator, a handwritten caller and an unrelated file."""

from copy import deepcopy
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from port2rust import plan, planning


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

    def test_paths_select_both_roles_and_their_dependents(self):
        self.project["sources"]["src/field.rs"] = "independent-source"
        self.io["inputs"].append("src/field.rs")
        original = deepcopy(self.project)
        typed = plan(self.project, changed={"sources": ["src/field.rs"]})
        self.assertEqual(typed["waves"], [["io"]])
        output = plan(self.project, changed={"outputs": ["src/field.rs"]})
        self.assertEqual(output["waves"], [["field"], ["step"]])
        self.assertEqual(plan(self.project, changed={"paths": ["src/field.rs"]}), plan(self.project))
        self.assertEqual(self.project, original)

    def test_paths_combine_with_typed_changes_and_reject_unknowns(self):
        self.assertEqual(plan(self.project, changed={"paths": ["limits.h", "src/step.rs"]}),
                         plan(self.project, changed={"rules": ["lower"]}))
        self.assertEqual(plan(self.project, changed={"paths": ["io.c"], "rules": ["join"]}),
                         plan(self.project))
        for paths in (["field.c", "unknown.f90"], ["join"], ["io.c", "io.c"], ["../io.c"]):
            with self.subTest(paths=paths), self.assertRaises(ValueError):
                plan(self.project, changed={"paths": paths})

    def test_unknown_selection(self):
        for change in ({}, {"outputs": []}, {"rules": ["join", "unknown"]}, {"typo": []}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                plan(self.project, changed=change)

    def test_distinct_owners_cannot_share_a_file_and_directory(self):
        self.io["outputs"] = {"src/field.rs/io.rs": "v"}
        with self.assertRaisesRegex(ValueError, "directory"):
            plan(self.project)

    def test_one_frontend_request_per_source_and_variant(self):
        products = self.recipe["products"]
        products.append(dict(products[0], output="src/copy.rs", request="copy"))
        self.field["outputs"]["src/copy.rs"] = "v"
        with self.assertRaisesRegex(ValueError, "variant"):
            plan(self.project)

    def test_sparse_keys_include_only_affected_groups_and_ancestors(self):
        full = plan(self.project)
        with patch.object(planning, "_keys", wraps=planning._keys) as keys:
            partial = plan(self.project, changed={"sources": ["step.f90"]})
        self.assertEqual([call.args[0] for call in keys.call_args_list], ["field", "step"])
        self.assertEqual(partial["waves"], [["step"]])
        self.assertEqual(partial["groups"], {"step": full["groups"]["step"]})

    def test_shared_prerequisite_does_not_select_siblings(self):
        self.io["depends"] = ["field"]
        self.assertEqual(plan(self.project, changed={"outputs": ["src/step.rs"]})["waves"], [["step"]])

    def test_selected_waves_follow_only_selected_dependencies(self):
        # The unchanged base and cache still supply the field's keys.
        # A sibling using the same cache remains outside the requested work.
        for name, depends in (("base", []), ("cache", ["base"]), ("other", ["cache"])):
            self.project["groups"].append(dict(self.io, id=name, depends=depends,
                                                outputs={f"src/{name}.rs": name}))
        self.field["depends"] = ["cache"]
        self.step["depends"].append("io")
        for row in self.project["groups"]:
            row["reference"] = dict(build="compiler", run="case")
        original = deepcopy(self.project)
        full = plan(self.project)
        change = {"paths": ["src/io.rs", "src/field.rs"]}
        with patch.object(planning, "_keys", wraps=planning._keys) as keys:
            partial = plan(self.project, changed=change)
        self.assertCountEqual([call.args[0] for call in keys.call_args_list],
                              ["base", "cache", "field", "io", "step"])
        self.assertEqual(full["waves"], [["base", "io"], ["cache"], ["field", "other"], ["step"]])
        self.assertEqual(partial["waves"], [["field", "io"], ["step"]])
        self.assertEqual(list(partial["groups"]), ["field", "io", "step"])
        self.assertEqual(partial["groups"], {k: full["groups"][k] for k in ("field", "io", "step")})
        self.assertEqual(partial["groups"]["field"]["depends"], ["cache"])
        self.assertEqual(self.project, original)
        self.project["groups"].reverse()
        self.assertEqual(plan(self.project, changed=change), partial)
        base = next(row for row in self.project["groups"] if row["id"] == "base")
        base["reference"]["build"] = "another-compiler"
        updated = plan(self.project, changed=change)
        self.assertEqual(updated["waves"], partial["waves"])
        self.assertEqual(updated["groups"]["io"], partial["groups"]["io"])
        for name in ("field", "step"):
            old = partial["groups"][name]["keys"]
            new = updated["groups"][name]["keys"]
            for key in old:
                if old[key] is not None:
                    self.assertNotEqual(old[key], new[key], (name, key))

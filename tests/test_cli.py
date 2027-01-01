import io
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

from port2rust.cli import main


class CommandTests(unittest.TestCase):
    def run_json(self, command, source):
        with patch("sys.stdin", io.StringIO(source)), patch("sys.stdout", io.StringIO()) as out:
            status = main([command])
            return status, json.loads(out.getvalue())

    def test_mismatch_exit(self):
        result = self.run_json(
            "compare",
            json.dumps(
                dict(
                    reference="0000000000000000",
                    candidate="8000000000000000",
                    rule=dict(kind="scaled", tolerance="0000000000000000"),
                    exact_zero=True,
                )
            ),
        )
        self.assertEqual(result, (1, {"status": "zero_mismatch", "error": "0000000000000000"}))

    def test_malformed_requests(self):
        for source in ('{"units":[],"units":[]}', "{}", "[]", "null", "{"):
            with (
                self.subTest(source=source),
                patch("sys.stderr", io.StringIO()),
                self.assertRaises(SystemExit) as err,
            ):
                self.run_json("inventory", source)
            self.assertEqual(err.exception.code, 2)

    def test_arity_failure_identifies_the_site(self):
        request = dict(declarations=[dict(id="apply", arity=12)],
                       calls=[dict(id="driver:7", declaration="apply", arity=11)])
        status, result = self.run_json("arity", json.dumps(request))
        self.assertEqual(status, 1)
        self.assertEqual(result["mismatches"], [
            dict(id="driver:7", declaration="apply", expected=12, actual=11)
        ])

    def test_interrupted_selection_from_stdin(self):
        record = dict(cases=["a", "b"], configurations=["one"], runs=[["one", [["b", "pass"]]]])
        status, plan = self.run_json("select-cases", json.dumps(dict(required=record["cases"], interrupted=record)))
        self.assertEqual((status, plan), (0, dict(cases=["a"], focused=True)))

    def test_null_selector_does_not_request_a_full_run(self):
        with patch("sys.stderr", io.StringIO()), self.assertRaises(SystemExit) as err:
            self.run_json("select-cases", '{"required":["single"],"only":null}')
        self.assertEqual(err.exception.code, 2)

    def test_examples(self):
        root = Path(__file__).resolve().parents[1]
        for example in sorted((root / "examples").glob("*.json")):
            command = example.stem
            with self.subTest(command=command):
                result = subprocess.run(
                    [sys.executable, "-B", "-m", "port2rust", command, str(example)],
                    cwd=root,
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(result.returncode, int(command == "summarize-cases"), result.stderr)
                self.assertTrue(json.loads(result.stdout))

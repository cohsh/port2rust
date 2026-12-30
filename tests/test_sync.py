"""Release checkpoints use synthetic directories without any source control operations."""

from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest

import sync_ports as sync


class Checkpoints(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.registry = self.base / "registry"
        self.port = self.base / "port"
        (self.port / "tools").mkdir(parents=True)
        self.pin = self.port / "tools/port2rust_pin.py"
        self.release = ("b" * 64, "1.0", 1)

    def cli(self, *args, status=0):
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(sync.main(["--registry", str(self.registry), *args]), status)
        return json.loads(out.getvalue())

    def test_new_consumer_and_no_op(self):
        info = self.cli("--register", "one", str(self.port))
        self.assertEqual(info["ports"]["one"]["previous"], "new")
        self.assertFalse(self.pin.exists())
        apply = ("--prepare", "one", "new", "c" * 40, info["sha256"])
        self.assertEqual(self.cli(*apply)["ports"]["one"]["status"], "prepared")
        original = self.pin.stat().st_ino
        self.assertEqual(self.cli(*apply)["ports"]["one"]["status"], "current")
        self.assertEqual(original, self.pin.stat().st_ino)
        self.assertEqual(self.cli()["ports"], {"one": {"status": "current"}})

    def test_review_is_per_consumer(self):
        self.cli("--register", "one", str(self.port))
        self.pin.write_text("custom implementation\n")
        other = self.base / "two"
        (other / "tools").mkdir(parents=True)
        self.cli("--register", "two", str(other))
        report = self.cli(status=1)["ports"]
        self.assertEqual(report["one"]["status"], "review")
        self.assertEqual(report["two"]["status"], "pending")
        self.assertEqual(self.pin.read_text(), "custom implementation\n")

    def test_stale_previous_pin_and_changed_files(self):
        sync._register(self.registry, "one", self.port)
        sync._update(self.pin, None, self.release, "1" * 40)
        old = self.pin.read_bytes()
        entry = self.registry / "one"
        new = ("a" * 64, "1.1", 1)
        with self.assertRaises(ValueError):
            sync.inspect_port(entry, new, revision="2" * 40, previous="0" * 64)
        self.assertEqual(self.pin.read_bytes(), old)
        sync.inspect_port(entry, new, revision="2" * 40, previous=self.release[0])
        self.assertEqual(sync._read(self.pin)[1], new)
        with self.assertRaises(ValueError):
            sync._update(self.pin, old, self.release, "1" * 40)

    def test_registration_cannot_redirect_writes(self):
        self.cli("--register", "one", str(self.port))
        (self.base / "other").mkdir()
        self.pin.symlink_to(self.base / "other" / "missing")
        self.assertEqual(self.cli(status=1)["ports"]["one"]["status"], "review")
        self.assertFalse((self.base / "other" / "missing").exists())

"""Exercise the offline archive boundary in isolated interpreters."""

from hashlib import sha256
from io import BytesIO
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

import port2rust_runtime as runtime
from port2rust import CONTRACT_VERSION, __version__


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        source = Path(runtime.__file__).resolve()
        payload = runtime._payload(source.parent)
        self.digest = sha256(payload).hexdigest()
        self.path = runtime._archive(self.folder, self.digest)
        runtime._install(self.path, payload)
        runtime._install(self.folder / source.name, source.read_bytes())
        self.assertEqual(payload, runtime._payload(source.parent))
        with ZipFile(BytesIO(payload)) as archive:
            self.assertEqual(archive.read("LICENSE"), (source.parent / "LICENSE").read_bytes())

    def load(self, version=__version__, contract=CONTRACT_VERSION, before=""):
        code = f"""import sys
sys.path.insert(0, {str(self.folder)!r})
import port2rust_runtime as runtime
{before}
lib = runtime.require({version!r}, {self.digest!r}, contract={contract})
assert lib.decode_f64(lib.encode_f64(1.25)) == 1.25
assert lib is runtime.require({version!r}, {self.digest!r}, contract={contract})
"""
        return subprocess.run([sys.executable, "-IB", "-c", code], capture_output=True, text=True)

    def test_load(self):
        process = self.load()
        self.assertEqual(process.returncode, 0, process.stderr)
        self.assertIn("Incompatible", self.load(version="0.0").stderr)
        self.assertIn("Incompatible", self.load(contract=0).stderr)
        self.assertIn("Unexpected module origin", self.load(before="sys.modules['port2rust'] = sys").stderr)

    def test_missing_and_changed_archive(self):
        self.path.write_bytes(b"changed")
        self.assertIn("digest mismatch", self.load().stderr)
        self.path.unlink()
        self.assertIn("Missing Port2Rust", self.load().stderr)

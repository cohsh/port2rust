"""Prepare and load a pinned Port2Rust library in a trusted tool environment."""

import argparse
from hashlib import sha256
import importlib
from io import BytesIO
from pathlib import Path
import re
import sys
import sysconfig
from zipfile import ZipFile, ZipInfo


def _payload(root):
    """Build a deterministic, uncompressed archive from a reviewed source release."""
    paths = [root / "LICENSE", *sorted((root / "port2rust").glob("*.py"))]
    if not (root / "port2rust" / "__init__.py").is_file():
        raise ValueError("Missing Port2Rust sources")
    data = BytesIO()
    with ZipFile(data, "w") as archive:
        for path in paths:
            if path.resolve() != path or not path.is_file():
                raise ValueError("Expected regular release files")
            entry = ZipInfo(path.relative_to(root).as_posix())
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, path.read_bytes())
    return data.getvalue()


def _archive(folder, digest):
    if not re.fullmatch("[0-9a-f]{64}", digest):
        raise ValueError("Invalid Port2Rust digest")
    return folder / f"port2rust-{digest}.zip"


def _install(path, content):
    try:
        with path.open("xb") as stream:
            stream.write(content)
    except FileExistsError:
        if path.is_symlink() or not path.is_file() or path.read_bytes() != content:
            raise ValueError(f"Conflicting file in tool environment: {path.name}")


def require(version, digest, *, contract):
    """Import the named archive, rejecting stale bytes and other module origins."""
    archive = _archive(Path(__file__).resolve().parent, digest)
    if archive.is_symlink() or not archive.is_file():
        raise ImportError(f"Missing Port2Rust {version} archive in the tool environment")
    if sha256(archive.read_bytes()).hexdigest() != digest:
        raise ImportError("Port2Rust archive digest mismatch")

    def check_origins():
        for name, module in tuple(sys.modules.items()):
            if name == "port2rust" or name.startswith("port2rust."):
                if getattr(getattr(module, "__loader__", None), "archive", None) != str(archive):
                    raise ImportError(f"Unexpected module origin for {name}")

    check_origins()
    sys.path.insert(0, str(archive))
    try:
        core = importlib.import_module("port2rust")
    finally:
        sys.path.remove(str(archive))
    check_origins()
    if core.__version__ != version or core.CONTRACT_VERSION != contract:
        raise ImportError("Incompatible Port2Rust release or contract")
    return core


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--install", metavar="SHA256", help="install this exact archive into a virtual environment")
    args = parser.parse_args()
    source = Path(__file__).resolve()
    payload = _payload(source.parent)
    digest = sha256(payload).hexdigest()
    if args.install is not None:
        if digest != args.install:
            parser.error("Source does not match the requested archive")
        folder = Path(sysconfig.get_path("purelib")).resolve()
        if sys.prefix == sys.base_prefix or not folder.is_relative_to(Path(sys.prefix).resolve()):
            parser.error("Use a dedicated virtual environment")
        _install(folder / source.name, source.read_bytes())
        _install(_archive(folder, digest), payload)
    print(digest)


if __name__ == "__main__":
    main()

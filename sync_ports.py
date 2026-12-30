"""Check explicitly registered development pins at a release checkpoint."""

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sys
from tempfile import NamedTemporaryFile

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from port2rust import CONTRACT_VERSION, __version__
from port2rust_runtime import _payload

HEADER = '"""Port2Rust development dependency. See the setup instructions in the README."""'
DECLARATION = re.compile(
    r'(?:# https://github.com/cohsh/port2rust/tree/[a-f0-9]{40}\n)?'
    r'PIN = "([a-f0-9]{64})"\ncore = require\("([^"]+)", PIN, contract=([0-9]+)\)\n'
)
PREFIX = HEADER + "\n\nfrom port2rust_runtime import require\n\n"


def _file(root):
    directory = root / "tools"
    path = directory / "port2rust_pin.py"
    if (not root.is_absolute() or not directory.is_dir() or directory.resolve() != directory
            or path.is_symlink() or (path.exists() and not path.is_file())):
        raise ValueError("Expected an existing tools directory and a regular pin file")
    return path


def _read(path):
    raw = path.read_bytes()
    contents = raw.decode("utf-8")
    match = DECLARATION.fullmatch(contents.removeprefix(PREFIX))
    if not contents.startswith(PREFIX) or not match:
        raise ValueError("Unrecognized pin declaration")
    digest, version, contract = match.groups()
    return raw, (digest, version, int(contract))


def _entry(registry, name):
    if not re.fullmatch("[A-Za-z0-9][A-Za-z0-9_.-]*", name):
        raise ValueError("Choose a short local project ID")
    return registry / name


def _register(registry, name, directory):
    entry = _entry(registry, name)
    root = directory.resolve(strict=True)
    _file(root)
    registry.mkdir(parents=True, mode=0o700, exist_ok=True)
    try:
        with entry.open("x", encoding="utf-8") as stream:
            stream.write(str(root))
    except FileExistsError:
        if entry.is_symlink() or entry.read_text(encoding="utf-8") != str(root):
            raise ValueError("Project ID already registered for another directory")


def _update(path, previous, release, revision):
    digest, version, contract = release
    link = f"# https://github.com/cohsh/port2rust/tree/{revision}\n"
    body = PREFIX + link + f'PIN = "{digest}"\ncore = require("{version}", PIN, contract={contract})\n'
    with NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        tmp = Path(stream.name)
        stream.write(body.encode("utf-8"))
    try:
        if previous is None:
            os.link(tmp, path)
        else:
            if path.is_symlink() or path.read_bytes() != previous:
                raise ValueError("Pin changed during preparation")
            tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def inspect_port(entry, release, *, revision=None, previous=None):
    """Read only the registered declaration. Never import a consumer module."""
    if entry.is_symlink() or not entry.is_file():
        raise ValueError("Unavailable registration")
    path = _file(Path(entry.read_text(encoding="utf-8")))
    raw, pin = _read(path) if path.exists() else (None, None)
    if pin == release:
        return dict(status="current")
    old = pin[0] if pin else "new"
    if revision is None:
        return dict(status="pending", previous=old)
    if old != previous:
        raise ValueError("Expected a different previous pin")
    _update(path, raw, release, revision)
    return dict(status="prepared", previous=old)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", type=Path,
                        default=Path.home() / ".local/share/port2rust/consumers")
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--register", nargs=2, metavar=("NAME", "DIRECTORY"))
    action.add_argument("--prepare", nargs=4, metavar=("NAME", "PREVIOUS", "REVISION", "SHA256"))
    action.add_argument("--check", nargs="+", metavar="NAME")
    args = parser.parse_args(argv)
    registry = args.registry
    digest = sha256(_payload(ROOT)).hexdigest()
    release = digest, __version__, CONTRACT_VERSION
    options = {}
    if args.register:
        name, directory = args.register
        _register(registry, name, Path(directory))
        names = [name]
    elif args.prepare:
        name, previous, revision, expected = args.prepare
        if expected != digest or not re.fullmatch("[a-f0-9]{40}", revision):
            parser.error("Expected a reviewed revision and matching SHA-256")
        options = dict(revision=revision, previous=previous)
        names = [name]
    else:
        names = args.check
        if not names and registry.is_dir():
            names = sorted(p.name for p in registry.iterdir())
    if not names:
        parser.error("Register a consumer first")
    results = {}
    for name in names:
        try:
            results[name] = inspect_port(_entry(registry, name), release, **options)
        except (ValueError, OSError):
            results[name] = dict(status="review")
    print(json.dumps(dict(version=__version__, contract=CONTRACT_VERSION, sha256=digest, ports=results)))
    return int(any(row["status"] == "review" for row in results.values()))


if __name__ == "__main__":
    raise SystemExit(main())

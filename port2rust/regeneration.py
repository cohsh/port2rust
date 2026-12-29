"""Drive a trusted project's frontend and connector without installing products."""

from collections.abc import Mapping
from copy import deepcopy
from hashlib import sha256
import re

from ._validation import relative_path
from .planning import plan


def _outputs(products):
    if not isinstance(products, Mapping):
        raise ValueError("The connector must return a mapping of paths to bytes")
    result = {}
    for path, content in products.items():
        if not isinstance(content, bytes):
            raise ValueError("Expected final output bytes")
        result[relative_path(path)] = sha256(content).hexdigest()
    return result


def _generate(name, group, adapter):
    recipe = deepcopy(group["generation"])
    raw = {}
    for product in recipe["products"]:
        if "request" in product:
            request = product["request"]
            value = adapter.translate(name, dict(product))
            if value is None:
                raise ValueError(f"Missing frontend result for {name}/{request}")
            raw[request] = value
    completed = list(raw)
    outputs = _outputs(adapter.connect(name, recipe, raw))
    return dict(key=group["keys"]["generation"], completed=completed, outputs=outputs,
                success=True, written=False)


def regenerate(project, adapter, *, changed=None):
    """Run selected generated groups. Pass the returned evidence to assess()."""
    groups = plan(project, changed=changed)["groups"]
    selected = {name: item for name, item in groups.items() if item["generation"]}
    if not selected:
        return {}
    for group in selected.values():
        if any(not re.fullmatch("[0-9a-f]{64}", value) for value in group["outputs"].values()):
            raise ValueError("Regeneration requires SHA-256 output identities")

    def check_snapshot():
        if plan(adapter.snapshot(), changed=changed)["groups"] != groups:
            raise ValueError("Project changed relative to the selected plan")

    check_snapshot()
    records = {name: dict(generation=_generate(name, item, adapter)) for name, item in selected.items()}
    check_snapshot()
    return records

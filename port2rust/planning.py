"""Schedule confirmed dependencies and bind evidence to the selected revisions."""

from graphlib import CycleError, TopologicalSorter
from hashlib import sha256
import json

from ._validation import fields, identities, names, relative_path, sequence, text


def _key(kind, *values):
    payload = json.dumps(["port2rust-v1", kind, *values], sort_keys=True, separators=(",", ":"))
    return sha256(payload.encode("ascii")).hexdigest()


def _resolve(keys, catalog, role):
    result = {}
    for key in keys:
        if key not in catalog:
            raise ValueError(f"Unknown {role}: {key}")
        result[key] = catalog[key]
    return result


def _recipe(raw, inputs, outputs, rules):
    fields(raw, ("toolchain", "rules", "products"))
    stages = names(raw["rules"])
    if not stages:
        raise ValueError("Missing connector rule")
    revisions = _resolve(stages, rules, "rule")
    products, requests, variants = [], [], set()
    direct, translated = set(), set()
    for item in sequence(raw["products"]):
        fields(item, ("source", "output"), ("request", "variant"))
        source, output = relative_path(item["source"]), relative_path(item["output"])
        inputs.add(source)
        if "request" in item or "variant" in item:
            if not {"request", "variant"} <= item.keys():
                raise ValueError("A frontend request needs a variant and an ID")
            requests.append(text(item["request"]))
            identity = source, text(item["variant"])
            if identity in variants:
                raise ValueError("Repeated translation variant")
            variants.add(identity)
            translated.add(output)
        else:
            if output in direct:
                raise ValueError("Repeated direct product")
            direct.add(output)
        products.append(dict(item))
    if direct & translated or direct | translated != outputs.keys():
        raise ValueError("Product paths disagree with output ownership")
    if not requests:
        raise ValueError("Expected at least one frontend request")
    recipe = dict(toolchain=text(raw["toolchain"]), rules=list(map(list, revisions.items())),
                  products=products)
    return recipe, names(requests)


def _group(row, sources, rules):
    fields(row, ("id", "depends", "inputs", "outputs", "configuration", "required", "policy"),
           ("generation", "reference"))
    group = text(row["id"])
    inputs = set(names(row["inputs"]))
    outputs = identities(row["outputs"], key=relative_path)
    required = names(row["required"])
    recipe, requests = None, []
    if "generation" in row:
        recipe, requests = _recipe(row["generation"], inputs, outputs, rules)
    if not inputs or not outputs or not required:
        raise ValueError(f"Group {group} needs inputs, outputs and comparison cases")
    item = dict(
        depends=names(row["depends"]),
        sources=_resolve(sorted(inputs), sources, "source"),
        outputs=outputs,
        generation=recipe,
        requests=requests,
        configuration=text(row["configuration"]),
        required=required,
        policy=text(row["policy"]),
    )
    if "reference" in row:
        reference = fields(row["reference"], ("build", "run"))
        item["reference"] = dict(build=text(reference["build"]), run=text(reference["run"]))
    return group, item


def _index(project):
    fields(project, ("sources", "rules", "groups"))
    sources = identities(project["sources"], key=relative_path)
    rules = identities(project["rules"])
    groups, owners = {}, {}
    for row in sequence(project["groups"]):
        group, item = _group(row, sources, rules)
        if group in groups:
            raise ValueError(f"Duplicate group: {group}")
        groups[group] = item
        for path in item["outputs"]:
            if path in owners:
                raise ValueError(f"Competing owners for {path}")
            owners[path] = group
    for path in owners:
        parent = path
        while "/" in parent:
            parent = parent.rsplit("/", 1)[0]
            if parent in owners:
                raise ValueError(f"Output is also a directory: {parent}")
    if not groups:
        raise ValueError("Empty project")
    for item in groups.values():
        _resolve(item["depends"], groups, "dependency")
    return groups


def _waves(dependencies):
    graph = TopologicalSorter(dependencies)
    try:
        graph.prepare()
    except CycleError as exc:
        raise ValueError("Dependency cycle: " + " -> ".join(exc.args[1])) from exc
    while graph.is_active():
        ready = sorted(graph.get_ready())
        yield ready
        graph.done(*ready)


def _keys(name, item, planned):
    inputs = {dep: planned[dep]["keys"] for dep in item["depends"]}
    dependencies = {dep: keys["observation"] for dep, keys in inputs.items()}
    content = _key("content", name, item["sources"], item["outputs"], dependencies)
    recipe = item["generation"]
    generation = _key("generation", content, recipe) if recipe else None
    reference_keys = {}
    if "reference" in item:
        # Fall back to the complete dependency identity if its original is not isolated.
        def parents(stage):
            return {dep: keys.get(stage, keys["observation"]) for dep, keys in inputs.items()}

        ref = item["reference"]
        build = _key("reference-build", name, item["sources"], ref["build"], parents("reference_build"))
        run = _key("reference-run", build, ref["run"], item["required"], parents("reference_observation"))
        reference_keys.update(reference_build=build, reference_observation=run)
    observation = _key("observation", content, generation, item["configuration"],
                       sorted(item["required"]), *reference_keys.values())
    return dict(generation=generation, observation=observation,
                verdict=_key("verdict", observation, item["policy"]), **reference_keys)


def _selection(groups, changed):
    kinds = ("sources", "rules", "outputs", "paths")
    fields(changed, (), kinds)
    wanted = {kind: set(names(changed.get(kind, []))) for kind in kinds}
    selected = set()
    used = {kind: set() for kind in kinds}
    for name, item in groups.items():
        recipe = item["generation"]
        roles = dict(sources=item["sources"], outputs=item["outputs"],
                     rules=dict(recipe["rules"]) if recipe else {})
        # A package-relative path can be an input and an output, even in
        # different groups. Select every owner before following dependents.
        if wanted["paths"]:
            roles["paths"] = item["sources"].keys() | item["outputs"].keys()
        for kind, entries in roles.items():
            if not wanted[kind]:
                continue
            hits = wanted[kind].intersection(entries)
            if hits:
                selected.add(name)
                used[kind].update(hits)
    if not selected or wanted != used:
        raise ValueError("Every change must select an input, rule or output in use")
    return selected


def _scope(groups, waves, changed):
    """Keep unselected prerequisites for keys only, without pulling in their other callers."""
    if changed is None:
        return groups, groups
    selected = _selection(groups, changed)
    for wave in waves:
        for name in wave:
            if not selected.isdisjoint(groups[name]["depends"]):
                selected.add(name)
    needed = selected.copy()
    for wave in reversed(waves):
        for name in wave:
            if name in needed:
                needed.update(groups[name]["depends"])
    return selected, needed


def plan(project, *, changed=None):
    """Return affected groups in dependency order. Omit changes for a full plan."""
    groups = _index(project)
    waves = list(_waves({name: item["depends"] for name, item in groups.items()}))
    selected, needed = _scope(groups, waves, changed)
    for wave in waves:
        for name in wave:
            if name in needed:
                item = groups[name]
                item["keys"] = _keys(name, item, groups)
    if len(selected) < len(groups):
        # Unchanged prerequisites still determine the keys and remain in
        # depends. Only selected prerequisites can delay this execution.
        waves = list(_waves({name: selected.intersection(groups[name]["depends"])
                             for name in selected}))
    return dict(waves=waves, groups={name: groups[name] for wave in waves for name in wave})

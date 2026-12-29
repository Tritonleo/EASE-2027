"""Only the two workflow controls use archived workflow values."""
from textwrap import dedent

PROBES = {
    "error": "new Error('probe')",
    "string": "'probe'",
    "number": "17",
    "object": "({message:'probe'})",
    "null": "null",
}


def cases(k, workflow, action):
    workflow = workflow.decode()
    if k == "P622":
        assert "map: " + "$" + "{{ env.kvMap }}" in workflow and "operation: keys" in workflow
        original = dedent(workflow.split("  kvMap: |\n")[1].split("\njobs:")[0])
        assert b"default: 'map'" in action
        defaults = dict(operation="map")
        sample = '[{"demo":"shown"}]'
        base = dict(operation="keys", map=original)
        inputs = [
            ("workflow", "workflow-keys", base),
            ("success", "map", dict(map=sample, secrets='{"demo":"synthetic"}')),
            ("catch", "missing-map", dict(operation="keys")),
            ("catch", "invalid-map-json", dict(operation="keys", map="[")),
            ("catch", "multi-key", dict(operation="keys", map='[{"a":"a","b":"b"}]')),
            ("catch", "non-array", dict(operation="keys", map="{}")),
            ("catch", "missing-secrets", dict(map=sample)),
            ("catch", "invalid-secrets-json", dict(map=sample, secrets="{")),
            ("bypass", "unknown-operation", dict(operation="bad", map="[]")),
        ]
    else:
        assert k == "P743" and "version: 1.2.3" in workflow
        assert b"default: patch" in action and b"default: '1'" in action
        defaults = dict(increment_type="patch", increment="1")
        base = dict(version="1.2.3")
        inputs = [
            ("workflow", "workflow-patch", base),
            ("success", "suffix", dict(version="1.2.3-rc1", increment_type="major")),
            ("catch", "missing-version", {}),
            ("bypass", "unknown-increment", dict(version="1.2.3", increment_type="bad")),
            ("bypass", "missing-component", dict(version="1")),
        ]
    inputs += [("injected", "throw-" + name, base) for name in PROBES]
    return [dict(id=k, case=name, group=group, inputs={**defaults, **values},
                 probe=PROBES[name[6:]] if group == "injected" else "")
            for group, name, values in inputs]

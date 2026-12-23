import ast
import json
from pathlib import Path


def test_capability_references():
    root = Path(__file__).resolve().parents[1]
    manifest = json.loads((root / "capability.json").read_text())
    entries = manifest["capabilities"]
    known = {
        node.name
        for path in (root / "tests").glob("test_*.py")
        for node in ast.parse(path.read_text()).body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        and node.name.startswith("test_")
    }
    ids = {item["id"] for item in entries}
    assert len(entries) == len(ids)
    assert {"duplicate-prevention", "business-data-recovery"} <= ids
    assert {item["layer"] for item in entries} == set(manifest["reviewOrder"])
    for item in entries:
        assert item["status"] in {"planned", "partial", "implemented"}
        assert item["target"].strip()
        assert item["tests"] or item["status"] == "planned"
        assert set(item["tests"]) <= known

import ast
import json
from pathlib import Path


def test_contact_capabilities() -> None:
    root = Path(__file__).resolve().parents[1]
    manifest = json.loads((root / "capability.json").read_text())
    assert manifest["id"] == "contactus"
    assert manifest["name"].strip()
    assert manifest["description"].strip()
    capabilities = manifest["capabilities"]
    assert isinstance(capabilities, list) and capabilities
    descriptions = [item["description"].strip() for item in capabilities]
    assert all(descriptions)
    assert len(descriptions) == len(set(descriptions))


def test_capability_references() -> None:
    root = Path(__file__).resolve().parents[1]
    manifest = json.loads((root / "capability.json").read_text())
    known = {
        f"{path.relative_to(root).as_posix()}::{node.name}"
        for path in (root / "tests").rglob("test_*.py")
        if path != Path(__file__).resolve()
        for node in ast.parse(path.read_text()).body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        and node.name.startswith("test_")
    }
    for capability in manifest["capabilities"]:
        refs = capability["tests"]
        assert isinstance(refs, list) and refs, capability["description"]
        assert len(refs) == len(set(refs)), capability["description"]
        assert not set(refs) - known, (capability["description"], set(refs) - known)

import ast
import json
from pathlib import Path


def test_contact_capabilities() -> None:
    repository_root = Path(__file__).resolve().parents[1]
    manifest = json.loads((repository_root / "capability.json").read_text())
    assert manifest["id"] == "contactus"
    assert manifest["name"].strip()
    assert manifest["description"].strip()
    capabilities = manifest["capabilities"]
    assert isinstance(capabilities, list) and capabilities
    descriptions = [capability["description"].strip() for capability in capabilities]
    assert all(descriptions)
    assert len(descriptions) == len(set(descriptions))


def test_capability_references() -> None:
    repository_root = Path(__file__).resolve().parents[1]
    manifest = json.loads((repository_root / "capability.json").read_text())
    known_tests = {
        f"{path.relative_to(repository_root).as_posix()}::{node.name}"
        for path in (repository_root / "tests").rglob("test_*.py")
        if path != Path(__file__).resolve()
        for node in ast.parse(path.read_text()).body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        and node.name.startswith("test_")
    }
    for capability in manifest["capabilities"]:
        test_references = capability["tests"]
        assert isinstance(test_references, list) and test_references, capability["description"]
        assert len(test_references) == len(set(test_references)), capability["description"]
        assert not set(test_references) - known_tests, (
            capability["description"],
            set(test_references) - known_tests,
        )

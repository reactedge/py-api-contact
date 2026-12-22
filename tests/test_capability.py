import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_capability_evidence():
    cases = json.loads((ROOT / "capability.json").read_text())["useCases"]
    assert cases
    assert len({case["id"] for case in cases}) == len(cases)
    # Collect the full suite even when running just this test locally.
    output = subprocess.check_output(
        [sys.executable, "-m", "pytest", "--collect-only", "-q"], cwd=ROOT, text=True
    )
    collected = {line.split("[", 1)[0] for line in output.splitlines() if "::" in line}
    for case in cases:
        assert case["id"].strip() and case["description"].strip()
        assert case["tests"], case["id"]
        missing = set(case["tests"]) - collected
        assert not missing, (case["id"], missing)

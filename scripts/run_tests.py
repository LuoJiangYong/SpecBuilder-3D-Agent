"""Unified quality gate runner: repository constitution checks + unit tests."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path


def main() -> int:
    repo_root = Path(__file__).resolve().parents[1]

    print("==> [1/2] Running repository boundary & constitution checks...")
    verify_rc = subprocess.run(
        [sys.executable, str(repo_root / "scripts" / "verify_repo.py"), "--repo-root", str(repo_root)],
        check=False,
    ).returncode
    if verify_rc != 0:
        return verify_rc

    print("\n==> [2/2] Running contract & guardrail unit tests...")
    test_rc = subprocess.run(
        [sys.executable, "-m", "unittest", "discover", "-s", str(repo_root / "tests"), "-p", "test_*.py", "-v"],
        cwd=str(repo_root),
        check=False,
    ).returncode
    return test_rc


if __name__ == "__main__":
    raise SystemExit(main())

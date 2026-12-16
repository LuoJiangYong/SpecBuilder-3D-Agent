"""Unit tests for scripts/verify_repo.py constitutional guardrails."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from scripts.verify_repo import REQUIRED_ROOT_FILES, verify_repository


def _scaffold_minimal_valid_repo(root: Path) -> None:
    for rel in REQUIRED_ROOT_FILES:
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        if rel.endswith(".json"):
            p.write_text(json.dumps({"$schema": "https://json-schema.org/draft/2020-12/schema"}), encoding="utf-8")
        else:
            p.write_text("# Doc\n", encoding="utf-8")


class TestVerifyRepo(unittest.TestCase):
    def test_live_repository_passes(self) -> None:
        repo_root = Path(__file__).resolve().parents[1]
        report = verify_repository(repo_root)
        self.assertTrue(report["ok"], msg=f"Live repo failed verification: {report['errors']}")

    def test_cross_skill_reference_blocked(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _scaffold_minimal_valid_repo(root)
            (root / "skills" / "procedural-3d-build").mkdir(parents=True)
            (root / "skills" / "compute-render").mkdir(parents=True)
            (root / "skills" / "procedural-3d-build" / "SKILL.md").write_text("# Build\n", encoding="utf-8")
            (root / "skills" / "compute-render" / "SKILL.md").write_text(
                "# Render\nDo not import skills/procedural-3d-build/scripts/pack.py\n",
                encoding="utf-8",
            )
            report = verify_repository(root)
            self.assertFalse(report["ok"])
            self.assertIn("CROSS_SKILL_REFERENCE", {e["code"] for e in report["errors"]})

    def test_oversized_skill_md_blocked(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _scaffold_minimal_valid_repo(root)
            (root / "skills" / "compute-render").mkdir(parents=True)
            (root / "skills" / "compute-render" / "SKILL.md").write_text("x" * 3600, encoding="utf-8")
            report = verify_repository(root)
            self.assertIn("SKILL_MD_TOO_LONG", {e["code"] for e in report["errors"]})

    def test_dead_markdown_link_and_binary_and_secret_blocked(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _scaffold_minimal_valid_repo(root)
            (root / "README.md").write_text("See [missing](docs/nope.md)\n", encoding="utf-8")
            (root / "bad.blend").write_bytes(b"BLENDER")
            # Build token dynamically so this test file itself does not trigger secret scanning
            fake_token = "ghp_" + ("A" * 24)
            (root / "leak.py").write_text(f'TOKEN = "{fake_token}"\n', encoding="utf-8")

            report = verify_repository(root)
            codes = {e["code"] for e in report["errors"]}
            self.assertIn("DEAD_MARKDOWN_LINK", codes)
            self.assertIn("FORBIDDEN_BINARY_COMMIT", codes)
            self.assertIn("SECRET_LEAK_GITHUB_TOKEN", codes)


if __name__ == "__main__":
    unittest.main()

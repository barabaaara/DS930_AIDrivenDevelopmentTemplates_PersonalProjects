"""Regression tests of the template runner, not of a future application."""
from pathlib import Path
import json
import sys
import tempfile
import unittest
from subprocess import CompletedProcess
from unittest.mock import patch
from verify_project import ROOT, CONFIG, APP_DIRS, REQUIRED_FILES, REQUIRED_CHECKS, run, validate_config

class PersonalHarnessTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "日本語の テストプロジェクト"
        for name in REQUIRED_FILES:
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            # Use a minimal safe fixture, never copy user application/secrets from the workspace.
            path.write_text("fixture", encoding="utf-8")
        self.cfg = {"mode": "template", "approval_reference": "", "timeout_seconds": 30,
                    "checks": {k: {"commands": [], "not_applicable": False,
                                   "reason": "", "approval_reference": ""} for k in REQUIRED_CHECKS},
                    "additional_checks": {}}
        self.save()

    def save(self):
        (self.root / CONFIG).write_text(json.dumps(self.cfg), encoding="utf-8")

    def activate(self):
        self.cfg["mode"] = "active"
        self.cfg["approval_reference"] = "TEST FIXTURE (not actual approval)"
        for check in self.cfg["checks"].values():
            check["commands"] = [[sys.executable, "-c", "print('fixture check')"]]
        self.save()

    def waive(self, name):
        self.cfg["checks"][name].update(commands=[], not_applicable=True, reason="fixture", approval_reference="fixture")
        self.save()

    def test_template_structure_only(self):
        self.assertEqual(run(self.root, template_check=True), 0)
        self.assertEqual(run(self.root, ci=True), 0)
        self.assertEqual(run(self.root), 2)

    def test_template_release_rejected(self):
        self.assertEqual(run(self.root, release=True), 1)

    def test_template_rejects_source_and_test_folders(self):
        for name in APP_DIRS:
            p = self.root / name / "app.py"
            p.write_text("fixture", encoding="utf-8")
            self.assertEqual(run(self.root, ci=True), 1)
            p.unlink()

    def test_checks_run_from_one_validated_snapshot(self):
        self.activate()
        with patch("verify_project.read_config", return_value=self.cfg) as read, \
                patch("verify_project.subprocess.run", return_value=CompletedProcess([], 0)) as command:
            self.assertEqual(run(self.root, release=True), 0)
            read.assert_called_once_with(self.root)
            self.assertEqual(command.call_count, len(REQUIRED_CHECKS))

    def test_template_checks_all_locations(self):
        for name in ("src/app.py", "tests/test_sample.py", "client/package.json",
                     "MyApp.sln", "nested/CMakeLists.txt", "Dockerfile", "05_スクリプト/other.py"):
            with self.subTest(name=name):
                target = self.root / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text("fixture", encoding="utf-8")
                try:
                    self.assertEqual(run(self.root, ci=True), 1)
                finally:
                    target.unlink()

    def test_template_accepts_documentation(self):
        (self.root / "memo.md").write_text("draft", encoding="utf-8")
        self.assertEqual(run(self.root, ci=True), 0)

    def test_active_accepts_other_layout_and_runs_checks(self):
        self.activate()
        (self.root / "src").mkdir()
        (self.root / "src/app.py").write_text("fixture", encoding="utf-8")
        with patch("verify_project.subprocess.run", return_value=CompletedProcess([], 0)) as mock:
            self.assertEqual(run(self.root, ci=True), 0)
            self.assertEqual(mock.call_count, len(REQUIRED_CHECKS))

    def test_active_missing_commands_rejected(self):
        self.cfg["mode"] = "active"
        self.save()
        self.assertEqual(run(self.root, ci=True), 1)

    def test_local_approved_na(self):
        self.activate()
        self.waive("typecheck")
        with patch("verify_project.subprocess.run", return_value=CompletedProcess([], 0)) as mock:
            self.assertEqual(run(self.root), 0)
            self.assertEqual(mock.call_count, len(REQUIRED_CHECKS)-1)

    def test_public_na_rejected(self):
        self.activate()
        self.waive("dependency_scan")
        with patch("verify_project.subprocess.run") as mock:
            self.assertEqual(run(self.root, release=True), 1)
            mock.assert_not_called()

    def test_minimum_checks_cannot_be_waived(self):
        self.activate()
        for name in ("test", "secret_scan", "sast"):
            with self.subTest(name=name):
                original = self.cfg["checks"][name].copy()
                self.waive(name)
                self.assertTrue(validate_config(self.cfg))
                with patch("verify_project.subprocess.run") as mock:
                    self.assertEqual(run(self.root), 1)
                    self.assertEqual(run(self.root, ci=True), 1)
                    self.assertEqual(run(self.root, release=True), 1)
                    mock.assert_not_called()
                self.cfg["checks"][name] = original

    def test_active_checks_pass_in_unicode_path(self):
        self.activate()
        self.assertEqual(run(self.root, release=True), 0)

    def test_fail_check_returns_nonzero(self):
        self.activate()
        self.cfg["checks"]["test"]["commands"] = [[sys.executable, "-c", "raise SystemExit(3)"]]
        self.save()
        self.assertEqual(run(self.root), 1)

    def test_setup_failure_blocks_remaining(self):
        self.activate()
        with patch("verify_project.subprocess.run", return_value=CompletedProcess([], 1)) as mock:
            self.assertEqual(run(self.root), 1)
            self.assertEqual(mock.call_count, 1)

if __name__ == "__main__":
    unittest.main()

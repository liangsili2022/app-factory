"""Tests for App Factory 4-Gate verification logic."""

import os
import shutil
import tempfile
import unittest
from unittest.mock import patch
from app_factory.adapters.runner import execute_shell
from app_factory.gates.gate1_architecture import run_gate1
from app_factory.gates.gate2_implementation import resolve_test_command, run_gate2
from app_factory.gates.gate3_review import run_gate3, scan_for_secrets
from app_factory.gates.gate4_shipping import detect_build_command, run_gate4


class TestGates(unittest.TestCase):
    def setUp(self):
        self.test_dir = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.test_dir, ignore_errors=True)

    def test_gate1_missing_files(self):
        passed, errors = run_gate1(self.test_dir)
        self.assertFalse(passed)
        self.assertTrue(any("Missing docs/PRD.md" in e for e in errors))
        self.assertTrue(any("Missing docs/TASKS.md" in e for e in errors))

    def test_gate1_valid_files(self):
        docs_dir = os.path.join(self.test_dir, "docs")
        os.makedirs(docs_dir, exist_ok=True)
        with open(os.path.join(docs_dir, "PRD.md"), "w") as f:
            f.write("# PRD\n## Target User\nDevs\n## Core Value\nSpeed\n## Out of Scope\nNone\n## Acceptance Criteria\nDone")
        with open(os.path.join(docs_dir, "TASKS.md"), "w") as f:
            f.write("# Tasks\n- [ ] Task 1: Initialize")

        passed, errors = run_gate1(self.test_dir)
        self.assertTrue(passed)
        self.assertEqual(len(errors), 0)

    def test_gate3_secret_detection(self):
        leaky_file = os.path.join(self.test_dir, "leaky.py")
        # concatenate to prevent scanner from triggering on test source code
        dummy_secret = "sk-" + "1234567890" * 3
        with open(leaky_file, "w") as f:
            f.write(f"api_key = '{dummy_secret}'")

        findings = scan_for_secrets(self.test_dir)
        self.assertEqual(len(findings), 1)
        self.assertIn("OpenAI/CPA Secret Key found", findings[0])

        passed, errors = run_gate3(self.test_dir)
        self.assertFalse(passed)

    def test_gate1_rejects_unfilled_template(self):
        docs_dir = os.path.join(self.test_dir, "docs")
        os.makedirs(docs_dir)
        with open(os.path.join(docs_dir, "PRD.md"), "w") as f:
            f.write(
                "# PRD\n"
                "## Target User\n"
                "[Describe exactly who this app or feature is built for]\n"
                "## Core Value\n"
                "[Single, crisp statement of the user problem solved]\n"
                "## Out of Scope\n"
                "[Explicit list of features and tangents we will NOT build in this release]\n"
                "## Acceptance Criteria\n"
                "- [ ] AC 1: Core flow operates without errors\n"
            )
        with open(os.path.join(docs_dir, "TASKS.md"), "w") as f:
            f.write("- [ ] Task 1\n")
        passed, errors = run_gate1(self.test_dir)
        self.assertFalse(passed)
        self.assertTrue(any("Target User" in e for e in errors))

    def test_gate2_quoted_command_and_unittest_fallback(self):
        tests_dir = os.path.join(self.test_dir, "tests")
        os.makedirs(tests_dir)
        with open(os.path.join(tests_dir, "test_ok.py"), "w") as f:
            f.write("import unittest\n\nclass T(unittest.TestCase):\n    def test_ok(self):\n        self.assertTrue(True)\n")
        with patch("app_factory.gates.gate2_implementation.shutil.which", return_value=None):
            self.assertEqual(
                resolve_test_command(self.test_dir, "pytest"),
                "python3 -m unittest discover -s tests",
            )
        passed, errors = run_gate2(
            self.test_dir,
            test_cmd="python3 -c 'import sys; sys.exit(0)'",
        )
        self.assertTrue(passed, errors)

    def test_gate3_private_key_and_dotenv_local(self):
        header = "-----BEGIN " + "RSA PRIVATE KEY-----"
        footer = "-----END " + "RSA PRIVATE KEY-----"
        with open(os.path.join(self.test_dir, "key.py"), "w") as f:
            f.write(header + "\nMIIB\n" + footer + "\n")
        secret = "sk-" + ("a" * 24)
        with open(os.path.join(self.test_dir, ".env.local"), "w") as f:
            f.write("TOKEN=" + secret + "\n")
        findings = scan_for_secrets(self.test_dir)
        self.assertTrue(any("Private Key" in item for item in findings), findings)
        self.assertTrue(any(".env.local" in item for item in findings), findings)
        self.assertTrue(all(secret not in item for item in findings))

    def test_gate3_review_high_and_template_status(self):
        docs_dir = os.path.join(self.test_dir, "docs")
        os.makedirs(docs_dir)
        review = os.path.join(docs_dir, "REVIEW.md")
        with open(review, "w") as f:
            f.write("**Status**: PASSED\n\n### High (Blocks Release)\n- Logs the session token\n")
        passed, errors = run_gate3(self.test_dir)
        self.assertFalse(passed)
        self.assertTrue(any("High" in e for e in errors))

        with open(review, "w") as f:
            f.write("**Status**: [PASSED | FAILED]\n\n### Critical (Blocks Release)\n- None\n\n### High (Blocks Release)\n- None\n")
        passed, errors = run_gate3(self.test_dir)
        self.assertFalse(passed)
        self.assertTrue(any("placeholder" in e.lower() for e in errors))

        with open(review, "w") as f:
            f.write("**Status**: PASSED\n\n### Critical (Blocks Release)\n- None\n\n### High (Blocks Release)\n- None\n")
        passed, errors = run_gate3(self.test_dir)
        self.assertTrue(passed, errors)

    def test_gate4_compiler_detection(self):
        with open(os.path.join(self.test_dir, "pubspec.yaml"), "w") as f:
            f.write("name: test_app\n")
        cmd = detect_build_command(self.test_dir)
        self.assertEqual(cmd, "flutter analyze")

        passed, errors = run_gate4(self.test_dir, build_cmd="python3 -c 'print(1)'")
        self.assertTrue(passed, errors)

    def test_gate4_does_not_pass_when_nothing_compiles(self):
        passed, errors = run_gate4(self.test_dir)
        self.assertFalse(passed)
        self.assertTrue(errors)

        quoted, qerr = run_gate4(self.test_dir, build_cmd="python3 -c 'import sys; sys.exit(0)'")
        self.assertTrue(quoted, qerr)

    def test_gate4_npm_without_build_and_xcode_are_not_success(self):
        npm_dir = os.path.join(self.test_dir, "npmapp")
        os.makedirs(npm_dir)
        with open(os.path.join(npm_dir, "package.json"), "w") as f:
            f.write('{"name":"t","scripts":{}}\n')
        self.assertIsNone(detect_build_command(npm_dir))
        passed, errors = run_gate4(npm_dir)
        self.assertFalse(passed)
        self.assertTrue(any("build script" in e for e in errors))

        xcode_dir = os.path.join(self.test_dir, "iosapp")
        os.makedirs(os.path.join(xcode_dir, "App.xcodeproj"))
        self.assertIsNone(detect_build_command(xcode_dir))
        passed, errors = run_gate4(xcode_dir)
        self.assertFalse(passed)
        self.assertTrue(any("xcodebuild -showsdks" in e for e in errors))

    def test_gate4_detects_go_and_compiles_python(self):
        go_dir = os.path.join(self.test_dir, "goapp")
        os.makedirs(go_dir)
        with open(os.path.join(go_dir, "go.mod"), "w") as f:
            f.write("module example.com/app\n\ngo 1.22\n")
        self.assertEqual(detect_build_command(go_dir), "go build ./...")

        good_dir = os.path.join(self.test_dir, "goodpy")
        bad_dir = os.path.join(self.test_dir, "badpy")
        os.makedirs(good_dir)
        os.makedirs(bad_dir)
        for path in (good_dir, bad_dir):
            with open(os.path.join(path, "pyproject.toml"), "w") as f:
                f.write("[project]\nname='t'\nversion='0'\n")
        with open(os.path.join(good_dir, "mod.py"), "w") as f:
            f.write("def f():\n    return 1\n")
        with open(os.path.join(bad_dir, "mod.py"), "w") as f:
            f.write("def f(:\n")
        passed, errors = run_gate4(good_dir)
        self.assertTrue(passed, errors)
        passed, errors = run_gate4(bad_dir)
        self.assertFalse(passed, errors)

    def test_execute_shell_overlays_env_without_dropping_path(self):
        code, out, err, _ = execute_shell(
            ["python3", "-c", "print(123)"],
            env={"APP_FACTORY_TEST": "1"},
        )
        self.assertEqual(code, 0, err)
        self.assertIn("123", out)


if __name__ == "__main__":
    unittest.main()

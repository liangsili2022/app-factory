"""Tests for app_factory.doctor module."""

import unittest
from app_factory.doctor import check_command, run_doctor


class TestDoctor(unittest.TestCase):
    def test_check_python(self):
        ok, desc = check_command("python3", "--version")
        self.assertTrue(ok)
        self.assertIn("Python", desc)

    def test_check_git(self):
        ok, desc = check_command("git", "--version")
        self.assertTrue(ok)
        self.assertIn("git", desc.lower())

    def test_check_nonexistent_command(self):
        ok, desc = check_command("nonexistent_binary_xyz_123")
        self.assertFalse(ok)
        self.assertEqual(desc, "Not found in PATH")

    def test_timeout_and_nonzero_are_not_healthy(self):
        ok, desc = check_command("sleep", "1", timeout=0.2)
        self.assertFalse(ok)
        self.assertIn("Timed out", desc)
        ok, desc = check_command("python3", "-c")
        self.assertFalse(ok)
        self.assertIn("Exited", desc)

    def test_run_doctor_structure(self):
        report = run_doctor()
        self.assertIn("Core Runtimes", report)
        self.assertIn("Top AI Coding Agents", report)
        self.assertIn("Native Compilers & SDKs", report)
        self.assertGreaterEqual(len(report["Top AI Coding Agents"]), 10)


if __name__ == "__main__":
    unittest.main()

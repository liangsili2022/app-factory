"""Tests for CLI and pipeline orchestrator."""

import io
import os
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from app_factory.cli import export_skills, load_skills_catalog, main
from app_factory.orchestrator import PipelineOrchestrator


class TestCLI(unittest.TestCase):
    def setUp(self):
        self.test_dir = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.test_dir, ignore_errors=True)

    def test_pipeline_orchestrator_initial_state(self):
        orch = PipelineOrchestrator(self.test_dir)
        state = orch.load_state()
        self.assertEqual(state.get("current_gate"), 1)

    def test_pipeline_run_halts_at_gate1_if_empty(self):
        orch = PipelineOrchestrator(self.test_dir)
        results = orch.run_all_gates()
        self.assertEqual(len(results), 1)
        self.assertFalse(results[0]["passed"])
        self.assertEqual(results[0]["gate"], 1)

    def test_failed_rerun_clears_completed_flag(self):
        orch = PipelineOrchestrator(self.test_dir)
        state = orch.load_state()
        state["completed"] = True
        state["current_gate"] = 4
        orch.save_state(state)
        results = orch.run_all_gates()
        self.assertFalse(results[0]["passed"])
        reloaded = orch.load_state()
        self.assertFalse(reloaded.get("completed"))
        self.assertEqual(reloaded.get("current_gate"), 1)

    def test_missing_project_dir_does_not_crash(self):
        missing = os.path.join(self.test_dir, "does-not-exist")
        orch = PipelineOrchestrator(missing)
        results = orch.run_all_gates()
        self.assertEqual(len(results), 1)
        self.assertFalse(results[0]["passed"])

    def test_corrupt_state_is_kept_aside(self):
        orch = PipelineOrchestrator(self.test_dir)
        with open(orch.state_file, "w", encoding="utf-8") as f:
            f.write("{not json")
        state = orch.load_state()
        self.assertEqual(state.get("current_gate"), 1)
        with open(orch.state_file + ".bak", encoding="utf-8") as f:
            self.assertIn("{not json", f.read())

    def test_export_does_not_delete_a_real_skill_directory(self):
        home = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, home, True)
        owned = os.path.join(home, ".claude", "skills", "systematic-debugging")
        os.makedirs(owned)
        marker = os.path.join(owned, "SKILL.md")
        with open(marker, "w", encoding="utf-8") as f:
            f.write("USER OWNED SKILL\n")
        export_skills("claude", home_dir=home)
        with open(marker, encoding="utf-8") as f:
            self.assertEqual(f.read(), "USER OWNED SKILL\n")
        self.assertFalse(os.path.islink(owned))
        linked = os.path.join(home, ".claude", "skills", "gate-1-requirements")
        self.assertTrue(os.path.islink(linked))

    def test_check_failure_uses_a_real_newline(self):
        buf = io.StringIO()
        argv = sys.argv
        sys.argv = ["app-factory", "check", "--path", self.test_dir]
        try:
            with redirect_stdout(buf):
                with self.assertRaises(SystemExit):
                    main()
        finally:
            sys.argv = argv
        text = buf.getvalue()
        self.assertIn("Pipeline blocked", text)
        self.assertIn("[✗] Gate 1: Architecture & PRD", text)
        self.assertNotIn("Gate 1: Gate 1", text)
        self.assertNotIn("\\n", text)

    def test_load_skills_catalog_count(self):
        catalog = load_skills_catalog()
        self.assertGreaterEqual(len(catalog), 10)
        names = [s["name"] for s in catalog]
        self.assertIn("anti-ai-slop-design", names)
        self.assertIn("mobile-app-qa", names)
        self.assertIn("release-packaging", names)
        self.assertIn("subagent-delegation", names)
        self.assertIn("systematic-debugging", names)


if __name__ == "__main__":
    unittest.main()

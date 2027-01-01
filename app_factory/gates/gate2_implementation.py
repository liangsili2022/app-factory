"""Gate 2: Implementation & TDD Gate (Superpowers Red-Green TDD style).

Verifies that implementation has corresponding tests and that tests pass cleanly.
"""

import os
import shutil
from typing import List, Tuple

from app_factory.adapters.runner import execute_shell, split_command


def resolve_test_command(project_dir: str, test_cmd: str = "pytest") -> str:
    """Choose the host test command when the caller left the default in place."""
    if test_cmd != "pytest":
        return test_cmd
    if os.path.isfile(os.path.join(project_dir, "package.json")):
        return "npm test"
    if os.path.isfile(os.path.join(project_dir, "pubspec.yaml")):
        return "flutter test"
    if os.path.isfile(os.path.join(project_dir, "Cargo.toml")):
        return "cargo test"
    if os.path.isfile(os.path.join(project_dir, "go.mod")):
        return "go test ./..."
    tests_dir = os.path.join(project_dir, "tests")
    test_dir = os.path.join(project_dir, "test")
    if os.path.isdir(tests_dir) or os.path.isdir(test_dir):
        if shutil.which("pytest"):
            return "pytest"
        if os.path.isdir(tests_dir):
            return "python3 -m unittest discover -s tests"
        return "python3 -m unittest discover -s test"
    return "pytest"


def run_gate2(project_dir: str, test_cmd: str = "pytest") -> Tuple[bool, List[str]]:
    """Execute tests and verify that the test suite passes on the host."""
    test_cmd = resolve_test_command(project_dir, test_cmd)
    try:
        cmd_parts = split_command(test_cmd)
    except ValueError as exc:
        return False, [f"Gate 2 could not parse the test command: {exc}"]

    exit_code, stdout, stderr, duration = execute_shell(cmd_parts, workdir=project_dir, timeout=180)
    if exit_code == 0:
        return True, []

    errors = [f"Gate 2 TDD check failed (Exit code {exit_code}, duration {duration:.2f}s)."]
    snippet = (stdout + "\n" + stderr).strip().splitlines()[-10:]
    errors.extend(["  " + line for line in snippet])
    return False, errors

"""Gate 4: Native Shipping & Host Compiler Gate (Hermes Grounded Execution style).

Executes a real build or compile command on the host machine.
A skipped probe is not a pass: `xcodebuild -showsdks` and
`npm run build --if-present` do not count as compilation.
"""

import json
import os
from typing import List, Optional, Tuple

from app_factory.adapters.runner import execute_shell, split_command


def _is_xcode_project(project_dir: str) -> bool:
    try:
        names = os.listdir(project_dir)
    except OSError:
        return False
    return any(name.endswith(".xcodeproj") or name.endswith(".xcworkspace") for name in names)


def _package_has_build_script(project_dir: str) -> bool:
    path = os.path.join(project_dir, "package.json")
    if not os.path.isfile(path):
        return False
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, json.JSONDecodeError):
        return False
    scripts = data.get("scripts") if isinstance(data, dict) else None
    return isinstance(scripts, dict) and bool(scripts.get("build"))


def detect_build_command(project_dir: str) -> Optional[str]:
    """Return a real compile/check command, or None when none can be selected."""
    if not os.path.isdir(project_dir):
        return None
    if os.path.isfile(os.path.join(project_dir, "pubspec.yaml")):
        return "flutter analyze"
    if os.path.isfile(os.path.join(project_dir, "Cargo.toml")):
        return "cargo check"
    if os.path.isfile(os.path.join(project_dir, "go.mod")):
        return "go build ./..."
    if _package_has_build_script(project_dir):
        return "npm run build"
    if os.path.isfile(os.path.join(project_dir, "pyproject.toml")) or os.path.isfile(
        os.path.join(project_dir, "setup.py")
    ):
        return "python3 -m compileall -q ."
    return None


def _missing_build_reason(project_dir: str) -> str:
    if not os.path.isdir(project_dir):
        return f"Project directory does not exist: {project_dir}"
    if _is_xcode_project(project_dir):
        return (
            "Xcode project detected, but `xcodebuild -showsdks` only lists SDKs and is not a compile. "
            "Re-run with --build-cmd set to the project's real xcodebuild build."
        )
    if os.path.isfile(os.path.join(project_dir, "package.json")):
        return (
            "package.json has no build script. "
            "Gate 4 does not accept `npm run build --if-present`, which exits 0 when the script is absent."
        )
    return (
        "No compiler manifest detected "
        "(pubspec.yaml, Cargo.toml, go.mod, package.json build script, pyproject.toml, setup.py). "
        "Gate 4 does not pass when the native build is skipped."
    )


def run_gate4(project_dir: str, build_cmd: Optional[str] = None) -> Tuple[bool, List[str]]:
    """Execute host compiler verification. No selected command is a failure."""
    if not os.path.isdir(project_dir):
        return False, [f"Project directory does not exist: {project_dir}"]

    effective_cmd = build_cmd or detect_build_command(project_dir)
    if not effective_cmd:
        return False, [_missing_build_reason(project_dir)]

    try:
        cmd_parts = split_command(effective_cmd)
    except ValueError as exc:
        return False, [f"Gate 4 could not parse the build command: {exc}"]

    exit_code, stdout, stderr, duration = execute_shell(cmd_parts, workdir=project_dir, timeout=300)
    if exit_code == 0:
        return True, []

    errors = [f"Gate 4 Host Compilation failed: '{effective_cmd}' exited with {exit_code} ({duration:.2f}s)"]
    snippet = (stdout + "\n" + stderr).strip().splitlines()[-10:]
    errors.extend(["  " + line for line in snippet])
    return False, errors

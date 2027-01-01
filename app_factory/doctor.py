"""Environment and toolchain health diagnosis for App Factory.

Supports the Top 10+ mainstream AI coding agents, core runtimes, and native compilers.
"""

import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor
from typing import Dict, List, Sequence, Tuple


# Top 10+ Mainstream Coding Agents / AI CLIs
AI_AGENT_SPECS = [
    ("Claude Code", "claude", "--version"),
    ("OpenAI Codex", "codex", "--version"),
    ("Hermes Agent", "hermes", "--version"),
    ("Cursor CLI", "cursor", "--version"),
    ("Muse", "muse", "--version"),
    ("Grok Bot / CLI", "grok", "--version"),
    ("GitHub Copilot CLI", "copilot", "--version"),
    ("Antigravity (agy)", "agy", "--version"),
    ("OpenCode", "opencode", "--version"),
    ("Aider", "aider", "--version"),
    ("Windsurf", "windsurf", "--version"),
    ("Devin CLI", "devin", "--version"),
]


def check_command(cmd: str, version_arg: str = "--version", timeout: float = 5) -> Tuple[bool, str]:
    """Check that a CLI runs its version command and exits 0."""
    path = shutil.which(cmd)
    if not path:
        return False, "Not found in PATH"
    try:
        res = subprocess.run(
            [cmd, version_arg],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return False, f"Timed out after {timeout}s ({path})"
    except OSError as exc:
        return False, f"Failed to execute ({exc})"
    output = (res.stdout or res.stderr or "").strip().splitlines()
    first_line = output[0][:60] if output else "no version output"
    if res.returncode != 0:
        return False, f"Exited {res.returncode}: {first_line}"
    return True, first_line


def check_special_agent(name: str, primary_cmd: str, version_arg: str = "--version") -> Tuple[bool, str]:
    """Check agent with fallbacks (e.g. grok-bot for grok, gh copilot for copilot)."""
    ok, desc = check_command(primary_cmd, version_arg)
    if ok:
        return True, desc

    # Fallbacks for specific agent variants
    if primary_cmd == "grok":
        for alt in ["grok-bot", "xurl"]:
            ok_alt, desc_alt = check_command(alt, version_arg)
            if ok_alt:
                return True, f"via {alt}: {desc_alt}"
    elif primary_cmd == "copilot":
        # check gh copilot extension
        gh_path = shutil.which("gh")
        if gh_path:
            try:
                res = subprocess.run(["gh", "copilot", "--version"], capture_output=True, text=True, timeout=5)
                if res.returncode == 0:
                    first = res.stdout.strip().splitlines()[0] if res.stdout else "gh extension"
                    return True, f"via gh: {first[:60]}"
            except Exception:
                pass

    if desc != "Not found in PATH":
        return False, desc
    return False, "Not found in PATH"


def _check_named(spec: Sequence[str]) -> Tuple[str, bool, str]:
    name, cmd, version_arg = spec
    ok, desc = check_special_agent(name, cmd, version_arg)
    return name, ok, desc


def run_doctor() -> Dict[str, List[Tuple[str, bool, str]]]:
    """Run toolchain checks concurrently. Version probes that hang are failures."""
    groups = [
        ("Core Runtimes", [
            ("Git", "git", "--version"),
            ("Python 3", "python3", "--version"),
            ("Node.js", "node", "--version"),
        ]),
        ("Top AI Coding Agents", list(AI_AGENT_SPECS)),
        ("Native Compilers & SDKs", [
            ("Xcode CLI (xcodebuild)", "xcodebuild", "-version"),
            ("Flutter SDK", "flutter", "--version"),
            ("Rust (cargo)", "cargo", "--version"),
            ("Go (go)", "go", "version"),
        ]),
    ]
    report: Dict[str, List[Tuple[str, bool, str]]] = {}
    with ThreadPoolExecutor(max_workers=8) as pool:
        pending = []
        for category, specs in groups:
            pending.append((category, [pool.submit(_check_named, spec) for spec in specs]))
        for category, futures in pending:
            report[category] = [item.result() for item in futures]
    return report


def print_doctor_report(report: Dict[str, List[Tuple[str, bool, str]]]) -> bool:
    """Print the formatted report to stdout. Returns True if basic requirements pass."""
    all_ok = True
    print("\n🏭 App Factory Toolchain Doctor\n" + "=" * 55)
    for category, checks in report.items():
        print(f"\n[{category}]")
        installed_count = sum(1 for _, ok, _ in checks if ok)
        total_count = len(checks)
        print(f"  Status: {installed_count}/{total_count} available")
        for name, ok, desc in checks:
            status = "✓" if ok else "·"
            print(f"  {status} {name:<26} : {desc}")
            if not ok and category == "Core Runtimes":
                all_ok = False
    print("\n" + "=" * 55)
    if all_ok:
        print("✓ All essential runtime dependencies are satisfied!\n")
    else:
        print("⚠ Some essential core dependencies are missing.\n")
    return all_ok

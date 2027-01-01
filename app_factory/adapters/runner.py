"""Subprocess execution adapter with verifiable exit codes.

Commands are argument lists. This module does not invoke a shell.
"""

import os
import shlex
import subprocess
import time
from typing import Dict, List, Optional, Tuple


def split_command(command: str) -> List[str]:
    """Split a command string without invoking a shell."""
    parts = shlex.split(command, posix=(os.name != "nt"))
    if not parts:
        raise ValueError("Command is empty")
    return parts


def execute_shell(
    cmd: List[str],
    workdir: Optional[str] = None,
    env: Optional[Dict[str, str]] = None,
    timeout: int = 300,
) -> Tuple[int, str, str, float]:
    """Execute a command locally and return exit code, stdout, stderr, duration.

    `env`, when set, overlays the current environment. PATH is kept.
    """
    start_time = time.time()
    run_env = None
    if env is not None:
        run_env = os.environ.copy()
        run_env.update(env)
    try:
        proc = subprocess.run(
            cmd,
            cwd=workdir,
            env=run_env,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        duration = time.time() - start_time
        return proc.returncode, proc.stdout, proc.stderr, duration
    except subprocess.TimeoutExpired as e:
        duration = time.time() - start_time
        stdout = e.stdout.decode() if isinstance(e.stdout, bytes) else (e.stdout or "")
        stderr = e.stderr.decode() if isinstance(e.stderr, bytes) else (e.stderr or "")
        return -1, stdout, stderr + f"\n[TIMEOUT] Command timed out after {timeout}s", duration
    except Exception as e:
        duration = time.time() - start_time
        return -2, "", str(e), duration

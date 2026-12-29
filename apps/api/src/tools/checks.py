"""
Runs the project's tests.

This is not a sandbox. The tests, and the code the model wrote, run on this computer
with your rights. What is limited: the time, and the environment, which holds no keys.
"""

import asyncio
import os
import shlex
import signal
import sys
from dataclasses import dataclass
from pathlib import Path

from src.schemas import TestResult

KEPT = ("PATH", "HOME", "USER", "LANG", "LC_ALL", "TMPDIR", "VIRTUAL_ENV", "SYSTEMROOT")
MAX_LOG = 20_000


@dataclass
class Check:
    result: TestResult
    log: str


def _command(path: Path, repo: Path, files: list[str], given: str | None) -> list[str] | None:
    if given:
        return shlex.split(given)
    if not any(Path(file).name.startswith("test_") and file.endswith(".py") for file in files):
        return None
    # The project's own environment has what its tests import. A worktree does not.
    own = [repo / name / "bin" / "python" for name in (".venv", "venv")]
    python = next((str(candidate) for candidate in own if candidate.exists()), sys.executable)
    return [python, "-m", "pytest", "-q", "-p", "no:cacheprovider"]


async def run_tests(path: Path, repo: Path, files: list[str], given: str | None, timeout: int) -> Check:
    command = _command(path, repo, files, given)
    if not command:
        return Check("none", "No tests were run: no Python tests were found and no test command was given.")
    env = {name: os.environ[name] for name in KEPT if name in os.environ} | {"PYTHONDONTWRITEBYTECODE": "1"}
    shown = f"$ {shlex.join(command)}\n"
    try:
        process = await asyncio.create_subprocess_exec(
            *command,
            cwd=path,
            env=env,
            start_new_session=True,
            stdin=asyncio.subprocess.DEVNULL,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
        )
    except OSError as error:
        return Check("failed", f"{shown}{error}")
    try:
        out, _ = await asyncio.wait_for(process.communicate(), timeout)
    except TimeoutError:
        return Check("failed", f"{shown}stopped after {timeout} second{'s' if timeout != 1 else ''}")
    finally:
        if process.returncode is None:  # too slow, or the run was cancelled: stop it and what it started
            os.killpg(process.pid, signal.SIGKILL)
            await process.wait()
    text = out.decode(errors="replace")
    log = shown + (text if len(text) <= MAX_LOG else "(start left out)\n" + text[-MAX_LOG:])
    if process.returncode == 5 and "pytest" in command:  # pytest found nothing to run
        return Check("none", log)
    return Check("passed" if process.returncode == 0 else "failed", log)

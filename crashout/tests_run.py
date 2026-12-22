"""Runs the tests of a project and says how they ended."""
import os
import shutil
import signal
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

WINDOWS = os.name == 'nt'


@dataclass
class Result:
    """How a run ended."""
    passed: bool
    seconds: float
    output: str


def run(command: list[str], folder: Path, limit: float | None) -> Result:
    """Run the tests. Tests that never end count as failed."""
    # ----- on Windows "npm" is really "npm.cmd", which only which() knows
    program = shutil.which(command[0])
    if not program:
        raise ValueError(f'there is no program {command[0]}')
    start = time.monotonic()
    process = subprocess.Popen(
        [program, *command[1:]], cwd=folder, stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        start_new_session=not WINDOWS)
    try:
        output, _ = process.communicate(timeout=limit)
    except subprocess.TimeoutExpired:
        stop(process)
        output, _ = process.communicate()
        return Result(False, time.monotonic() - start, 'It never ended.')
    except KeyboardInterrupt:
        stop(process)
        raise
    return Result(process.returncode == 0, time.monotonic() - start,
                  output.decode('utf-8', 'replace'))


def stop(process: subprocess.Popen) -> None:
    """Stop a program and everything it started."""
    if WINDOWS:
        subprocess.run(['taskkill', '/T', '/F', '/PID', str(process.pid)],
                       capture_output=True)
    else:
        os.killpg(process.pid, signal.SIGKILL)

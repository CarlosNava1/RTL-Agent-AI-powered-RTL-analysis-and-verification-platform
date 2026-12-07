
from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
import time

from pathlib import Path
from typing import Sequence


def _validate_defines(
    defines: dict[str, str | int | None] | None,
) -> list[str]:
    arguments = []

    for name, value in (defines or {}).items():
        if not re.fullmatch(r"[a-zA-Z_][a-zA-Z0-9_]*", str(name)):
            raise ValueError(f"Invalid macro name: {name}")

        if value is None:
            arguments.append(f"-D{name}")
        else:
            value = str(value)
            if "\n" in value or "\r" in value:
                raise ValueError(f"Invalid macro value: {name}")
            arguments.append(f"-D{name}={value}")

    return arguments


def run_verilator_lint_files(
    source_files: Sequence[str | Path],
    top_module: str | None = None,
    include_dirs: Sequence[str | Path] | None = None,
    defines: dict[str, str | int | None] | None = None,
    timeout: int = 30,
) -> dict:
    """Run Verilator lint on a complete multi-file RTL design."""

    if not source_files:
        raise ValueError("At least one RTL source file is required.")

    if not isinstance(timeout, int) or timeout <= 0:
        raise ValueError("Timeout must be a positive integer.")

    if top_module is not None and not re.fullmatch(
        r"[a-zA-Z_][a-zA-Z0-9_$]*", top_module
    ):
        raise ValueError(f"Invalid top module name: {top_module}")

    verilator = shutil.which("verilator")
    if verilator is None:
        return {
            "success": False,
            "status": "simulator_unavailable",
            "output": "Verilator executable was not found.",
            "returncode": None,
            "duration_seconds": 0.0,
            "source_files": [],
        }

    resolved_sources = []
    seen = set()

    for source in source_files:
        path = Path(source).expanduser().resolve()

        if not path.exists():
            raise FileNotFoundError(f"RTL source not found: {path}")
        if not path.is_file():
            raise ValueError(f"RTL source is not a file: {path}")
        if path.suffix.lower() not in {".v", ".sv"}:
            raise ValueError(f"Unsupported RTL extension: {path.suffix}")
        if str(path) in seen:
            raise ValueError(f"Duplicate RTL source: {path}")

        seen.add(str(path))
        resolved_sources.append(path)

    resolved_include_dirs = []

    for directory in include_dirs or []:
        path = Path(directory).expanduser().resolve()
        if not path.is_dir():
            raise ValueError(f"Include directory not found: {path}")
        resolved_include_dirs.append(path)

    command = [
        verilator,
        "--lint-only",
        "--Wall",
        "--Wno-fatal",
    ]

    if top_module:
        command.extend(["--top-module", top_module])

    for directory in resolved_include_dirs:
        command.append(f"-I{directory}")

    command.extend(_validate_defines(defines))
    command.extend(str(path) for path in resolved_sources)

    started = time.monotonic()

    try:
        process = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )

        duration = time.monotonic() - started
        output = (process.stdout or "") + (process.stderr or "")

        return {
            "success": process.returncode == 0,
            "status": "passed" if process.returncode == 0 else "lint_failed",
            "output": output,
            "stdout": process.stdout or "",
            "stderr": process.stderr or "",
            "returncode": process.returncode,
            "duration_seconds": duration,
            "source_files": [str(path) for path in resolved_sources],
            "include_dirs": [str(path) for path in resolved_include_dirs],
            "top_module": top_module,
            "defines": defines or {},
            "command": command,
        }

    except subprocess.TimeoutExpired as error:
        duration = time.monotonic() - started
        stdout = error.stdout or ""
        stderr = error.stderr or ""

        if isinstance(stdout, bytes):
            stdout = stdout.decode(errors="replace")
        if isinstance(stderr, bytes):
            stderr = stderr.decode(errors="replace")

        return {
            "success": False,
            "status": "lint_timeout",
            "output": f"{stdout}\n{stderr}".strip(),
            "stdout": stdout,
            "stderr": stderr,
            "returncode": None,
            "duration_seconds": duration,
            "source_files": [str(path) for path in resolved_sources],
            "include_dirs": [str(path) for path in resolved_include_dirs],
            "top_module": top_module,
            "defines": defines or {},
            "command": command,
        }


def run_verilator_lint(
    rtl_code: str,
    top_module: str | None = None,
    timeout: int = 30,
) -> dict:
    """Run lint on an inline RTL source string."""

    if not rtl_code or not rtl_code.strip():
        raise ValueError("RTL source cannot be empty.")

    with tempfile.TemporaryDirectory(prefix="rtl_agent_lint_") as temp:
        temp_dir = Path(temp)
        source = temp_dir / "design.sv"
        source.write_text(rtl_code, encoding="utf-8")

        return run_verilator_lint_files(
            source_files=[source],
            top_module=top_module,
            timeout=timeout,
        )

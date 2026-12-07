
from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
import time

from pathlib import Path
from typing import Sequence


def _detect_pass_marker(output: str) -> bool:
    return bool(
        re.search(r"\bPASS\b", output, re.IGNORECASE)
    )


def _detect_failure_marker(output: str) -> bool:
    return bool(
        re.search(
            r"\b(FAIL|FATAL|ERROR)\b|%Error",
            output,
            re.IGNORECASE,
        )
    )


def _get_module_name(code: str) -> str | None:
    match = re.search(
        r"\bmodule\s+([a-zA-Z_][a-zA-Z0-9_$]*)",
        code,
    )
    return match.group(1) if match else None


def _validate_defines(defines: dict | None) -> list[str]:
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


def _build_result(
    *,
    compile_success: bool = False,
    execution_success: bool = False,
    verification_passed: bool = False,
    status: str = "error",
    compile_stdout: str = "",
    compile_stderr: str = "",
    simulation_stdout: str = "",
    simulation_stderr: str = "",
    compile_returncode: int | None = None,
    simulation_returncode: int | None = None,
    compile_timeout: bool = False,
    simulation_timeout: bool = False,
    compile_duration: float = 0.0,
    simulation_duration: float = 0.0,
    source_files: list[str] | None = None,
    include_dirs: list[str] | None = None,
    defines: dict | None = None,
) -> dict:

    output = (
        "=== VERILATOR COMPILATION ===\n"
        + compile_stdout
        + compile_stderr
        + "\n=== VERILATOR SIMULATION ===\n"
        + simulation_stdout
        + simulation_stderr
    )

    return {
        "success": verification_passed,
        "compile_success": compile_success,
        "execution_success": execution_success,
        "verification_passed": verification_passed,
        "status": status,
        "returncode": simulation_returncode,
        "compile_returncode": compile_returncode,
        "simulation_returncode": simulation_returncode,
        "compile_stdout": compile_stdout,
        "compile_stderr": compile_stderr,
        "simulation_stdout": simulation_stdout,
        "simulation_stderr": simulation_stderr,
        "output": output,
        "compile_timeout": compile_timeout,
        "simulation_timeout": simulation_timeout,
        "compile_duration": compile_duration,
        "simulation_duration": simulation_duration,
        "source_files": source_files or [],
        "include_dirs": include_dirs or [],
        "defines": defines or {},
    }


def run_verilator_files(
    source_files: Sequence[str | Path],
    testbench: str,
    include_dirs: Sequence[str | Path] | None = None,
    defines: dict[str, str | int | None] | None = None,
    timeout: int = 30,
) -> dict:
    """
    Compile and simulate multiple Verilog/SystemVerilog files with Verilator.

    The testbench is provided as an inline SystemVerilog string.

    Verification is successful only when:
    - Compilation succeeds.
    - Simulation exits with return code 0.
    - An explicit PASS marker is printed.
    - No FAIL/FATAL/ERROR marker is detected.
    """

    if not source_files:
        raise ValueError("At least one RTL source file is required")

    if not testbench or not testbench.strip():
        raise ValueError("Testbench cannot be empty")

    if not isinstance(timeout, int) or timeout <= 0:
        raise ValueError("Timeout must be a positive integer")

    verilator = shutil.which("verilator")

    if verilator is None:
        return _build_result(status="simulator_unavailable")

    resolved_sources = []
    seen_sources = set()

    for source in source_files:
        path = Path(source).expanduser().resolve()

        if not path.exists():
            raise FileNotFoundError(f"RTL source not found: {path}")

        if not path.is_file():
            raise ValueError(f"RTL source is not a file: {path}")

        if path.suffix.lower() not in {".v", ".sv"}:
            raise ValueError(
                f"Unsupported RTL source extension: {path.suffix}"
            )

        if str(path) in seen_sources:
            raise ValueError(f"Duplicate RTL source: {path}")

        seen_sources.add(str(path))
        resolved_sources.append(path)

    resolved_include_dirs = []

    for directory in include_dirs or []:
        path = Path(directory).expanduser().resolve()

        if not path.exists() or not path.is_dir():
            raise ValueError(f"Include directory not found: {path}")

        resolved_include_dirs.append(path)

    top_module = _get_module_name(testbench)

    if not top_module:
        raise ValueError("Could not detect testbench module name")

    define_arguments = _validate_defines(defines)

    compile_stdout = ""
    compile_stderr = ""
    simulation_stdout = ""
    simulation_stderr = ""

    compile_returncode = None
    simulation_returncode = None

    compile_duration = 0.0
    simulation_duration = 0.0

    compile_success = False
    execution_success = False
    verification_passed = False

    compile_timeout = False
    simulation_timeout = False

    with tempfile.TemporaryDirectory(
        prefix="rtl_agent_verilator_multi_"
    ) as temporary_directory:

        temp_dir = Path(temporary_directory)
        testbench_path = temp_dir / "testbench.sv"
        build_dir = temp_dir / "obj_dir"

        testbench_path.write_text(
            testbench,
            encoding="utf-8",
        )

        command = [
            verilator,
            "--binary",
            "-j",
            "0",
            "--timing",
            "--Wall",
            "--Wno-fatal",
            "--top-module",
            top_module,
            "--Mdir",
            str(build_dir),
        ]

        for directory in resolved_include_dirs:
            command.append(f"-I{directory}")

        command.extend(define_arguments)

        command.extend(str(path) for path in resolved_sources)
        command.append(str(testbench_path))

        compile_start = time.monotonic()

        try:
            compile_process = subprocess.run(
                command,
                capture_output=True,
                text=True,
                timeout=timeout,
                check=False,
            )

            compile_duration = time.monotonic() - compile_start

            compile_stdout = compile_process.stdout
            compile_stderr = compile_process.stderr
            compile_returncode = compile_process.returncode

            compile_success = compile_returncode == 0

        except subprocess.TimeoutExpired as error:
            compile_duration = time.monotonic() - compile_start
            compile_timeout = True

            compile_stdout = (
                error.stdout.decode(errors="replace")
                if isinstance(error.stdout, bytes)
                else error.stdout or ""
            )

            compile_stderr = (
                error.stderr.decode(errors="replace")
                if isinstance(error.stderr, bytes)
                else error.stderr or ""
            )

            return _build_result(
                status="compile_timeout",
                compile_stdout=compile_stdout,
                compile_stderr=compile_stderr,
                compile_timeout=True,
                compile_duration=compile_duration,
                source_files=[str(path) for path in resolved_sources],
                include_dirs=[
                    str(path) for path in resolved_include_dirs
                ],
                defines=defines,
            )

        if not compile_success:
            return _build_result(
                status="compile_failed",
                compile_stdout=compile_stdout,
                compile_stderr=compile_stderr,
                compile_returncode=compile_returncode,
                compile_duration=compile_duration,
                source_files=[str(path) for path in resolved_sources],
                include_dirs=[
                    str(path) for path in resolved_include_dirs
                ],
                defines=defines,
            )

        executable = build_dir / f"V{top_module}"

        if not executable.exists():
            return _build_result(
                status="executable_not_found",
                compile_success=True,
                compile_stdout=compile_stdout,
                compile_stderr=compile_stderr,
                compile_returncode=compile_returncode,
                compile_duration=compile_duration,
                source_files=[str(path) for path in resolved_sources],
                include_dirs=[
                    str(path) for path in resolved_include_dirs
                ],
                defines=defines,
            )

        simulation_start = time.monotonic()

        try:
            simulation_process = subprocess.run(
                [str(executable)],
                capture_output=True,
                text=True,
                timeout=timeout,
                check=False,
            )

            simulation_duration = time.monotonic() - simulation_start

            simulation_stdout = simulation_process.stdout
            simulation_stderr = simulation_process.stderr
            simulation_returncode = simulation_process.returncode

            execution_success = simulation_returncode == 0

        except subprocess.TimeoutExpired as error:
            simulation_duration = time.monotonic() - simulation_start
            simulation_timeout = True

            simulation_stdout = (
                error.stdout.decode(errors="replace")
                if isinstance(error.stdout, bytes)
                else error.stdout or ""
            )

            simulation_stderr = (
                error.stderr.decode(errors="replace")
                if isinstance(error.stderr, bytes)
                else error.stderr or ""
            )

            return _build_result(
                status="simulation_timeout",
                compile_success=True,
                compile_stdout=compile_stdout,
                compile_stderr=compile_stderr,
                simulation_stdout=simulation_stdout,
                simulation_stderr=simulation_stderr,
                compile_returncode=compile_returncode,
                simulation_timeout=True,
                compile_duration=compile_duration,
                simulation_duration=simulation_duration,
                source_files=[str(path) for path in resolved_sources],
                include_dirs=[
                    str(path) for path in resolved_include_dirs
                ],
                defines=defines,
            )

        simulation_output = (
            simulation_stdout + "\n" + simulation_stderr
        )

        has_pass = _detect_pass_marker(simulation_output)
        has_failure = _detect_failure_marker(simulation_output)

        verification_passed = (
            execution_success
            and has_pass
            and not has_failure
        )

        if verification_passed:
            status = "passed"
        elif not execution_success:
            status = "simulation_failed"
        else:
            status = "verification_inconclusive"

        return _build_result(
            compile_success=True,
            execution_success=execution_success,
            verification_passed=verification_passed,
            status=status,
            compile_stdout=compile_stdout,
            compile_stderr=compile_stderr,
            simulation_stdout=simulation_stdout,
            simulation_stderr=simulation_stderr,
            compile_returncode=compile_returncode,
            simulation_returncode=simulation_returncode,
            compile_duration=compile_duration,
            simulation_duration=simulation_duration,
            source_files=[str(path) for path in resolved_sources],
            include_dirs=[
                str(path) for path in resolved_include_dirs
            ],
            defines=defines,
        )

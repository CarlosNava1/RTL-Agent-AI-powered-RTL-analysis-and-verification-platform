from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
import time

from pathlib import Path
from typing import Sequence

from src.tools.iverilog import (
    _build_result,
    _detect_failure_marker,
    _detect_pass_marker,
    get_module_name,
)


def run_iverilog_files(
    source_files: Sequence[str | Path],
    testbench: str,
    include_dirs: Sequence[str | Path] | None = None,
    defines: dict[str, str | int | None] | None = None,
    timeout: int = 30,
) -> dict:
    """
    Compile and simulate a multi-file Verilog/SystemVerilog design.

    The original RTL files are passed individually to Icarus.
    No source concatenation or modification is performed.
    """

    start_time = time.monotonic()

    # ---------------------------------------------------------
    # Validate inputs
    # ---------------------------------------------------------

    if not isinstance(source_files, (list, tuple)) or not source_files:
        return _build_result(
            status="invalid_rtl",
            output="At least one RTL source file is required.",
        )

    if not isinstance(testbench, str) or not testbench.strip():
        return _build_result(
            status="invalid_testbench",
            output="Testbench source is empty.",
        )

    if (
        isinstance(timeout, bool)
        or not isinstance(timeout, (int, float))
        or timeout <= 0
    ):
        return _build_result(
            status="invalid_timeout",
            output="Timeout must be a positive number.",
        )

    resolved_sources = []

    for source in source_files:
        try:
            path = Path(source).expanduser().resolve()
        except (TypeError, OSError) as exc:
            return _build_result(
                status="invalid_rtl_path",
                output=f"Invalid RTL source path: {exc}",
            )

        if not path.exists() or not path.is_file():
            return _build_result(
                status="rtl_file_not_found",
                output=f"RTL source file does not exist: {path}",
            )

        if path.suffix.lower() not in {".v", ".sv"}:
            return _build_result(
                status="unsupported_rtl_extension",
                output=(
                    f"Unsupported RTL extension: {path.suffix}. "
                    "Expected .v or .sv."
                ),
            )

        if path in resolved_sources:
            return _build_result(
                status="duplicate_rtl_file",
                output=f"RTL source was provided more than once: {path}",
            )

        resolved_sources.append(path)

    resolved_include_dirs = []

    for directory in include_dirs or []:
        try:
            path = Path(directory).expanduser().resolve()
        except (TypeError, OSError) as exc:
            return _build_result(
                status="invalid_include_dir",
                output=f"Invalid include directory: {exc}",
            )

        if not path.exists() or not path.is_dir():
            return _build_result(
                status="include_dir_not_found",
                output=f"Include directory does not exist: {path}",
            )

        resolved_include_dirs.append(path)

    defines = defines or {}

    if not isinstance(defines, dict):
        return _build_result(
            status="invalid_defines",
            output="Defines must be provided as a dictionary.",
        )

    validated_defines = {}

    for name, value in defines.items():
        if not isinstance(name, str) or not re.fullmatch(
            r"[A-Za-z_][A-Za-z0-9_]*", name
        ):
            return _build_result(
                status="invalid_defines",
                output=f"Invalid macro name: {name!r}",
            )

        if value is None:
            validated_defines[name] = None
        elif isinstance(value, (str, int)) and not isinstance(value, bool):
            value = str(value)

            if "\n" in value or "\r" in value:
                return _build_result(
                    status="invalid_defines",
                    output=f"Invalid newline in macro value: {name}",
                )

            validated_defines[name] = value
        else:
            return _build_result(
                status="invalid_defines",
                output=f"Invalid value for macro: {name}",
            )

    tb_module = get_module_name(testbench)

    if not tb_module:
        return _build_result(
            status="testbench_module_not_found",
            output="Could not identify testbench module.",
        )

    # ---------------------------------------------------------
    # Find Icarus
    # ---------------------------------------------------------

    iverilog_path = shutil.which("iverilog")
    vvp_path = shutil.which("vvp")

    if not iverilog_path:
        return _build_result(
            status="compiler_not_found",
            output="Icarus Verilog compiler (iverilog) not found.",
        )

    if not vvp_path:
        return _build_result(
            status="simulator_not_found",
            output="Icarus Verilog runtime (vvp) not found.",
        )

    # ---------------------------------------------------------
    # Build compiler command
    # ---------------------------------------------------------

    with tempfile.TemporaryDirectory(
        prefix="rtl_agent_iverilog_multi_"
    ) as temp_dir:

        workspace = Path(temp_dir)
        tb_file = workspace / "testbench.sv"
        executable = workspace / "simulation.out"

        tb_file.write_text(
            testbench.rstrip() + "\n",
            encoding="utf-8",
        )

        compile_command = [
            iverilog_path,
            "-g2012",
            "-Wall",
            "-s",
            tb_module,
        ]

        for directory in resolved_include_dirs:
            compile_command.extend(["-I", str(directory)])

        for name, value in validated_defines.items():
            macro = name if value is None else f"{name}={value}"
            compile_command.extend(["-D", macro])

        compile_command.extend([
            "-o",
            str(executable),
        ])

        compile_command.extend(str(path) for path in resolved_sources)
        compile_command.append(str(tb_file))

        # -----------------------------------------------------
        # Compilation
        # -----------------------------------------------------

        compile_start = time.monotonic()

        try:
            compilation = subprocess.run(
                compile_command,
                capture_output=True,
                text=True,
                errors="replace",
                timeout=timeout,
                cwd=workspace,
                check=False,
            )

        except subprocess.TimeoutExpired as exc:
            stdout = exc.stdout or ""
            stderr = exc.stderr or ""

            if isinstance(stdout, bytes):
                stdout = stdout.decode(errors="replace")

            if isinstance(stderr, bytes):
                stderr = stderr.decode(errors="replace")

            return _build_result(
                status="compilation_timeout",
                output=(
                    stdout
                    + stderr
                    + "\nIcarus multi-file compilation timed out."
                ),
                compile_stdout=stdout,
                compile_stderr=stderr,
                timed_out=True,
                timeout_phase="compilation",
                compile_duration_seconds=time.monotonic() - compile_start,
            )

        except OSError as exc:
            return _build_result(
                status="compilation_error",
                output=f"Could not execute iverilog: {exc}",
            )

        compile_duration = time.monotonic() - compile_start
        compile_stdout = compilation.stdout or ""
        compile_stderr = compilation.stderr or ""
        compile_output = compile_stdout + compile_stderr

        if compilation.returncode != 0:
            return _build_result(
                status="compilation_failed",
                output=compile_output,
                compile_stdout=compile_stdout,
                compile_stderr=compile_stderr,
                compile_returncode=compilation.returncode,
                compile_duration_seconds=compile_duration,
            )

        # -----------------------------------------------------
        # Simulation
        # -----------------------------------------------------

        simulation_start = time.monotonic()

        try:
            simulation = subprocess.run(
                [vvp_path, str(executable)],
                capture_output=True,
                text=True,
                errors="replace",
                timeout=timeout,
                cwd=workspace,
                check=False,
            )

        except subprocess.TimeoutExpired as exc:
            stdout = exc.stdout or ""
            stderr = exc.stderr or ""

            if isinstance(stdout, bytes):
                stdout = stdout.decode(errors="replace")

            if isinstance(stderr, bytes):
                stderr = stderr.decode(errors="replace")

            return _build_result(
                compile_success=True,
                status="simulation_timeout",
                output=compile_output + stdout + stderr,
                compile_stdout=compile_stdout,
                compile_stderr=compile_stderr,
                compile_returncode=compilation.returncode,
                simulation_stdout=stdout,
                simulation_stderr=stderr,
                timed_out=True,
                timeout_phase="simulation",
                compile_duration_seconds=compile_duration,
                simulation_duration_seconds=(
                    time.monotonic() - simulation_start
                ),
            )

        except OSError as exc:
            return _build_result(
                compile_success=True,
                status="simulation_error",
                output=compile_output + f"\nCould not execute vvp: {exc}",
                compile_stdout=compile_stdout,
                compile_stderr=compile_stderr,
                compile_returncode=compilation.returncode,
                compile_duration_seconds=compile_duration,
            )

        simulation_duration = time.monotonic() - simulation_start
        simulation_stdout = simulation.stdout or ""
        simulation_stderr = simulation.stderr or ""
        simulation_output = simulation_stdout + simulation_stderr

        # -----------------------------------------------------
        # Verification result
        # -----------------------------------------------------

        pass_marker = _detect_pass_marker(simulation_output)
        failure_marker = _detect_failure_marker(simulation_output)

        execution_success = (
            simulation.returncode == 0
            and not failure_marker
        )

        verification_passed = (
            execution_success
            and pass_marker
        )

        if not execution_success:
            status = "simulation_failed"
        elif verification_passed:
            status = "passed"
        else:
            status = "completed_without_pass_marker"

        total_duration = time.monotonic() - start_time

        output = (
            "=== RTL SOURCES ===\n"
            + "\n".join(str(path) for path in resolved_sources)
            + "\n=== COMPILATION ===\n"
            + compile_output
            + "\n=== SIMULATION ===\n"
            + simulation_output
        )

        result = _build_result(
            compile_success=True,
            simulation_success=verification_passed,
            verification_passed=verification_passed,
            status=status,
            output=output,
            compile_stdout=compile_stdout,
            compile_stderr=compile_stderr,
            simulation_stdout=simulation_stdout,
            simulation_stderr=simulation_stderr,
            compile_returncode=compilation.returncode,
            simulation_returncode=simulation.returncode,
            compile_duration_seconds=compile_duration,
            simulation_duration_seconds=simulation_duration,
            pass_marker_found=pass_marker,
            failure_marker_found=failure_marker,
        )

        result["total_duration_seconds"] = round(total_duration, 6)
        result["source_files"] = [str(path) for path in resolved_sources]
        result["include_dirs"] = [
            str(path) for path in resolved_include_dirs
        ]
        result["defines"] = validated_defines

        return result

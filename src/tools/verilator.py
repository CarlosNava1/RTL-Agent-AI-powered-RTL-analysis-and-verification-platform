
import re
import shutil
import subprocess
import tempfile
import time

from pathlib import Path
from typing import Optional


def _as_text(value) -> str:
    """Convert subprocess output to text safely."""
    if value is None:
        return ""

    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")

    return str(value)


def _detect_pass_marker(output: str) -> bool:
    """Detect explicit success markers printed by the testbench."""
    patterns = [
        r"\bPASS\b",
        r"\bTEST\s+PASSED\b",
        r"\bALL\s+TESTS\s+PASSED\b",
    ]

    return any(
        re.search(pattern, output, re.IGNORECASE)
        for pattern in patterns
    )


def _detect_failure_marker(output: str) -> bool:
    """Detect explicit failure markers printed by the testbench."""
    patterns = [
        r"\bFAIL(?:ED)?\b",
        r"\bFATAL\b",
        r"\bERROR\b",
    ]

    return any(
        re.search(pattern, output, re.IGNORECASE)
        for pattern in patterns
    )


def _build_result(
    *,
    status: str,
    output: str = "",
    returncode: int = -1,
    compile_success: bool = False,
    simulation_success: bool = False,
    execution_success: bool = False,
    verification_passed: bool = False,
    timed_out: bool = False,
    timeout_phase: Optional[str] = None,
    compile_stdout: str = "",
    compile_stderr: str = "",
    simulation_stdout: str = "",
    simulation_stderr: str = "",
    compile_returncode: Optional[int] = None,
    simulation_returncode: Optional[int] = None,
    compile_duration_seconds: float = 0.0,
    simulation_duration_seconds: float = 0.0,
) -> dict:
    """Build a consistent result while preserving the legacy fields."""

    return {
        # Backwards-compatible fields
        "success": verification_passed if simulation_success else compile_success,
        "returncode": returncode,
        "output": output,

        # Detailed execution information
        "status": status,
        "compile_success": compile_success,
        "simulation_success": simulation_success,
        "execution_success": execution_success,
        "verification_passed": verification_passed,

        # Timeout information
        "timed_out": timed_out,
        "timeout_phase": timeout_phase,

        # Compilation information
        "compile_stdout": compile_stdout,
        "compile_stderr": compile_stderr,
        "compile_returncode": compile_returncode,
        "compile_duration_seconds": compile_duration_seconds,

        # Simulation information
        "simulation_stdout": simulation_stdout,
        "simulation_stderr": simulation_stderr,
        "simulation_returncode": simulation_returncode,
        "simulation_duration_seconds": simulation_duration_seconds,

        # Testbench markers
        "pass_marker_found": _detect_pass_marker(
            simulation_stdout + "\n" + simulation_stderr
        ),
        "failure_marker_found": _detect_failure_marker(
            simulation_stdout + "\n" + simulation_stderr
        ),
    }


def run_verilator(
    rtl_code: str,
    top_module: str = "counter",
    testbench: Optional[str] = None,
    timeout: int = 30,
) -> dict:
    """
    Run Verilator in lint or simulation mode.

    Lint mode:
        run_verilator(rtl_code, top_module="counter")

    Simulation mode:
        run_verilator(
            rtl_code,
            top_module="tb_counter",
            testbench=testbench_code,
        )

    In simulation mode, top_module must identify the testbench's
    top-level module.

    The testbench must print an explicit PASS marker for the
    verification_passed field to become True.
    """

    start_time = time.monotonic()

    # ---------------------------------------------------------
    # Input validation
    # ---------------------------------------------------------

    if not isinstance(rtl_code, str) or not rtl_code.strip():
        return _build_result(
            status="invalid_rtl",
            output="ERROR: RTL code is empty or invalid.",
        )

    if testbench is not None:
        if not isinstance(testbench, str) or not testbench.strip():
            return _build_result(
                status="invalid_testbench",
                output="ERROR: Testbench is empty or invalid.",
            )

    if (
        not isinstance(top_module, str)
        or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_$]*", top_module)
    ):
        return _build_result(
            status="invalid_top_module",
            output="ERROR: Invalid top module name.",
        )

    if (
        not isinstance(timeout, int)
        or isinstance(timeout, bool)
        or timeout <= 0
    ):
        return _build_result(
            status="invalid_timeout",
            output="ERROR: Timeout must be a positive integer.",
        )

    # ---------------------------------------------------------
    # Check Verilator installation
    # ---------------------------------------------------------

    verilator_path = shutil.which("verilator")

    if verilator_path is None:
        return _build_result(
            status="verilator_not_found",
            output="ERROR: Verilator is not installed or not in PATH.",
        )

    # ---------------------------------------------------------
    # Create temporary workspace
    # ---------------------------------------------------------

    with tempfile.TemporaryDirectory(prefix="rtl_verilator_") as temp_dir:

        workspace = Path(temp_dir)

        rtl_file = workspace / "rtl.sv"
        rtl_file.write_text(rtl_code.rstrip() + "\n", encoding="utf-8")

        object_dir = workspace / "obj_dir"

        # -----------------------------------------------------
        # LINT MODE
        # -----------------------------------------------------

        if testbench is None:

            command = [
                verilator_path,
                "--lint-only",
                "--Wall",
                "--Wno-fatal",
                "--top-module",
                top_module,
                str(rtl_file),
            ]

            phase_start = time.monotonic()

            try:
                result = subprocess.run(
                    command,
                    capture_output=True,
                    text=True,
                    timeout=timeout,
                    cwd=workspace,
                    check=False,
                )

            except subprocess.TimeoutExpired as exc:
                stdout = _as_text(exc.stdout)
                stderr = _as_text(exc.stderr)

                return _build_result(
                    status="lint_timeout",
                    output=stdout + stderr + "\nERROR: Verilator lint timed out.",
                    timed_out=True,
                    timeout_phase="lint",
                    compile_stdout=stdout,
                    compile_stderr=stderr,
                    compile_duration_seconds=time.monotonic() - phase_start,
                )

            except OSError as exc:
                return _build_result(
                    status="lint_execution_error",
                    output=f"ERROR: Could not execute Verilator: {exc}",
                )

            duration = time.monotonic() - phase_start
            output = result.stdout + result.stderr

            return _build_result(
                status="lint_passed" if result.returncode == 0 else "lint_failed",
                output=output,
                returncode=result.returncode,
                compile_success=result.returncode == 0,
                compile_returncode=result.returncode,
                compile_stdout=result.stdout,
                compile_stderr=result.stderr,
                compile_duration_seconds=duration,
            )

        # -----------------------------------------------------
        # SIMULATION MODE
        # -----------------------------------------------------

        testbench_file = workspace / "testbench.sv"
        testbench_file.write_text(
            testbench.rstrip() + "\n",
            encoding="utf-8",
        )

        command = [
            verilator_path,
            "--binary",
            "-j",
            "0",
            "--timing",
            "--Wall",
            "--Wno-fatal",
            "--top-module",
            top_module,
            "--Mdir",
            str(object_dir),
            str(rtl_file),
            str(testbench_file),
        ]

        # -----------------------------------------------------
        # Compile
        # -----------------------------------------------------

        compile_start = time.monotonic()

        try:
            compilation = subprocess.run(
                command,
                capture_output=True,
                text=True,
                timeout=timeout,
                cwd=workspace,
                check=False,
            )

        except subprocess.TimeoutExpired as exc:
            stdout = _as_text(exc.stdout)
            stderr = _as_text(exc.stderr)

            return _build_result(
                status="compilation_timeout",
                output=stdout + stderr + "\nERROR: Verilator compilation timed out.",
                timed_out=True,
                timeout_phase="compilation",
                compile_stdout=stdout,
                compile_stderr=stderr,
                compile_duration_seconds=time.monotonic() - compile_start,
            )

        except OSError as exc:
            return _build_result(
                status="compilation_execution_error",
                output=f"ERROR: Could not execute Verilator: {exc}",
            )

        compile_duration = time.monotonic() - compile_start
        compile_output = compilation.stdout + compilation.stderr

        if compilation.returncode != 0:
            return _build_result(
                status="compilation_failed",
                output=compile_output,
                returncode=compilation.returncode,
                compile_returncode=compilation.returncode,
                compile_stdout=compilation.stdout,
                compile_stderr=compilation.stderr,
                compile_duration_seconds=compile_duration,
            )

        # -----------------------------------------------------
        # Locate generated executable
        # -----------------------------------------------------

        executable = object_dir / f"V{top_module}"

        if not executable.is_file():
            return _build_result(
                status="binary_not_found",
                output=(
                    compile_output
                    + "\nERROR: Verilator compilation succeeded "
                    "but the simulation binary was not found."
                ),
                returncode=compilation.returncode,
                compile_success=True,
                compile_returncode=compilation.returncode,
                compile_stdout=compilation.stdout,
                compile_stderr=compilation.stderr,
                compile_duration_seconds=compile_duration,
            )

        # -----------------------------------------------------
        # Execute simulation
        # -----------------------------------------------------

        simulation_start = time.monotonic()

        try:
            simulation = subprocess.run(
                [str(executable)],
                capture_output=True,
                text=True,
                timeout=timeout,
                cwd=workspace,
                check=False,
            )

        except subprocess.TimeoutExpired as exc:
            stdout = _as_text(exc.stdout)
            stderr = _as_text(exc.stderr)

            simulation_duration = time.monotonic() - simulation_start

            return _build_result(
                status="simulation_timeout",
                output=(
                    compile_output
                    + stdout
                    + stderr
                    + "\nERROR: Verilator simulation timed out."
                ),
                returncode=-1,
                compile_success=True,
                timed_out=True,
                timeout_phase="simulation",
                compile_returncode=compilation.returncode,
                compile_stdout=compilation.stdout,
                compile_stderr=compilation.stderr,
                compile_duration_seconds=compile_duration,
                simulation_stdout=stdout,
                simulation_stderr=stderr,
                simulation_duration_seconds=simulation_duration,
            )

        except OSError as exc:
            return _build_result(
                status="simulation_execution_error",
                output=compile_output + f"\nERROR: Could not execute binary: {exc}",
                compile_success=True,
                compile_returncode=compilation.returncode,
                compile_stdout=compilation.stdout,
                compile_stderr=compilation.stderr,
                compile_duration_seconds=compile_duration,
            )

        simulation_duration = time.monotonic() - simulation_start

        simulation_output = (
            simulation.stdout + simulation.stderr
        )

        pass_found = _detect_pass_marker(simulation_output)
        failure_found = _detect_failure_marker(simulation_output)

        execution_success = (
            simulation.returncode == 0
            and not failure_found
        )

        verification_passed = (
            execution_success
            and pass_found
        )

        if verification_passed:
            status = "passed"
        elif simulation.returncode != 0:
            status = "simulation_failed"
        elif failure_found:
            status = "failure_marker_detected"
        else:
            status = "completed_without_pass_marker"

        combined_output = (
            "=== COMPILATION ===\n"
            + compile_output
            + "\n=== SIMULATION ===\n"
            + simulation_output
        )

        return _build_result(
            status=status,
            output=combined_output,
            returncode=simulation.returncode,
            compile_success=True,
            simulation_success=verification_passed,
            execution_success=execution_success,
            verification_passed=verification_passed,
            compile_returncode=compilation.returncode,
            simulation_returncode=simulation.returncode,
            compile_stdout=compilation.stdout,
            compile_stderr=compilation.stderr,
            compile_duration_seconds=compile_duration,
            simulation_stdout=simulation.stdout,
            simulation_stderr=simulation.stderr,
        )

import re
import shutil
import subprocess
import tempfile
import time

from pathlib import Path
from typing import Optional


# ============================================================
# Parsing utilities
# ============================================================

def _remove_comments(code: str) -> str:
    """Remove Verilog comments while preserving quoted strings."""

    result = []
    i = 0
    in_string = False

    while i < len(code):
        char = code[i]

        if char == '"' and (i == 0 or code[i - 1] != "\\"):
            in_string = not in_string
            result.append(char)
            i += 1
            continue

        if not in_string and code[i:i + 2] == "//":
            while i < len(code) and code[i] != "\n":
                result.append(" ")
                i += 1
            continue

        if not in_string and code[i:i + 2] == "/*":
            result.extend([" ", " "])
            i += 2

            while i < len(code) and code[i:i + 2] != "*/":
                result.append("\n" if code[i] == "\n" else " ")
                i += 1

            if i < len(code):
                result.extend([" ", " "])
                i += 2

            continue

        result.append(char)
        i += 1

    return "".join(result)


def get_module_name(code: str) -> Optional[str]:
    """Return the first module name found in Verilog/SystemVerilog."""

    clean_code = _remove_comments(code)

    match = re.search(
        r"\bmodule\s+(?:(?:automatic|static)\s+)?([a-zA-Z_]\w*)",
        clean_code,
        re.IGNORECASE,
    )

    return match.group(1) if match else None


# ============================================================
# Result utilities
# ============================================================

def _build_result(
    *,
    compile_success: bool = False,
    simulation_success: bool = False,
    verification_passed: bool = False,
    status: str,
    output: str = "",
    compile_stdout: str = "",
    compile_stderr: str = "",
    simulation_stdout: str = "",
    simulation_stderr: str = "",
    compile_returncode: Optional[int] = None,
    simulation_returncode: Optional[int] = None,
    timed_out: bool = False,
    timeout_phase: Optional[str] = None,
    compile_duration_seconds: float = 0.0,
    simulation_duration_seconds: float = 0.0,
    pass_marker_found: bool = False,
    failure_marker_found: bool = False,
) -> dict:
    """Build a consistent result while preserving legacy keys."""

    return {
        # Legacy fields: preserve compatibility.
        "compile_success": compile_success,
        "simulation_success": simulation_success,
        "output": output,

        # Execution and verification are different concepts.
        "execution_success": (
            compile_success
            and simulation_returncode == 0
            and not timed_out
        ),
        "verification_passed": verification_passed,

        # Detailed status.
        "status": status,
        "timed_out": timed_out,
        "timeout_phase": timeout_phase,

        # Compiler information.
        "compile_returncode": compile_returncode,
        "compile_stdout": compile_stdout,
        "compile_stderr": compile_stderr,
        "compile_duration_seconds": round(
            compile_duration_seconds, 6
        ),

        # Simulation information.
        "simulation_returncode": simulation_returncode,
        "simulation_stdout": simulation_stdout,
        "simulation_stderr": simulation_stderr,
        "simulation_duration_seconds": round(
            simulation_duration_seconds, 6
        ),

        # Testbench outcome markers.
        "pass_marker_found": pass_marker_found,
        "failure_marker_found": failure_marker_found,
    }


# ============================================================
# Testbench outcome detection
# ============================================================

def _detect_pass_marker(output: str) -> bool:
    """
    Recognize common explicit PASS messages.

    Examples:
        PASS
        PASS: All tests passed
        TEST PASSED
        ALL TESTS PASSED
    """

    patterns = [
        r"(?im)^\s*PASS\s*$",
        r"(?im)^\s*PASS\s*[:!-]",
        r"(?im)^\s*TEST\s+PASSED\b",
        r"(?im)^\s*ALL\s+TESTS\s+PASSED\b",
    ]

    return any(
        re.search(pattern, output)
        for pattern in patterns
    )


def _detect_failure_marker(output: str) -> bool:
    """
    Detect explicit failure messages and simulator errors.
    """

    pattern = (
        r"\b(?:FAIL(?:ED)?|FATAL|ERROR)\b"
    )

    return re.search(
        pattern,
        output,
        re.IGNORECASE,
    ) is not None


# ============================================================
# Icarus Verilog execution
# ============================================================

def run_iverilog(
    rtl_code: str,
    testbench: str,
    timeout: int = 30,
) -> dict:
    """
    Compile and execute RTL plus testbench using Icarus Verilog.

    simulation_success:
        True only when the simulation exits successfully,
        contains an explicit PASS marker and has no failure marker.

    execution_success:
        True when compilation succeeds and the simulator exits
        with return code 0 without timing out.

    verification_passed:
        True only when execution succeeds and an explicit PASS
        marker is found without any failure marker.

    This distinction prevents a clean $finish from being confused
    with demonstrated verification success.
    """

    start_time = time.monotonic()

    # --------------------------------------------------------
    # Input validation
    # --------------------------------------------------------

    if not isinstance(timeout, (int, float)) or timeout <= 0:
        return _build_result(
            status="invalid_timeout",
            output="Timeout must be a positive number.",
        )

    if not isinstance(rtl_code, str) or not rtl_code.strip():
        return _build_result(
            status="invalid_rtl",
            output="RTL source is empty.",
        )

    if not isinstance(testbench, str) or not testbench.strip():
        return _build_result(
            status="invalid_testbench",
            output="Testbench source is empty.",
        )

    # --------------------------------------------------------
    # Module discovery
    # --------------------------------------------------------

    rtl_module = get_module_name(rtl_code)
    tb_module = get_module_name(testbench)

    if not rtl_module:
        return _build_result(
            status="rtl_module_not_found",
            output="Could not identify RTL module.",
        )

    if not tb_module:
        return _build_result(
            status="testbench_module_not_found",
            output="Could not identify testbench module.",
        )

    # --------------------------------------------------------
    # Tool discovery
    # --------------------------------------------------------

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

    # --------------------------------------------------------
    # Temporary workspace
    # --------------------------------------------------------

    with tempfile.TemporaryDirectory(
        prefix="rtl_agent_iverilog_"
    ) as temp_dir:

        temp_path = Path(temp_dir)

        rtl_file = temp_path / f"{rtl_module}.sv"
        tb_file = temp_path / f"{tb_module}.sv"
        executable = temp_path / "simulation.out"

        rtl_file.write_text(
            rtl_code.rstrip() + "\n",
            encoding="utf-8",
        )

        tb_file.write_text(
            testbench.rstrip() + "\n",
            encoding="utf-8",
        )

        # ----------------------------------------------------
        # Compilation
        # ----------------------------------------------------

        compile_command = [
            iverilog_path,
            "-g2012",
            "-Wall",
            "-s",
            tb_module,
            "-o",
            str(executable),
            str(rtl_file),
            str(tb_file),
        ]

        compile_start = time.monotonic()

        try:
            compilation = subprocess.run(
                compile_command,
                capture_output=True,
                text=True,
                timeout=timeout,
                check=False,
            )

        except subprocess.TimeoutExpired as error:
            duration = time.monotonic() - compile_start

            stdout = error.stdout or ""
            stderr = error.stderr or ""

            if isinstance(stdout, bytes):
                stdout = stdout.decode(errors="replace")

            if isinstance(stderr, bytes):
                stderr = stderr.decode(errors="replace")

            return _build_result(
                status="compilation_timeout",
                output=(
                    "Icarus Verilog compilation timed out.\n"
                    + stdout
                    + stderr
                ),
                compile_stdout=stdout,
                compile_stderr=stderr,
                timed_out=True,
                timeout_phase="compilation",
                compile_duration_seconds=duration,
            )

        except OSError as error:
            return _build_result(
                status="compilation_error",
                output=f"Could not execute iverilog: {error}",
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

        # ----------------------------------------------------
        # Simulation
        # ----------------------------------------------------

        simulation_command = [
            vvp_path,
            str(executable),
        ]

        simulation_start = time.monotonic()

        try:
            simulation = subprocess.run(
                simulation_command,
                capture_output=True,
                text=True,
                timeout=timeout,
                check=False,
            )

        except subprocess.TimeoutExpired as error:
            duration = time.monotonic() - simulation_start

            stdout = error.stdout or ""
            stderr = error.stderr or ""

            if isinstance(stdout, bytes):
                stdout = stdout.decode(errors="replace")

            if isinstance(stderr, bytes):
                stderr = stderr.decode(errors="replace")

            simulation_output = stdout + stderr

            return _build_result(
                compile_success=True,
                status="simulation_timeout",
                output=compile_output + simulation_output,
                compile_stdout=compile_stdout,
                compile_stderr=compile_stderr,
                compile_returncode=compilation.returncode,
                simulation_stdout=stdout,
                simulation_stderr=stderr,
                timed_out=True,
                timeout_phase="simulation",
                compile_duration_seconds=compile_duration,
                simulation_duration_seconds=duration,
            )

        except OSError as error:
            return _build_result(
                compile_success=True,
                status="simulation_error",
                output=(
                    compile_output
                    + f"\nCould not execute vvp: {error}"
                ),
                compile_stdout=compile_stdout,
                compile_stderr=compile_stderr,
                compile_returncode=compilation.returncode,
                compile_duration_seconds=compile_duration,
            )

        simulation_duration = (
            time.monotonic() - simulation_start
        )

        simulation_stdout = simulation.stdout or ""
        simulation_stderr = simulation.stderr or ""

        simulation_output = (
            simulation_stdout + simulation_stderr
        )

        # ----------------------------------------------------
        # Outcome analysis
        # ----------------------------------------------------

        pass_marker = _detect_pass_marker(
            simulation_output
        )

        failure_marker = _detect_failure_marker(
            simulation_output
        )

        execution_success = (
            simulation.returncode == 0
            and not failure_marker
        )

        verification_passed = (
            execution_success
            and pass_marker
        )

        # Keep legacy simulation_success strict:
        # it means the testbench explicitly passed.
        simulation_success = verification_passed

        if not execution_success:
            status = "simulation_failed"

        elif verification_passed:
            status = "passed"

        else:
            status = "completed_without_pass_marker"

        total_duration = time.monotonic() - start_time

        output = (
            compile_output
            + simulation_output
        )

        result = _build_result(
            compile_success=True,
            simulation_success=simulation_success,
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

        result["total_duration_seconds"] = round(
            total_duration, 6
        )

        return result

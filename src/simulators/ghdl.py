
import re
import shutil
import subprocess
import tempfile
import time

from pathlib import Path

from src.simulators.base import BaseSimulator
from src.simulators.result import SimulationResult


class GHDLSimulator(BaseSimulator):
    """GHDL adapter for VHDL analysis, elaboration and simulation."""

    name = "ghdl"

    # Safety limit for testbenches that do not stop themselves.
    DEFAULT_STOP_TIME = "1ms"

    @staticmethod
    def _remove_comments(code: str) -> str:
        """Remove VHDL comments while preserving quoted strings."""
        result = []
        in_string = False
        i = 0

        while i < len(code):
            char = code[i]

            if char == '"':
                result.append(char)

                if in_string and i + 1 < len(code) and code[i + 1] == '"':
                    result.append('"')
                    i += 2
                    continue

                in_string = not in_string
                i += 1
                continue

            if (
                not in_string
                and char == "-"
                and i + 1 < len(code)
                and code[i + 1] == "-"
            ):
                while i < len(code) and code[i] != "\n":
                    i += 1
                continue

            result.append(char)
            i += 1

        return "".join(result)

    @classmethod
    def get_entity_name(cls, code: str) -> str | None:
        """Extract the first VHDL entity declaration."""
        clean_code = cls._remove_comments(code)

        match = re.search(
            r"\bentity\s+([a-zA-Z][a-zA-Z0-9_]*)\s+is\b",
            clean_code,
            re.IGNORECASE,
        )

        return match.group(1) if match else None

    @staticmethod
    def _detect_pass_marker(output: str) -> bool:
        patterns = (
            r"\bPASS\b",
            r"\bTEST\s+PASSED\b",
            r"\bALL\s+TESTS\s+PASSED\b",
        )

        return any(
            re.search(pattern, output, re.IGNORECASE)
            for pattern in patterns
        )

    @staticmethod
    def _detect_failure_marker(output: str) -> bool:
        patterns = (
            r"\bFAIL(?:ED)?\b",
            r"\bFATAL\b",
            r"\bASSERTION\s+ERROR\b",
            r"\bASSERTION\s+FAILURE\b",
        )

        return any(
            re.search(pattern, output, re.IGNORECASE)
            for pattern in patterns
        )

    @staticmethod
    def _normalise_output(value) -> str:
        if value is None:
            return ""

        if isinstance(value, bytes):
            return value.decode("utf-8", errors="replace")

        return str(value)

    def is_available(self) -> bool:
        return shutil.which("ghdl") is not None

    def _result(
        self,
        status: str,
        output: str = "",
        **kwargs,
    ) -> SimulationResult:
        return SimulationResult(
            simulator=self.name,
            status=status,
            output=output,
            **kwargs,
        )

    def simulate(
        self,
        rtl_code: str,
        testbench: str,
        timeout: int = 30,
    ) -> SimulationResult:

        total_start = time.perf_counter()

        if not isinstance(rtl_code, str) or not rtl_code.strip():
            return self._result(
                "invalid_rtl",
                "RTL code must be a non-empty string.",
            )

        if not isinstance(testbench, str) or not testbench.strip():
            return self._result(
                "invalid_testbench",
                "Testbench must be a non-empty string.",
            )

        if (
            isinstance(timeout, bool)
            or not isinstance(timeout, (int, float))
            or timeout <= 0
        ):
            return self._result(
                "invalid_timeout",
                "Timeout must be a positive number.",
            )

        if not self.is_available():
            return self._result(
                "simulator_not_found",
                "GHDL executable was not found in PATH.",
            )

        top_entity = self.get_entity_name(testbench)

        if not top_entity:
            return self._result(
                "testbench_entity_not_found",
                "Could not identify a VHDL testbench entity.",
            )

        compile_stdout = []
        compile_stderr = []
        simulation_stdout = ""
        simulation_stderr = ""

        compile_duration = 0.0
        simulation_duration = 0.0

        compile_returncode = None
        simulation_returncode = None

        timed_out = False
        timeout_phase = None
        compile_success = False

        def run_command(command):
            return subprocess.run(
                command,
                cwd=workdir,
                capture_output=True,
                text=True,
                errors="replace",
                timeout=timeout,
                check=False,
            )

        with tempfile.TemporaryDirectory(
            prefix="rtl_agent_ghdl_"
        ) as temp_dir:

            workdir = Path(temp_dir)

            rtl_path = workdir / "rtl.vhd"
            testbench_path = workdir / "testbench.vhd"

            rtl_path.write_text(rtl_code, encoding="utf-8")
            testbench_path.write_text(testbench, encoding="utf-8")

            compile_commands = [
                [
                    "ghdl",
                    "-a",
                    "--std=08",
                    rtl_path.name,
                ],
                [
                    "ghdl",
                    "-a",
                    "--std=08",
                    testbench_path.name,
                ],
                [
                    "ghdl",
                    "-e",
                    "--std=08",
                    top_entity,
                ],
            ]

            compile_start = time.perf_counter()

            for command in compile_commands:
                try:
                    process = run_command(command)

                except subprocess.TimeoutExpired as exc:
                    timed_out = True
                    timeout_phase = "compilation"

                    compile_stdout.append(
                        self._normalise_output(exc.stdout)
                    )
                    compile_stderr.append(
                        self._normalise_output(exc.stderr)
                    )

                    compile_duration = (
                        time.perf_counter() - compile_start
                    )

                    return self._result(
                        "compilation_timeout",
                        output=(
                            "\n".join(compile_stdout)
                            + "\n"
                            + "\n".join(compile_stderr)
                        ),
                        compile_success=False,
                        timed_out=True,
                        timeout_phase=timeout_phase,
                        compile_duration_seconds=compile_duration,
                        total_duration_seconds=(
                            time.perf_counter() - total_start
                        ),
                        compile_stdout="\n".join(compile_stdout),
                        compile_stderr="\n".join(compile_stderr),
                    )

                compile_stdout.append(process.stdout or "")
                compile_stderr.append(process.stderr or "")

                if process.returncode != 0:
                    compile_duration = (
                        time.perf_counter() - compile_start
                    )

                    return self._result(
                        "compilation_failed",
                        output=(
                            "\n".join(compile_stdout)
                            + "\n"
                            + "\n".join(compile_stderr)
                        ),
                        compile_success=False,
                        compile_returncode=process.returncode,
                        compile_duration_seconds=compile_duration,
                        total_duration_seconds=(
                            time.perf_counter() - total_start
                        ),
                        compile_stdout="\n".join(compile_stdout),
                        compile_stderr="\n".join(compile_stderr),
                    )

            compile_duration = time.perf_counter() - compile_start
            compile_success = True
            compile_returncode = 0

            simulation_start = time.perf_counter()

            try:
                process = run_command(
                    [
                        "ghdl",
                        "-r",
                        "--std=08",
                        top_entity,
                        f"--stop-time={self.DEFAULT_STOP_TIME}",
                        "--assert-level=error",
                    ]
                )

                simulation_returncode = process.returncode
                simulation_stdout = process.stdout or ""
                simulation_stderr = process.stderr or ""

            except subprocess.TimeoutExpired as exc:
                timed_out = True
                timeout_phase = "simulation"

                simulation_stdout = self._normalise_output(
                    exc.stdout
                )
                simulation_stderr = self._normalise_output(
                    exc.stderr
                )

            simulation_duration = (
                time.perf_counter() - simulation_start
            )

        combined_output = (
            "\n".join(compile_stdout)
            + "\n"
            + "\n".join(compile_stderr)
            + "\n"
            + simulation_stdout
            + "\n"
            + simulation_stderr
        )

        pass_marker = self._detect_pass_marker(combined_output)
        failure_marker = self._detect_failure_marker(combined_output)

        execution_success = (
            compile_success
            and not timed_out
            and simulation_returncode == 0
            and not failure_marker
        )

        verification_passed = (
            execution_success and pass_marker
        )

        if timed_out:
            status = "simulation_timeout"
        elif failure_marker:
            status = "failure_marker_detected"
        elif simulation_returncode != 0:
            status = "simulation_failed"
        elif verification_passed:
            status = "passed"
        else:
            status = "completed_without_pass_marker"

        return self._result(
            status,
            output=combined_output,
            compile_success=compile_success,
            simulation_success=verification_passed,
            execution_success=execution_success,
            verification_passed=verification_passed,
            compile_returncode=compile_returncode,
            simulation_returncode=simulation_returncode,
            compile_duration_seconds=compile_duration,
            simulation_duration_seconds=simulation_duration,
            total_duration_seconds=(
                time.perf_counter() - total_start
            ),
            timed_out=timed_out,
            timeout_phase=timeout_phase,
            pass_marker_found=pass_marker,
            failure_marker_found=failure_marker,
            compile_stdout="\n".join(compile_stdout),
            compile_stderr="\n".join(compile_stderr),
            simulation_stdout=simulation_stdout,
            simulation_stderr=simulation_stderr,
        )

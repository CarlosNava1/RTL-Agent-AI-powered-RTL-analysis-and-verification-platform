import re
import shutil

from pathlib import Path
from typing import Sequence

from src.simulators.base import BaseSimulator
from src.simulators.result import SimulationResult
from src.tools.iverilog import run_iverilog
from src.tools.iverilog_multifile import run_iverilog_files


class IcarusSimulator(BaseSimulator):
    name = "icarus"

    def is_available(self) -> bool:
        return (
            shutil.which("iverilog") is not None
            and shutil.which("vvp") is not None
        )

    @staticmethod
    def _to_simulation_result(raw: dict) -> SimulationResult:
        output = raw.get("output", "")

        return SimulationResult(
            simulator="icarus",
            status=raw.get("status", "unknown"),
            compile_success=raw.get("compile_success", False),
            simulation_success=raw.get(
                "verification_passed", False
            ),
            execution_success=raw.get(
                "execution_success", False
            ),
            verification_passed=raw.get(
                "verification_passed", False
            ),
            output=output,
            compile_returncode=raw.get("compile_returncode"),
            simulation_returncode=raw.get("simulation_returncode"),
            compile_duration_seconds=raw.get(
                "compile_duration_seconds",
                raw.get("compile_duration", 0.0),
            ),
            simulation_duration_seconds=raw.get(
                "simulation_duration_seconds",
                raw.get("simulation_duration", 0.0),
            ),
            total_duration_seconds=(
                raw.get("compile_duration_seconds",
                        raw.get("compile_duration", 0.0))
                + raw.get("simulation_duration_seconds",
                          raw.get("simulation_duration", 0.0))
            ),
            timed_out=(
                raw.get("timed_out", False)
                or raw.get("compile_timeout", False)
                or raw.get("simulation_timeout", False)
            ),
            timeout_phase=(
                "compilation"
                if raw.get("compile_timeout")
                else (
                    "simulation"
                    if raw.get("simulation_timeout")
                    else None
                )
            ),
            pass_marker_found=bool(
                re.search(r"\bPASS\b", output, re.IGNORECASE)
            ),
            failure_marker_found=bool(
                re.search(
                    r"\b(FAIL|FATAL|ERROR)\b",
                    output,
                    re.IGNORECASE,
                )
            ),
            compile_stdout=raw.get("compile_stdout", ""),
            compile_stderr=raw.get("compile_stderr", ""),
            simulation_stdout=raw.get("simulation_stdout", ""),
            simulation_stderr=raw.get("simulation_stderr", ""),
        )

    def simulate(
        self,
        rtl_code: str,
        testbench: str,
        timeout: int = 30,
    ) -> SimulationResult:
        raw = run_iverilog(
            rtl_code=rtl_code,
            testbench=testbench,
            timeout=timeout,
        )

        return self._to_simulation_result(raw)

    def simulate_files(
        self,
        source_files: Sequence[str | Path],
        testbench: str,
        timeout: int = 30,
        include_dirs: Sequence[str | Path] | None = None,
        defines: dict | None = None,
    ) -> SimulationResult:
        raw = run_iverilog_files(
            source_files=source_files,
            testbench=testbench,
            include_dirs=include_dirs,
            defines=defines,
            timeout=timeout,
        )

        return self._to_simulation_result(raw)

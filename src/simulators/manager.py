from pathlib import Path
from typing import Sequence

from src.hdl.language_detector import (
    HDLLanguage,
    detect_hdl_language,
)

from src.simulators.registry import (
    SimulatorRegistry,
    create_default_registry,
)

from src.simulators.result import SimulationResult


class SimulationManager:
    """Select and execute an RTL simulation engine."""

    def __init__(
        self,
        registry: SimulatorRegistry | None = None,
    ):
        self.registry = registry or create_default_registry()

    def _select_simulator(
        self,
        requested: str,
        language: HDLLanguage | None = None,
    ):
        requested = requested.lower().strip()

        if requested == "auto":
            if language == HDLLanguage.VHDL:
                candidates = ("ghdl",)
            elif language in (
                HDLLanguage.VERILOG,
                HDLLanguage.SYSTEMVERILOG,
            ):
                candidates = ("icarus", "verilator")
            else:
                return None

            for name in candidates:
                if name in self.registry.names():
                    simulator = self.registry.get(name)

                    if simulator.is_available():
                        return simulator

            return None

        if requested not in self.registry.names():
            raise ValueError(
                f"Unsupported simulator: {requested}"
            )

        simulator = self.registry.get(requested)

        if not simulator.is_available():
            raise RuntimeError(
                f"Simulator '{requested}' is not installed "
                "or unavailable."
            )

        return simulator

    @staticmethod
    def _language_error(
        detection,
        status: str,
        message: str,
    ) -> dict:
        return SimulationResult(
            simulator="none",
            status=status,
            output=message,
            hdl_language=detection.language.value,
            language_confidence=detection.confidence,
            language_evidence=detection.evidence,
        ).to_dict()

    @staticmethod
    def _add_detection_metadata(
        result: dict,
        detection,
    ) -> dict:
        if detection is not None:
            result["hdl_language"] = detection.language.value
            result["language_confidence"] = detection.confidence
            result["language_evidence"] = list(
                detection.evidence
            )

        return result

    def _handle_selection(
        self,
        requested: str,
        language: HDLLanguage | None,
        detection=None,
    ):
        try:
            selected = self._select_simulator(
                requested=requested,
                language=language,
            )
        except ValueError as exc:
            return None, SimulationResult(
                simulator=requested,
                status="unsupported_simulator",
                output=str(exc),
            ).to_dict()

        except RuntimeError as exc:
            return None, SimulationResult(
                simulator=requested,
                status="simulator_not_available",
                output=str(exc),
            ).to_dict()

        if selected is None:
            result = SimulationResult(
                simulator="none",
                status="no_simulator_available",
                output=(
                    "No available simulator supports "
                    f"the detected language: {language.value}."
                ),
                hdl_language=(
                    language.value if language else None
                ),
                language_confidence=(
                    detection.confidence if detection else None
                ),
                language_evidence=(
                    detection.evidence if detection else ()
                ),
            ).to_dict()

            return None, result

        return selected, None

    def run(
        self,
        rtl_code: str,
        testbench: str,
        simulator: str = "auto",
        timeout: int = 30,
    ) -> dict:
        requested = simulator.lower().strip()
        detection = None
        language = None

        if requested == "auto":
            detection = detect_hdl_language(
                rtl_code=rtl_code,
                testbench=testbench,
            )
            language = detection.language

            if language == HDLLanguage.UNKNOWN:
                return self._language_error(
                    detection,
                    "unknown_hdl_language",
                    "Could not identify the HDL language.",
                )

            if language == HDLLanguage.MIXED:
                return self._language_error(
                    detection,
                    "mixed_hdl_languages",
                    "Automatic mixed-language simulation "
                    "is not supported.",
                )

        selected, error_result = self._handle_selection(
            requested,
            language,
            detection,
        )

        if error_result is not None:
            return error_result

        result = selected.simulate(
            rtl_code=rtl_code,
            testbench=testbench,
            timeout=timeout,
        )

        return self._add_detection_metadata(
            result.to_dict(),
            detection,
        )

    def run_files(
        self,
        source_files: Sequence[str | Path],
        testbench: str,
        simulator: str = "auto",
        timeout: int = 30,
        include_dirs: Sequence[str | Path] | None = None,
        defines: dict | None = None,
    ) -> dict:
        """Run a design made of multiple RTL source files."""

        if not source_files:
            return SimulationResult(
                simulator="none",
                status="invalid_source_files",
                output="At least one RTL source file is required.",
            ).to_dict()

        if not testbench or not testbench.strip():
            return SimulationResult(
                simulator="none",
                status="invalid_testbench",
                output="Testbench cannot be empty.",
            ).to_dict()

        try:
            resolved_sources = [
                Path(source).expanduser().resolve()
                for source in source_files
            ]

            contents = []

            for path in resolved_sources:
                if not path.is_file():
                    raise FileNotFoundError(
                        f"RTL source not found: {path}"
                    )

                contents.append(
                    path.read_text(encoding="utf-8")
                )

            combined_rtl = "\n\n".join(contents)

        except (OSError, UnicodeError, ValueError) as exc:
            return SimulationResult(
                simulator="none",
                status="source_read_failed",
                output=str(exc),
            ).to_dict()

        requested = simulator.lower().strip()
        detection = None
        language = None

        if requested == "auto":
            detection = detect_hdl_language(
                rtl_code=combined_rtl,
                testbench=testbench,
            )
            language = detection.language

            if language == HDLLanguage.UNKNOWN:
                return self._language_error(
                    detection,
                    "unknown_hdl_language",
                    "Could not identify the HDL language.",
                )

            if language == HDLLanguage.MIXED:
                return self._language_error(
                    detection,
                    "mixed_hdl_languages",
                    "Automatic mixed-language simulation "
                    "is not supported.",
                )

        selected, error_result = self._handle_selection(
            requested,
            language,
            detection,
        )

        if error_result is not None:
            return error_result

        try:
            result = selected.simulate_files(
                source_files=resolved_sources,
                testbench=testbench,
                timeout=timeout,
                include_dirs=include_dirs,
                defines=defines,
            )
        except Exception as exc:
            result = SimulationResult(
                simulator=selected.name,
                status="simulation_error",
                output=str(exc),
            )

        result_dict = result.to_dict()
        result_dict["source_files"] = [
            str(path) for path in resolved_sources
        ]

        return self._add_detection_metadata(
            result_dict,
            detection,
        )


def run_simulation(
    rtl_code: str,
    testbench: str,
    simulator: str = "auto",
    timeout: int = 30,
) -> dict:
    manager = SimulationManager()

    return manager.run(
        rtl_code=rtl_code,
        testbench=testbench,
        simulator=simulator,
        timeout=timeout,
    )


def run_simulation_files(
    source_files: Sequence[str | Path],
    testbench: str,
    simulator: str = "auto",
    timeout: int = 30,
    include_dirs: Sequence[str | Path] | None = None,
    defines: dict | None = None,
) -> dict:
    manager = SimulationManager()

    return manager.run_files(
        source_files=source_files,
        testbench=testbench,
        simulator=simulator,
        timeout=timeout,
        include_dirs=include_dirs,
        defines=defines,
    )

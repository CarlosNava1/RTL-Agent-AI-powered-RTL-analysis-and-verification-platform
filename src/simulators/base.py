from abc import ABC, abstractmethod
from pathlib import Path
from typing import Sequence

from src.simulators.result import SimulationResult


class BaseSimulator(ABC):
    """Common interface for RTL simulation engines."""

    name: str

    @abstractmethod
    def is_available(self) -> bool:
        raise NotImplementedError

    @abstractmethod
    def simulate(
        self,
        rtl_code: str,
        testbench: str,
        timeout: int = 30,
    ) -> SimulationResult:
        raise NotImplementedError

    def simulate_files(
        self,
        source_files: Sequence[str | Path],
        testbench: str,
        timeout: int = 30,
        include_dirs: Sequence[str | Path] | None = None,
        defines: dict | None = None,
    ) -> SimulationResult:
        """
        Default multi-file implementation.

        Simulators with native multi-file support should override this.
        The default concatenates source files in the supplied order.
        """

        if not source_files:
            return SimulationResult(
                simulator=self.name,
                status="invalid_source_files",
                output="At least one source file is required.",
            )

        if include_dirs or defines:
            return SimulationResult(
                simulator=self.name,
                status="unsupported_file_options",
                output=(
                    f"{self.name} does not support include_dirs "
                    "or defines through the default multi-file adapter."
                ),
            )

        try:
            contents = []

            for source in source_files:
                path = Path(source).expanduser().resolve()

                if not path.is_file():
                    raise FileNotFoundError(
                        f"RTL source not found: {path}"
                    )

                contents.append(
                    path.read_text(encoding="utf-8")
                )

            rtl_code = "\n\n".join(contents)

        except (OSError, UnicodeError, ValueError) as exc:
            return SimulationResult(
                simulator=self.name,
                status="source_read_failed",
                output=str(exc),
            )

        return self.simulate(
            rtl_code=rtl_code,
            testbench=testbench,
            timeout=timeout,
        )

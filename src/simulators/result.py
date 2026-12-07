
from dataclasses import asdict, dataclass
from typing import Optional


@dataclass
class SimulationResult:
    """Standardized result returned by every simulator."""

    simulator: str
    status: str

    compile_success: bool = False
    simulation_success: bool = False
    execution_success: bool = False
    verification_passed: bool = False

    output: str = ""

    compile_returncode: Optional[int] = None
    simulation_returncode: Optional[int] = None

    compile_duration_seconds: float = 0.0
    simulation_duration_seconds: float = 0.0
    total_duration_seconds: float = 0.0

    timed_out: bool = False
    timeout_phase: Optional[str] = None

    pass_marker_found: bool = False
    failure_marker_found: bool = False

    compile_stdout: str = ""
    compile_stderr: str = ""
    simulation_stdout: str = ""
    simulation_stderr: str = ""

    # HDL language detection metadata
    hdl_language: Optional[str] = None
    language_confidence: Optional[float] = None
    language_evidence: tuple[str, ...] = ()

    def to_dict(self) -> dict:
        """Return a serializable dictionary."""
        return asdict(self)

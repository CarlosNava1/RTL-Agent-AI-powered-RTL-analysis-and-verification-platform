
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from src.hdl.models import RTLDesign


SignalCategory = Literal["port", "signal"]
DependencySeverity = Literal["info", "warning"]


class SignalDependencyNode(BaseModel):
    """A declared signal or port in an RTL module."""

    model_config = ConfigDict(extra="forbid")

    qualified_name: str
    module_name: str
    signal_name: str

    category: SignalCategory
    direction: str | None = None
    data_type: str | None = None
    width: int | None = None


class SignalDependencyEdge(BaseModel):
    """A read-before-write dependency observed in one process."""

    model_config = ConfigDict(extra="forbid")

    source: str
    target: str

    module_name: str
    process_name: str
    process_kind: str


class SignalDriver(BaseModel):
    """A process that writes a declared signal."""

    model_config = ConfigDict(extra="forbid")

    signal: str
    module_name: str
    process_name: str
    process_kind: str


class SignalDependencyIssue(BaseModel):
    """A finding from static signal dependency analysis."""

    model_config = ConfigDict(extra="forbid")

    code: str
    severity: DependencySeverity
    message: str

    module_name: str | None = None
    signal_name: str | None = None
    process_names: list[str] = Field(default_factory=list)


class SignalDependencyReport(BaseModel):
    """Result of analyzing signal dependencies across RTL modules."""

    model_config = ConfigDict(extra="forbid")

    nodes: list[SignalDependencyNode] = Field(default_factory=list)
    edges: list[SignalDependencyEdge] = Field(default_factory=list)
    drivers: list[SignalDriver] = Field(default_factory=list)
    issues: list[SignalDependencyIssue] = Field(default_factory=list)

    unread_signals: list[str] = Field(default_factory=list)
    unused_signals: list[str] = Field(default_factory=list)
    multiple_driver_signals: list[str] = Field(default_factory=list)

    module_count: int = 0
    signal_count: int = 0
    dependency_count: int = 0

    @property
    def has_warnings(self) -> bool:
        return any(
            issue.severity == "warning"
            for issue in self.issues
        )

    def get_issues(
        self,
        severity: DependencySeverity | None = None,
    ) -> list[SignalDependencyIssue]:
        if severity is None:
            return list(self.issues)

        return [
            issue
            for issue in self.issues
            if issue.severity == severity
        ]

    def get_dependencies(
        self,
        qualified_name: str,
    ) -> list[SignalDependencyEdge]:
        """Return edges where the signal is the source or target."""
        return [
            edge
            for edge in self.edges
            if (
                edge.source == qualified_name
                or edge.target == qualified_name
            )
        ]

    def get_drivers(
        self,
        qualified_name: str,
    ) -> list[SignalDriver]:
        return [
            driver
            for driver in self.drivers
            if driver.signal == qualified_name
        ]


class SignalDependencyAnalyzer:
    """
    Build a conservative, module-local signal dependency graph.

    The analyzer consumes the read/write information already extracted
    into RTLProcess objects. It does not parse HDL source or depend on
    a particular frontend.

    Current limitations:
    - Dependencies are limited to individual modules.
    - Instance port connections are not yet treated as drivers.
    - Read/write accuracy depends on the frontend's AST extraction.
    - The graph is not a complete bit-level or timing-aware dataflow model.
    """

    def analyze(self, design: RTLDesign) -> SignalDependencyReport:
        report = SignalDependencyReport(
            module_count=len(design.modules),
        )

        for module in design.modules:
            self._analyze_module(module, report)

        report.signal_count = len(report.nodes)
        report.dependency_count = len(report.edges)

        return report

    def _analyze_module(self, module, report) -> None:
        declared: dict[str, SignalDependencyNode] = {}

        # Register module ports.
        for port in module.ports:
            node = SignalDependencyNode(
                qualified_name=f"{module.name}.{port.name}",
                module_name=module.name,
                signal_name=port.name,
                category="port",
                direction=port.direction,
                data_type=port.data_type,
                width=port.width,
            )

            declared[port.name] = node
            report.nodes.append(node)

        # Register internal signals.
        for signal in module.signals:
            node = SignalDependencyNode(
                qualified_name=f"{module.name}.{signal.name}",
                module_name=module.name,
                signal_name=signal.name,
                category="signal",
                data_type=signal.data_type,
                width=signal.width,
            )

            if signal.name in declared:
                report.issues.append(
                    SignalDependencyIssue(
                        code="duplicate_signal_declaration",
                        severity="warning",
                        module_name=module.name,
                        signal_name=signal.name,
                        message=(
                            f"Signal '{signal.name}' in module "
                            f"'{module.name}' is also declared as a port."
                        ),
                    )
                )
                continue

            declared[signal.name] = node
            report.nodes.append(node)

        read_by_signal: dict[str, set[str]] = {
            name: set()
            for name in declared
        }

        writers_by_signal: dict[str, dict[str, str]] = {
            name: {}
            for name in declared
        }

        edge_keys: set[tuple[str, str, str]] = set()

        for process_index, process in enumerate(module.processes):
            process_name = (
                process.name
                or f"{process.kind}_{process_index}"
            )

            # Keep only references to declared signals and ports.
            reads = {
                name
                for name in process.reads
                if name in declared
            }

            writes = {
                name
                for name in process.writes
                if name in declared
            }

            for name in reads:
                read_by_signal[name].add(process_name)

            for name in writes:
                writers_by_signal[name][process_name] = process.kind

                report.drivers.append(
                    SignalDriver(
                        signal=declared[name].qualified_name,
                        module_name=module.name,
                        process_name=process_name,
                        process_kind=process.kind,
                    )
                )

            # A read-to-write edge represents a dependency observed
            # within the same process. It does not imply timing order.
            for read_name in sorted(reads):
                for write_name in sorted(writes):
                    source = declared[read_name].qualified_name
                    target = declared[write_name].qualified_name

                    edge_key = (
                        source,
                        target,
                        process_name,
                    )

                    if edge_key in edge_keys:
                        continue

                    edge_keys.add(edge_key)

                    report.edges.append(
                        SignalDependencyEdge(
                            source=source,
                            target=target,
                            module_name=module.name,
                            process_name=process_name,
                            process_kind=process.kind,
                        )
                    )

        # Analyze internal signals only. Ports have interface-specific
        # semantics and need hierarchy-aware analysis.
        for signal in module.signals:
            qualified_name = declared.get(signal.name)

            if qualified_name is None:
                continue

            read_processes = read_by_signal[signal.name]
            writer_processes = writers_by_signal[signal.name]

            if not read_processes:
                report.unread_signals.append(
                    qualified_name.qualified_name
                )

            if not read_processes and not writer_processes:
                report.unused_signals.append(
                    qualified_name.qualified_name
                )

                report.issues.append(
                    SignalDependencyIssue(
                        code="unused_signal",
                        severity="warning",
                        module_name=module.name,
                        signal_name=signal.name,
                        message=(
                            f"Internal signal '{signal.name}' in module "
                            f"'{module.name}' is neither read nor written "
                            "by an extracted process."
                        ),
                    )
                )

            if len(writer_processes) > 1:
                qualified = qualified_name.qualified_name

                report.multiple_driver_signals.append(qualified)

                process_names = sorted(writer_processes)

                report.issues.append(
                    SignalDependencyIssue(
                        code="multiple_process_drivers",
                        severity="warning",
                        module_name=module.name,
                        signal_name=signal.name,
                        process_names=process_names,
                        message=(
                            f"Signal '{signal.name}' in module "
                            f"'{module.name}' is written by multiple "
                            f"processes: {', '.join(process_names)}."
                        ),
                    )
                )

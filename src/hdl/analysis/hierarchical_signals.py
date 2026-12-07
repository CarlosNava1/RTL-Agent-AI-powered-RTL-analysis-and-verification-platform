
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from src.hdl.analysis.hierarchy import HierarchyAnalyzer
from src.hdl.analysis.signal_dependencies import SignalDependencyAnalyzer
from src.hdl.models import RTLDesign, RTLModule


HierarchicalEdgeKind = Literal[
    "process_dependency",
    "port_connection",
]

AnalysisSeverity = Literal[
    "info",
    "warning",
    "error",
]


class HierarchicalSignalNode(BaseModel):
    """A signal or port at a specific hierarchy occurrence."""

    model_config = ConfigDict(extra="forbid")

    qualified_name: str
    hierarchy_path: str

    module_name: str
    signal_name: str

    category: Literal["port", "signal"]
    direction: str | None = None

    data_type: str | None = None
    width: int | None = None


class HierarchicalSignalEdge(BaseModel):
    """A dependency or connection between hierarchical signals."""

    model_config = ConfigDict(extra="forbid")

    source: str
    target: str

    relation: HierarchicalEdgeKind

    module_name: str | None = None
    process_name: str | None = None
    process_kind: str | None = None

    instance_path: str | None = None


class HierarchicalSignalIssue(BaseModel):
    """A limitation or structural finding from the analysis."""

    model_config = ConfigDict(extra="forbid")

    code: str
    severity: AnalysisSeverity
    message: str

    hierarchy_path: str | None = None
    module_name: str | None = None
    signal_name: str | None = None


class HierarchicalSignalReport(BaseModel):
    """Combined signal dependency graph across module instances."""

    model_config = ConfigDict(extra="forbid")

    top_module: str | None = None

    nodes: list[HierarchicalSignalNode] = Field(
        default_factory=list
    )

    edges: list[HierarchicalSignalEdge] = Field(
        default_factory=list
    )

    issues: list[HierarchicalSignalIssue] = Field(
        default_factory=list
    )

    module_occurrence_count: int = 0
    signal_count: int = 0
    dependency_count: int = 0
    port_connection_count: int = 0

    hierarchy_valid: bool = True

    @property
    def has_warnings(self) -> bool:
        return any(
            issue.severity == "warning"
            for issue in self.issues
        )

    @property
    def has_errors(self) -> bool:
        return any(
            issue.severity == "error"
            for issue in self.issues
        )

    def get_edges_for_signal(
        self,
        qualified_name: str,
    ) -> list[HierarchicalSignalEdge]:
        return [
            edge
            for edge in self.edges
            if (
                edge.source == qualified_name
                or edge.target == qualified_name
            )
        ]

    def get_node(
        self,
        qualified_name: str,
    ) -> HierarchicalSignalNode | None:
        for node in self.nodes:
            if node.qualified_name == qualified_name:
                return node

        return None

    def get_issues(
        self,
        severity: AnalysisSeverity | None = None,
    ) -> list[HierarchicalSignalIssue]:
        if severity is None:
            return list(self.issues)

        return [
            issue
            for issue in self.issues
            if issue.severity == severity
        ]


class HierarchicalSignalAnalyzer:
    """
    Analyze signal dependencies across an elaborated RTL hierarchy.

    Combines:
    - Module-local process dependencies.
    - Parent-to-child input connections.
    - Child-to-parent output connections.
    - Bidirectional inout connections.

    Port expressions are currently resolved only when they consist
    of a simple HDL identifier.

    This is structural connectivity analysis, not complete
    bit-level or behavioral dataflow analysis.
    """

    IDENTIFIER_PATTERN = re.compile(
        r"^[A-Za-z_][A-Za-z0-9_$]*$"
    )

    def __init__(self) -> None:
        self.hierarchy_analyzer = HierarchyAnalyzer()
        self.dependency_analyzer = SignalDependencyAnalyzer()

    def analyze(
        self,
        design: RTLDesign,
    ) -> HierarchicalSignalReport:
        report = HierarchicalSignalReport(
            top_module=design.top_module,
        )

        hierarchy = self.hierarchy_analyzer.analyze(design)

        report.hierarchy_valid = hierarchy.is_valid

        for issue in hierarchy.issues:
            report.issues.append(
                HierarchicalSignalIssue(
                    code=f"hierarchy_{issue.code}",
                    severity=issue.severity,
                    message=issue.message,
                    hierarchy_path=issue.path,
                    module_name=issue.module_name,
                )
            )

        if hierarchy.root is None:
            return report

        module_groups: dict[str, list[RTLModule]] = {}

        for module in design.modules:
            module_groups.setdefault(module.name, []).append(module)

        module_map = {
            name: definitions[0]
            for name, definitions in module_groups.items()
            if len(definitions) == 1
        }

        dependency_report = self.dependency_analyzer.analyze(
            design
        )

        declared_by_module = self._build_declared_signal_map(
            module_map
        )

        node_keys: set[str] = set()
        edge_keys: set[tuple[str, str, str, str | None]] = set()

        self._visit_hierarchy(
            hierarchy_node=hierarchy.root,
            module_map=module_map,
            declared_by_module=declared_by_module,
            dependency_report=dependency_report,
            report=report,
            node_keys=node_keys,
            edge_keys=edge_keys,
        )

        report.signal_count = len(report.nodes)
        report.dependency_count = sum(
            edge.relation == "process_dependency"
            for edge in report.edges
        )
        report.port_connection_count = sum(
            edge.relation == "port_connection"
            for edge in report.edges
        )

        return report

    @staticmethod
    def _build_declared_signal_map(
        module_map: dict[str, RTLModule],
    ) -> dict[str, set[str]]:
        result: dict[str, set[str]] = {}

        for module_name, module in module_map.items():
            names = {
                port.name
                for port in module.ports
            }

            names.update(
                signal.name
                for signal in module.signals
            )

            result[module_name] = names

        return result

    def _visit_hierarchy(
        self,
        hierarchy_node,
        module_map,
        declared_by_module,
        dependency_report,
        report,
        node_keys,
        edge_keys,
    ) -> None:
        if (
            hierarchy_node.unresolved
            or hierarchy_node.ambiguous
            or hierarchy_node.recursive_reference
        ):
            return

        module = module_map.get(
            hierarchy_node.module_name
        )

        if module is None:
            return

        report.module_occurrence_count += 1

        self._add_module_nodes(
            module=module,
            hierarchy_path=hierarchy_node.path,
            report=report,
            node_keys=node_keys,
        )

        self._add_process_dependencies(
            module=module,
            hierarchy_path=hierarchy_node.path,
            dependency_report=dependency_report,
            report=report,
            edge_keys=edge_keys,
        )

        # The hierarchy analyzer creates one child node per instance,
        # preserving the order of module.instances.
        for instance, child_node in zip(
            module.instances,
            hierarchy_node.children,
        ):
            child_module = module_map.get(
                instance.module_type
            )

            if (
                child_module is None
                or child_node.unresolved
                or child_node.ambiguous
                or child_node.recursive_reference
            ):
                continue

            self._connect_instance_ports(
                parent_module=module,
                parent_path=hierarchy_node.path,
                instance=instance,
                child_module=child_module,
                child_path=child_node.path,
                declared_parent_signals=(
                    declared_by_module.get(module.name, set())
                ),
                report=report,
                edge_keys=edge_keys,
            )

            self._visit_hierarchy(
                hierarchy_node=child_node,
                module_map=module_map,
                declared_by_module=declared_by_module,
                dependency_report=dependency_report,
                report=report,
                node_keys=node_keys,
                edge_keys=edge_keys,
            )

    @staticmethod
    def _add_module_nodes(
        module,
        hierarchy_path,
        report,
        node_keys,
    ) -> None:
        for port in module.ports:
            qualified_name = (
                f"{hierarchy_path}.{port.name}"
            )

            if qualified_name in node_keys:
                continue

            node_keys.add(qualified_name)

            report.nodes.append(
                HierarchicalSignalNode(
                    qualified_name=qualified_name,
                    hierarchy_path=hierarchy_path,
                    module_name=module.name,
                    signal_name=port.name,
                    category="port",
                    direction=port.direction,
                    data_type=port.data_type,
                    width=port.width,
                )
            )

        for signal in module.signals:
            qualified_name = (
                f"{hierarchy_path}.{signal.name}"
            )

            if qualified_name in node_keys:
                continue

            node_keys.add(qualified_name)

            report.nodes.append(
                HierarchicalSignalNode(
                    qualified_name=qualified_name,
                    hierarchy_path=hierarchy_path,
                    module_name=module.name,
                    signal_name=signal.name,
                    category="signal",
                    data_type=signal.data_type,
                    width=signal.width,
                )
            )

    @staticmethod
    def _add_process_dependencies(
        module,
        hierarchy_path,
        dependency_report,
        report,
        edge_keys,
    ) -> None:
        prefix = f"{module.name}."

        for edge in dependency_report.edges:
            if edge.module_name != module.name:
                continue

            if not (
                edge.source.startswith(prefix)
                and edge.target.startswith(prefix)
            ):
                continue

            source_name = edge.source[len(prefix):]
            target_name = edge.target[len(prefix):]

            source = f"{hierarchy_path}.{source_name}"
            target = f"{hierarchy_path}.{target_name}"

            key = (
                source,
                target,
                "process_dependency",
                edge.process_name,
            )

            if key in edge_keys:
                continue

            edge_keys.add(key)

            report.edges.append(
                HierarchicalSignalEdge(
                    source=source,
                    target=target,
                    relation="process_dependency",
                    module_name=module.name,
                    process_name=edge.process_name,
                    process_kind=edge.process_kind,
                )
            )

    def _connect_instance_ports(
        self,
        parent_module,
        parent_path,
        instance,
        child_module,
        child_path,
        declared_parent_signals,
        report,
        edge_keys,
    ) -> None:
        instance_path = f"{parent_path}.{instance.instance_name}"

        child_ports = {
            port.name: port
            for port in child_module.ports
        }

        # Report connection names that do not match a declared child port.
        for connection_name in instance.port_connections:
            if connection_name not in child_ports:
                report.issues.append(
                    HierarchicalSignalIssue(
                        code="unknown_child_port",
                        severity="warning",
                        hierarchy_path=instance_path,
                        module_name=child_module.name,
                        signal_name=connection_name,
                        message=(
                            f"Instance '{instance_path}' has a connection "
                            f"for unknown port '{connection_name}'."
                        ),
                    )
                )

        for port in child_module.ports:
            actual_expression = instance.port_connections.get(
                port.name
            )

            if actual_expression is None:
                report.issues.append(
                    HierarchicalSignalIssue(
                        code="unconnected_child_port",
                        severity="warning",
                        hierarchy_path=instance_path,
                        module_name=child_module.name,
                        signal_name=port.name,
                        message=(
                            f"Port '{port.name}' of instance "
                            f"'{instance_path}' has no extracted "
                            "connection expression."
                        ),
                    )
                )
                continue

            actual_expression = actual_expression.strip()

            if not self.IDENTIFIER_PATTERN.fullmatch(
                actual_expression
            ):
                report.issues.append(
                    HierarchicalSignalIssue(
                        code="unsupported_port_expression",
                        severity="warning",
                        hierarchy_path=instance_path,
                        module_name=parent_module.name,
                        signal_name=port.name,
                        message=(
                            f"Connection '{actual_expression}' for "
                            f"port '{port.name}' of '{instance_path}' "
                            "is not a simple identifier. The connection "
                            "was not resolved."
                        ),
                    )
                )
                continue

            if actual_expression not in declared_parent_signals:
                report.issues.append(
                    HierarchicalSignalIssue(
                        code="unresolved_parent_signal",
                        severity="warning",
                        hierarchy_path=instance_path,
                        module_name=parent_module.name,
                        signal_name=actual_expression,
                        message=(
                            f"Connection for port '{port.name}' of "
                            f"'{instance_path}' references "
                            f"'{actual_expression}', which is not "
                            "declared in the parent module IR."
                        ),
                    )
                )
                continue

            parent_signal = (
                f"{parent_path}.{actual_expression}"
            )

            child_signal = (
                f"{child_path}.{port.name}"
            )

            if port.direction == "input":
                self._add_port_edge(
                    source=parent_signal,
                    target=child_signal,
                    instance_path=instance_path,
                    report=report,
                    edge_keys=edge_keys,
                )

            elif port.direction == "output":
                self._add_port_edge(
                    source=child_signal,
                    target=parent_signal,
                    instance_path=instance_path,
                    report=report,
                    edge_keys=edge_keys,
                )

            elif port.direction == "inout":
                self._add_port_edge(
                    source=parent_signal,
                    target=child_signal,
                    instance_path=instance_path,
                    report=report,
                    edge_keys=edge_keys,
                )

                self._add_port_edge(
                    source=child_signal,
                    target=parent_signal,
                    instance_path=instance_path,
                    report=report,
                    edge_keys=edge_keys,
                )

            else:
                report.issues.append(
                    HierarchicalSignalIssue(
                        code="unknown_port_direction",
                        severity="warning",
                        hierarchy_path=instance_path,
                        module_name=child_module.name,
                        signal_name=port.name,
                        message=(
                            f"Port '{port.name}' of '{instance_path}' "
                            "has an unknown direction. No connection "
                            "edge was created."
                        ),
                    )
                )

    @staticmethod
    def _add_port_edge(
        source,
        target,
        instance_path,
        report,
        edge_keys,
    ) -> None:
        key = (
            source,
            target,
            "port_connection",
            instance_path,
        )

        if key in edge_keys:
            return

        edge_keys.add(key)

        report.edges.append(
            HierarchicalSignalEdge(
                source=source,
                target=target,
                relation="port_connection",
                instance_path=instance_path,
            )
        )

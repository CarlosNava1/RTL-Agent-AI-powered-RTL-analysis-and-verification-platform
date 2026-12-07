
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from src.hdl.models import RTLDesign, RTLModule, SourceLocation


IssueSeverity = Literal["info", "warning", "error"]


class HierarchyNode(BaseModel):
    """One node in the elaborated module hierarchy."""

    model_config = ConfigDict(extra="forbid")

    module_name: str
    instance_name: str | None = None
    path: str

    location: SourceLocation | None = None

    unresolved: bool = False
    ambiguous: bool = False
    recursive_reference: bool = False

    children: list["HierarchyNode"] = Field(default_factory=list)


class HierarchyIssue(BaseModel):
    """A structural issue found during hierarchy analysis."""

    model_config = ConfigDict(extra="forbid")

    code: str
    severity: IssueSeverity
    message: str

    path: str | None = None
    module_name: str | None = None
    instance_name: str | None = None

    location: SourceLocation | None = None


class HierarchyReport(BaseModel):
    """Complete result of an RTL hierarchy analysis."""

    model_config = ConfigDict(extra="forbid")

    top_module: str | None = None

    root: HierarchyNode | None = None

    issues: list[HierarchyIssue] = Field(default_factory=list)

    module_count: int = 0
    instance_count: int = 0

    reachable_modules: list[str] = Field(default_factory=list)
    unreachable_modules: list[str] = Field(default_factory=list)

    @property
    def is_valid(self) -> bool:
        """Return False when structural errors were detected."""
        return not any(
            issue.severity == "error"
            for issue in self.issues
        )

    @property
    def has_warnings(self) -> bool:
        return any(
            issue.severity == "warning"
            for issue in self.issues
        )

    def get_issues(
        self,
        severity: IssueSeverity | None = None,
    ) -> list[HierarchyIssue]:
        if severity is None:
            return list(self.issues)

        return [
            issue
            for issue in self.issues
            if issue.severity == severity
        ]


class HierarchyAnalyzer:
    """
    Analyze the module hierarchy of a language-independent RTLDesign.

    The analyzer does not depend on a particular HDL parser.

    It detects:
    - Missing module definitions.
    - Duplicate module definitions.
    - Duplicate instance names within a module.
    - Recursive module instantiation.
    - Unreachable modules.
    """

    def analyze(self, design: RTLDesign) -> HierarchyReport:
        issues: list[HierarchyIssue] = []

        module_groups: dict[str, list[RTLModule]] = {}

        for module in design.modules:
            module_groups.setdefault(module.name, []).append(module)

        # Detect duplicate module definitions.
        for module_name, definitions in module_groups.items():
            if len(definitions) > 1:
                issues.append(
                    HierarchyIssue(
                        code="duplicate_module_definition",
                        severity="error",
                        module_name=module_name,
                        message=(
                            f"Module '{module_name}' has "
                            f"{len(definitions)} definitions."
                        ),
                    )
                )

        report = HierarchyReport(
            top_module=design.top_module,
            module_count=len(design.modules),
            issues=issues,
        )

        if not design.top_module:
            report.issues.append(
                HierarchyIssue(
                    code="missing_top_module",
                    severity="error",
                    message="The RTL design does not specify a top module.",
                )
            )
            report.unreachable_modules = self._unique_module_names(
                design
            )
            return report

        top_definitions = module_groups.get(
            design.top_module,
            [],
        )

        if not top_definitions:
            report.issues.append(
                HierarchyIssue(
                    code="undefined_top_module",
                    severity="error",
                    module_name=design.top_module,
                    message=(
                        f"Top module '{design.top_module}' "
                        "has no definition."
                    ),
                )
            )
            report.unreachable_modules = self._unique_module_names(
                design
            )
            return report

        if len(top_definitions) > 1:
            report.issues.append(
                HierarchyIssue(
                    code="ambiguous_top_module",
                    severity="error",
                    module_name=design.top_module,
                    message=(
                        f"Top module '{design.top_module}' "
                        "has multiple definitions."
                    ),
                )
            )
            report.unreachable_modules = self._unique_module_names(
                design
            )
            return report

        # Only uniquely defined modules can be traversed.
        module_map = {
            name: definitions[0]
            for name, definitions in module_groups.items()
            if len(definitions) == 1
        }

        reachable: set[str] = set()
        instance_count = 0

        root = self._visit_module(
            module=top_definitions[0],
            instance_name=None,
            path=design.top_module,
            module_map=module_map,
            module_groups=module_groups,
            recursion_stack=(design.top_module,),
            reachable=reachable,
            issues=report.issues,
            instance_counter=lambda: None,
        )

        # Count all instance occurrences represented in the tree,
        # including unresolved and recursive references.
        instance_count = self._count_instances(root)

        report.root = root
        report.instance_count = instance_count

        report.reachable_modules = sorted(reachable)

        report.unreachable_modules = [
            name
            for name in self._unique_module_names(design)
            if name not in reachable
        ]

        return report

    def _visit_module(
        self,
        module: RTLModule,
        instance_name: str | None,
        path: str,
        module_map: dict[str, RTLModule],
        module_groups: dict[str, list[RTLModule]],
        recursion_stack: tuple[str, ...],
        reachable: set[str],
        issues: list[HierarchyIssue],
        instance_counter,
    ) -> HierarchyNode:

        reachable.add(module.name)

        node = HierarchyNode(
            module_name=module.name,
            instance_name=instance_name,
            path=path,
            location=module.location,
        )

        seen_instance_names: set[str] = set()

        for instance in module.instances:
            child_path = f"{path}.{instance.instance_name}"

            # Detect duplicate instance names in the same module.
            if instance.instance_name in seen_instance_names:
                issues.append(
                    HierarchyIssue(
                        code="duplicate_instance_name",
                        severity="error",
                        path=child_path,
                        module_name=module.name,
                        instance_name=instance.instance_name,
                        location=instance.location,
                        message=(
                            f"Instance name '{instance.instance_name}' "
                            f"is repeated inside module '{module.name}'."
                        ),
                    )
                )
            else:
                seen_instance_names.add(instance.instance_name)

            definitions = module_groups.get(
                instance.module_type,
                [],
            )

            # Missing module definition.
            if not definitions:
                node.children.append(
                    HierarchyNode(
                        module_name=instance.module_type,
                        instance_name=instance.instance_name,
                        path=child_path,
                        location=instance.location,
                        unresolved=True,
                    )
                )

                issues.append(
                    HierarchyIssue(
                        code="undefined_module",
                        severity="warning",
                        path=child_path,
                        module_name=instance.module_type,
                        instance_name=instance.instance_name,
                        location=instance.location,
                        message=(
                            f"Instance '{child_path}' references "
                            f"undefined module '{instance.module_type}'. "
                            "It may be an external IP or black box."
                        ),
                    )
                )
                continue

            # Ambiguous module definition.
            if len(definitions) > 1:
                node.children.append(
                    HierarchyNode(
                        module_name=instance.module_type,
                        instance_name=instance.instance_name,
                        path=child_path,
                        location=instance.location,
                        ambiguous=True,
                    )
                )
                continue

            child_module = module_map.get(instance.module_type)

            if child_module is None:
                continue

            # Recursive module instantiation.
            if instance.module_type in recursion_stack:
                node.children.append(
                    HierarchyNode(
                        module_name=instance.module_type,
                        instance_name=instance.instance_name,
                        path=child_path,
                        location=instance.location,
                        recursive_reference=True,
                    )
                )

                issues.append(
                    HierarchyIssue(
                        code="recursive_instantiation",
                        severity="error",
                        path=child_path,
                        module_name=instance.module_type,
                        instance_name=instance.instance_name,
                        location=instance.location,
                        message=(
                            f"Recursive instantiation detected at "
                            f"'{child_path}'. Module '{instance.module_type}' "
                            "already exists in the current hierarchy path."
                        ),
                    )
                )
                continue

            child_node = self._visit_module(
                module=child_module,
                instance_name=instance.instance_name,
                path=child_path,
                module_map=module_map,
                module_groups=module_groups,
                recursion_stack=(
                    *recursion_stack,
                    instance.module_type,
                ),
                reachable=reachable,
                issues=issues,
                instance_counter=instance_counter,
            )

            child_node.location = instance.location
            node.children.append(child_node)

        return node

    @staticmethod
    def _count_instances(node: HierarchyNode) -> int:
        return sum(
            1 + HierarchyAnalyzer._count_instances(child)
            for child in node.children
        )

    @staticmethod
    def _unique_module_names(
        design: RTLDesign,
    ) -> list[str]:
        return list(dict.fromkeys(
            module.name
            for module in design.modules
        ))

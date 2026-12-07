
import xml.etree.ElementTree as ET

from src.hdl.models import (
    Evidence,
    RTLDesign,
    RTLInstance,
    RTLModule,
    RTLParameter,
    RTLPort,
    RTLProcess,
    RTLSignal,
    SourceLocation,
)


class VerilatorXMLParserError(Exception):
    """Raised when Verilator XML cannot be interpreted."""


class VerilatorXMLParser:
    """
    Converts Verilator XML output into the language-independent RTL IR.

    The parser works with Verilator's normalized XML representation.
    It does not attempt to reconstruct source syntax that Verilator
    may have normalized or removed.
    """

    ASSIGNMENT_TAGS = {
        "assigndly",
        "assign",
        "assignpre",
        "assignpost",
        "assignalias",
        "contassign",
    }

    BINARY_OPERATORS = {
        "add": "+",
        "sub": "-",
        "mul": "*",
        "div": "/",
        "moddiv": "%",
        "and": "&",
        "or": "|",
        "xor": "^",
        "eq": "==",
        "neq": "!=",
        "lt": "<",
        "lte": "<=",
        "gt": ">",
        "gte": ">=",
        "shiftr": ">>",
        "shiftl": "<<",
        "shiftrs": ">>>",
        "shiftls": "<<<",
        "logand": "&&",
        "logor": "||",
    }

    def parse(
        self,
        xml_content: str,
        source_file: str | None = None,
        language: str = "systemverilog",
    ) -> RTLDesign:
        try:
            root = ET.fromstring(xml_content)
        except ET.ParseError as exc:
            raise VerilatorXMLParserError(
                f"Invalid Verilator XML: {exc}"
            ) from exc

        if root.tag != "verilator_xml":
            raise VerilatorXMLParserError(
                "Unexpected XML root. Expected 'verilator_xml'."
            )

        netlist = root.find("netlist")

        if netlist is None:
            raise VerilatorXMLParserError(
                "Verilator XML does not contain a netlist."
            )

        module_elements = netlist.findall("module")

        if not module_elements:
            raise VerilatorXMLParserError(
                "No modules were found in the Verilator XML."
            )

        file_map = self._build_file_map(root)

        top_element = next(
            (
                module
                for module in module_elements
                if module.get("topModule") == "1"
            ),
            None,
        )

        if top_element is None and len(module_elements) == 1:
            top_element = module_elements[0]

        top_name = (
            top_element.get("name")
            if top_element is not None
            else None
        )

        if source_file and top_element is not None:
            location = top_element.get("loc", "")
            file_id = location.split(",")[0]

            if file_id in file_map:
                file_map[file_id] = source_file

        dtype_map = self._build_dtype_map(netlist)

        modules = []

        for module_element in module_elements:
            modules.append(
                self._parse_module(
                    module_element=module_element,
                    dtype_map=dtype_map,
                    file_map=file_map,
                    language=language,
                )
            )

        evidence = []

        for module in modules:
            evidence.append(
                Evidence(
                    subject=module.name,
                    description=(
                        "Module declaration extracted from "
                        "Verilator XML."
                    ),
                    method="parser",
                    confidence=1.0,
                    location=module.location,
                )
            )

            for port in module.ports:
                evidence.append(
                    Evidence(
                        subject=f"{module.name}.{port.name}",
                        description="Module port extracted from AST.",
                        method="parser",
                        confidence=1.0,
                        location=port.location,
                    )
                )

            for instance in module.instances:
                evidence.append(
                    Evidence(
                        subject=(
                            f"{module.name}.{instance.instance_name}"
                        ),
                        description=(
                            "Module instance and its port connections "
                            "extracted from Verilator XML."
                        ),
                        method="parser",
                        confidence=1.0,
                        location=instance.location,
                    )
                )

        uncertainties = [
            (
                "Verilator XML is a normalized representation; "
                "original source syntax may not be recoverable."
            ),
            (
                "Read/write sets are extracted from AST references "
                "and are not a complete semantic dataflow analysis."
            ),
            (
                "Port connection expressions are represented using "
                "a normalized textual form, not original source text."
            ),
            (
                "Parameter overrides are not populated unless they "
                "are explicitly represented in the XML instance node."
            ),
        ]

        if top_name is None:
            uncertainties.append(
                "The top module could not be determined unambiguously."
            )

        instance_count = sum(
            len(module.instances)
            for module in modules
        )

        return RTLDesign(
            hdl=language,
            top_module=top_name,
            source_file=source_file,
            modules=modules,
            evidence=evidence,
            uncertainties=uncertainties,
            metadata={
                "frontend": "verilator",
                "parser": "verilator_xml",
                "module_count": len(modules),
                "instance_count": instance_count,
                "hierarchy_extracted": True,
                "extraction_level": "ast_structural",
            },
        )

    @staticmethod
    def _build_file_id_map(root) -> dict[str, str]:
        result = {}

        files = root.find("files")

        if files is None:
            return result

        for file_element in files.findall("file"):
            file_id = file_element.get("id")
            filename = file_element.get("filename")

            if file_id and filename:
                result[file_id] = filename

        return result

    @classmethod
    def _build_file_map(cls, root) -> dict[str, str]:
        return cls._build_file_id_map(root)

    @staticmethod
    def _parse_location(
        location: str | None,
        file_map: dict[str, str],
    ) -> SourceLocation | None:
        if not location:
            return None

        parts = location.split(",")

        if len(parts) != 5:
            return None

        file_id = parts[0]

        try:
            line = int(parts[1])
            column = int(parts[2])
            end_line = int(parts[3])
            end_column = int(parts[4])
        except ValueError:
            return None

        return SourceLocation(
            file=file_map.get(file_id),
            line=line if line > 0 else None,
            column=column if column > 0 else None,
            end_line=end_line if end_line > 0 else None,
            end_column=end_column if end_column > 0 else None,
        )

    @staticmethod
    def _build_dtype_map(netlist) -> dict[str, object]:
        typetable = netlist.find("typetable")

        if typetable is None:
            return {}

        result = {}

        for dtype in typetable:
            dtype_id = dtype.get("id")

            if dtype_id:
                result[dtype_id] = dtype

        return result

    @staticmethod
    def _type_information(
        dtype_id: str | None,
        dtype_map: dict[str, object],
    ) -> tuple[str | None, int | None, str | None, bool | None]:
        if not dtype_id:
            return None, None, None, None

        dtype = dtype_map.get(dtype_id)

        if dtype is None:
            return None, None, None, None

        data_type = dtype.get("name")
        left = dtype.get("left")
        right = dtype.get("right")

        width = None
        width_expression = None

        if left is not None and right is not None:
            try:
                width = abs(int(left) - int(right)) + 1
            except ValueError:
                width_expression = f"[{left}:{right}]"

        signed_value = dtype.get("signed")

        signed = None

        if signed_value == "true":
            signed = True
        elif signed_value == "false":
            signed = False

        return data_type, width, width_expression, signed

    def _parse_module(
        self,
        module_element,
        dtype_map,
        file_map,
        language,
    ) -> RTLModule:
        module_name = module_element.get("name")

        if not module_name:
            raise VerilatorXMLParserError(
                "A module without a name was found."
            )

        module_location = self._parse_location(
            module_element.get("loc"),
            file_map,
        )

        ports = []
        signals = []
        parameters = []
        instances = []
        processes = []

        for variable in module_element.findall("var"):
            name = variable.get("name")

            if not name:
                continue

            dtype_id = variable.get("dtype_id")

            data_type, width, width_expression, signed = (
                self._type_information(
                    dtype_id,
                    dtype_map,
                )
            )

            location = self._parse_location(
                variable.get("loc"),
                file_map,
            )

            direction = variable.get("dir")

            if variable.get("param") == "true":
                const_element = variable.find("const")

                value_expression = None

                if const_element is not None:
                    value_expression = const_element.get("name")

                parameters.append(
                    RTLParameter(
                        name=name,
                        value_expression=value_expression,
                        data_type=data_type,
                        location=location,
                    )
                )

            elif direction in ("input", "output", "inout"):
                ports.append(
                    RTLPort(
                        name=name,
                        direction=direction,
                        data_type=data_type,
                        width=width,
                        width_expression=width_expression,
                        signed=signed,
                        location=location,
                    )
                )

            else:
                variable_type = variable.get(
                    "vartype",
                    "unknown",
                )

                kind = (
                    "net"
                    if variable_type == "wire"
                    else "variable"
                )

                signals.append(
                    RTLSignal(
                        name=name,
                        kind=kind,
                        data_type=data_type or variable_type,
                        width=width,
                        width_expression=width_expression,
                        signed=signed,
                        location=location,
                    )
                )

        for index, node in enumerate(module_element, start=1):
            if node.tag == "instance":
                instances.append(
                    self._parse_instance(
                        node=node,
                        file_map=file_map,
                    )
                )

            elif node.tag in ("always", "initial", "final"):
                processes.append(
                    self._parse_process(
                        node=node,
                        index=index,
                        file_map=file_map,
                    )
                )

            elif node.tag == "contassign":
                processes.append(
                    self._parse_continuous_assignment(
                        node=node,
                        index=index,
                        file_map=file_map,
                    )
                )

        return RTLModule(
            name=module_name,
            language=language,
            ports=ports,
            signals=signals,
            parameters=parameters,
            instances=instances,
            processes=processes,
            location=module_location,
        )

    def _parse_instance(
        self,
        node,
        file_map: dict[str, str],
    ) -> RTLInstance:
        instance_name = node.get("name")
        module_type = node.get("defName")

        if not instance_name or not module_type:
            raise VerilatorXMLParserError(
                "An instance is missing its name or module definition."
            )

        port_connections = {}

        for port in node.findall("port"):
            port_name = port.get("name")

            if not port_name:
                continue

            expression_nodes = list(port)

            if not expression_nodes:
                continue

            expression = self._expression_to_text(
                expression_nodes[0]
            )

            if expression:
                port_connections[port_name] = expression

        return RTLInstance(
            instance_name=instance_name,
            module_type=module_type,
            parameter_overrides={},
            port_connections=port_connections,
            location=self._parse_location(
                node.get("loc"),
                file_map,
            ),
        )

    def _expression_to_text(self, node) -> str:
        """
        Convert a Verilator XML expression into a readable,
        normalized representation.

        This is not intended to reconstruct the original HDL syntax.
        """
        tag = node.tag

        if tag == "varref":
            return node.get("name", "<unnamed>")

        if tag == "const":
            return node.get("name", "<constant>")

        if tag in ("extend", "extendh", "extends", "signed", "unsigned"):
            children = list(node)

            if children:
                return self._expression_to_text(children[0])

        children = [
            self._expression_to_text(child)
            for child in node
        ]

        if tag in self.BINARY_OPERATORS and len(children) == 2:
            operator = self.BINARY_OPERATORS[tag]
            return f"({children[0]} {operator} {children[1]})"

        if tag == "concat":
            return "{" + ", ".join(children) + "}"

        if tag == "replicate":
            return "{" + ", ".join(children) + "}"

        if tag == "sel" and len(children) >= 2:
            return f"{children[0]}[{', '.join(children[1:])}]"

        if tag == "not" and children:
            return f"~({children[0]})"

        if tag == "lognot" and children:
            return f"!({children[0]})"

        if tag == "negate" and children:
            return f"-({children[0]})"

        if tag == "cond" and len(children) == 3:
            return (
                f"({children[0]} ? "
                f"{children[1]} : {children[2]})"
            )

        if not children:
            return f"<{tag}>"

        return f"{tag}({', '.join(children)})"

    def _parse_process(
        self,
        node,
        index: int,
        file_map: dict[str, str],
    ) -> RTLProcess:
        location = self._parse_location(
            node.get("loc"),
            file_map,
        )

        sensitivity_list = []

        sentree = node.find("sentree")

        if sentree is not None:
            for item in sentree.findall("senitem"):
                edge_type = item.get("edgeType", "").upper()

                signal_element = item.find("varref")

                if signal_element is None:
                    continue

                signal = signal_element.get("name")

                if not signal:
                    continue

                if edge_type == "POS":
                    sensitivity_list.append(f"posedge {signal}")
                elif edge_type == "NEG":
                    sensitivity_list.append(f"negedge {signal}")
                else:
                    sensitivity_list.append(signal)

        reads, writes = self._read_write_sets(node)

        if node.tag == "initial":
            kind = "initial"
        elif node.tag == "final":
            kind = "unknown"
        elif any(
            edge.startswith(("posedge ", "negedge "))
            for edge in sensitivity_list
        ):
            kind = "sequential"
        elif sentree is not None:
            kind = "combinational"
        else:
            kind = "unknown"

        return RTLProcess(
            name=f"process_{index}",
            kind=kind,
            sensitivity_list=sensitivity_list,
            reads=reads,
            writes=writes,
            location=location,
        )

    def _parse_continuous_assignment(
        self,
        node,
        index: int,
        file_map: dict[str, str],
    ) -> RTLProcess:
        reads, writes = self._read_write_sets(node)

        return RTLProcess(
            name=f"continuous_assignment_{index}",
            kind="continuous",
            reads=reads,
            writes=writes,
            location=self._parse_location(
                node.get("loc"),
                file_map,
            ),
        )

    def _read_write_sets(
        self,
        node,
    ) -> tuple[list[str], list[str]]:
        """
        Extract conservative read/write references.

        For the supported Verilator XML assignment forms, the final
        child represents the assignment target.
        """
        write_names = set()
        lvalue_reference_ids = set()

        assignments = [
            element
            for element in node.iter()
            if element.tag in self.ASSIGNMENT_TAGS
        ]

        for assignment in assignments:
            children = list(assignment)

            if not children:
                continue

            lvalue = children[-1]

            for reference in lvalue.iter("varref"):
                name = reference.get("name")

                if name:
                    write_names.add(name)

                lvalue_reference_ids.add(id(reference))

        read_names = set()

        for reference in node.iter("varref"):
            if id(reference) in lvalue_reference_ids:
                continue

            name = reference.get("name")

            if name:
                read_names.add(name)

        return sorted(read_names), sorted(write_names)

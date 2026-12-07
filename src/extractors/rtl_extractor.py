import re

from src.models.design_spec import (
    DesignSpec,
    HDL,
    PortSpec,
    SignalSpec,
    ParameterSpec,
    ClockDomainSpec,
    ResetSpec,
    RTLBlockSpec,
)

from src.extractors.base import BaseRTLExtractor


class RTLExtractor(BaseRTLExtractor):
    """
    Conservative RTL extractor for basic Verilog/SystemVerilog.

    Extracts:
    - Module declarations
    - ANSI-style ports
    - Parameters
    - Internal signal declarations
    - Clock candidates
    - Reset candidates
    - Basic sequential always blocks

    This is not a complete HDL parser.
    """

    name = "rtl_extractor"
    supported_languages = ("verilog", "systemverilog")

    def supports(self, rtl_code: str) -> bool:
        if not rtl_code or not rtl_code.strip():
            return False

        return bool(
            re.search(r"\bmodule\s+\w+", rtl_code)
            and re.search(r"\bendmodule\b", rtl_code)
        )

    @staticmethod
    def _remove_comments(code: str) -> str:
        """Remove comments while preserving quoted strings."""

        pattern = r'"(?:\\.|[^"\\])*"|//[^\n]*|/\*[\s\S]*?\*/'

        def replace(match):
            value = match.group(0)

            if value.startswith('"'):
                return value

            return " " * len(value)

        return re.sub(pattern, replace, code)

    @staticmethod
    def _detect_hdl(code: str) -> HDL:
        if re.search(
            r"\b(logic|always_ff|always_comb|typedef|interface)\b",
            code,
        ):
            return HDL.systemverilog

        return HDL.verilog

    @staticmethod
    def _extract_modules(code: str) -> list[str]:
        return re.findall(
            r"\bmodule\s+([a-zA-Z_]\w*)",
            code,
        )

    @staticmethod
    def _extract_top_module(code: str) -> str | None:
        match = re.search(
            r"\bmodule\s+([a-zA-Z_]\w*)",
            code,
        )

        return match.group(1) if match else None

    @staticmethod
    def _extract_parameters(code: str) -> list[ParameterSpec]:
        parameters = []

        pattern = (
            r"\bparameter\s+"
            r"(?:(?:integer|int|logic|reg)\s+)?"
            r"([a-zA-Z_]\w*)\s*=\s*([^,;\n)]+)"
        )

        for match in re.finditer(pattern, code):
            name = match.group(1)
            value = match.group(2).strip()

            parameters.append(
                ParameterSpec(
                    name=name,
                    value=value,
                    data_type="unknown",
                )
            )

        return parameters

    @staticmethod
    def _extract_width(declaration: str) -> tuple[int | None, str | None]:
        match = re.search(
            r"\[\s*([^\]:]+)\s*:\s*([^\]]+)\s*\]",
            declaration,
        )

        if not match:
            return 1, None

        msb = match.group(1).strip()
        lsb = match.group(2).strip()

        try:
            width = abs(int(msb) - int(lsb)) + 1
            return width, None
        except ValueError:
            return None, f"[{msb}:{lsb}]"

    @staticmethod
    def _extract_ports(code: str) -> list[PortSpec]:
        ports = []

        module_match = re.search(
            r"\bmodule\s+\w+\s*(?:#\s*\([^)]*\)\s*)?"
            r"\((.*?)\)\s*;",
            code,
            re.DOTALL,
        )

        if not module_match:
            return ports

        declarations = module_match.group(1)

        # ANSI-style port declarations.
        pattern = (
            r"\b(input|output|inout)\s+"
            r"(?:(wire|reg|logic|signed|unsigned)\s+)*"
            r"([^,;]*?)\s*"
            r"([a-zA-Z_]\w*)\s*(?=,|$)"
        )

        for match in re.finditer(pattern, declarations):
            direction = match.group(1)
            declaration = match.group(3).strip()
            name = match.group(4)

            width, width_expression = RTLExtractor._extract_width(
                declaration
            )

            signed = bool(
                re.search(r"\bsigned\b", match.group(0))
            )

            data_type = "logic" if "logic" in match.group(0) else (
                "reg" if "reg" in match.group(0) else "wire"
            )

            ports.append(
                PortSpec(
                    name=name,
                    direction=direction,
                    width=width,
                    width_expression=width_expression,
                    data_type=data_type,
                    signed=signed,
                )
            )

        return ports

    @staticmethod
    def _extract_internal_signals(code: str) -> list[SignalSpec]:
        signals = []

        pattern = (
            r"\b(logic|reg|wire)\s+"
            r"([^;]*?);"
        )

        for match in re.finditer(pattern, code):
            data_type = match.group(1)
            declaration = match.group(2).strip()

            # Avoid interpreting port declarations as internal signals.
            if re.search(r"\b(input|output|inout)\b", declaration):
                continue

            width, width_expression = RTLExtractor._extract_width(
                declaration
            )

            names_part = re.sub(
                r"\[[^\]]+\]",
                "",
                declaration,
            )

            names_part = re.sub(
                r"\bsigned\b|\bunsigned\b",
                "",
                names_part,
            )

            for item in names_part.split(","):
                name_match = re.search(
                    r"\b([a-zA-Z_]\w*)\s*$",
                    item.strip(),
                )

                if not name_match:
                    continue

                name = name_match.group(1)

                signals.append(
                    SignalSpec(
                        name=name,
                        width=width,
                        width_expression=width_expression,
                        data_type=data_type,
                        signed="signed" in declaration,
                        is_register=data_type in ("logic", "reg"),
                    )
                )

        return signals

    @staticmethod
    def _extract_sequential_blocks(code: str) -> list[RTLBlockSpec]:
        blocks = []

        pattern = (
            r"\b(always_ff|always)\s*"
            r"@\s*\((.*?)\)\s*"
            r"(begin\b[\s\S]*?end|[^;]+;)"
        )

        for index, match in enumerate(re.finditer(pattern, code), start=1):
            sensitivity = match.group(2).strip()
            body = match.group(3)

            reads = set()
            writes = set()

            for signal in re.findall(
                r"\b([a-zA-Z_]\w*)\s*(?:<=|=(?!=))",
                body,
            ):
                writes.add(signal)

            for signal in re.findall(
                r"\b[a-zA-Z_]\w*\b",
                body,
            ):
                if signal not in writes:
                    reads.add(signal)

            blocks.append(
                RTLBlockSpec(
                    name=f"always_block_{index}",
                    kind="sequential" if re.search(
                        r"\b(posedge|negedge)\b",
                        sensitivity,
                    ) else "combinational",
                    sensitivity_list=sensitivity,
                    reads=sorted(reads),
                    writes=sorted(writes),
                )
            )

        return blocks

    @staticmethod
    def _extract_clock_domains(
        blocks: list[RTLBlockSpec],
    ) -> list[ClockDomainSpec]:
        domains = []
        seen = set()

        for block in blocks:
            match = re.search(
                r"\b(posedge|negedge)\s+([a-zA-Z_]\w*)",
                block.sensitivity_list,
            )

            if not match:
                continue

            edge, signal = match.groups()

            if signal in seen:
                continue

            seen.add(signal)

            domains.append(
                ClockDomainSpec(
                    name=f"clock_domain_{len(domains) + 1}",
                    clock_signal=signal,
                    edge=edge,
                    frequency_hz=None,
                )
            )

        return domains

    @staticmethod
    def _extract_resets(
        code: str,
        blocks: list[RTLBlockSpec],
    ) -> list[ResetSpec]:
        resets = []
        seen = set()

        for block in blocks:
            reset_match = re.search(
                r"\bif\s*\(\s*!?\s*([a-zA-Z_]\w*)\s*\)",
                code[
                    max(0, code.find(block.sensitivity_list)):
                ],
            )

            if not reset_match:
                continue

            signal = reset_match.group(1)

            if signal in seen:
                continue

            seen.add(signal)

            active_low = bool(
                re.search(
                    rf"\bif\s*\(\s*!\s*{re.escape(signal)}\s*\)",
                    code,
                )
            )

            asynchronous = bool(
                re.search(
                    rf"@\s*\([^)]*(?:posedge|negedge)\s+{re.escape(signal)}",
                    code,
                )
            )

            resets.append(
                ResetSpec(
                    signal=signal,
                    reset_type="asynchronous" if asynchronous else "synchronous",
                    polarity="active_low" if active_low else "active_high",
                    associated_clock=None,
                )
            )

        return resets

    def extract(self, rtl_code: str) -> DesignSpec:
        if not self.supports(rtl_code):
            raise ValueError(
                "The source does not contain a recognizable "
                "Verilog/SystemVerilog module."
            )

        code = self._remove_comments(rtl_code)

        modules = self._extract_modules(code)
        top_module = self._extract_top_module(code)
        ports = self._extract_ports(code)
        parameters = self._extract_parameters(code)
        internal_signals = self._extract_internal_signals(code)
        blocks = self._extract_sequential_blocks(code)
        clock_domains = self._extract_clock_domains(blocks)
        resets = self._extract_resets(code, blocks)

        features = []

        if clock_domains:
            features.append("clocked_logic")

        if resets:
            features.append("reset_logic")

        if any(block.kind == "sequential" for block in blocks):
            features.append("sequential_logic")

        if re.search(
            r"\bcount\s*<=\s*count\s*\+\s*1\b",
            code,
        ):
            features.append("binary_counter")

        return DesignSpec(
            top_module=top_module,
            hdl=self._detect_hdl(code),
            modules=modules,
            ports=ports,
            internal_signals=internal_signals,
            parameters=parameters,
            clock_domains=clock_domains,
            resets=resets,
            blocks=blocks,
            design_type="unknown",
            features=features,
            confidence=0.5,
            uncertainties=[
                "Extraction is based on conservative source patterns.",
                "Complex expressions and generate blocks are not fully parsed.",
                "Signal roles may require semantic analysis.",
            ],
            metadata={
                "extractor": self.name,
                "module_count": len(modules),
                "extraction_level": "heuristic",
            },
        )

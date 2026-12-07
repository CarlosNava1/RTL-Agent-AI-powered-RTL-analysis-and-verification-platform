
import re

from dataclasses import dataclass
from enum import Enum


class HDLLanguage(str, Enum):
    VERILOG = "verilog"
    SYSTEMVERILOG = "systemverilog"
    VHDL = "vhdl"
    MIXED = "mixed"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class HDLDetectionResult:
    language: HDLLanguage
    confidence: float
    evidence: tuple[str, ...]
    detected_languages: tuple[str, ...]

    def to_dict(self) -> dict:
        return {
            "language": self.language.value,
            "confidence": self.confidence,
            "evidence": list(self.evidence),
            "detected_languages": list(self.detected_languages),
        }


def _strip_verilog_comments(code: str) -> str:
    """Remove Verilog/SystemVerilog comments and strings."""
    code = re.sub(r"/\*.*?\*/", " ", code, flags=re.DOTALL)
    code = re.sub(r"//.*?$", " ", code, flags=re.MULTILINE)
    code = re.sub(r'"(?:\\.|[^"\\])*"', '""', code)
    return code


def _strip_vhdl_comments(code: str) -> str:
    """Remove VHDL comments and strings."""
    code = re.sub(r"--.*?$", " ", code, flags=re.MULTILINE)
    code = re.sub(r'"(?:""|[^"])*"', '""', code)
    return code


def _detect_vhdl(code: str) -> tuple[bool, list[str]]:
    clean = _strip_vhdl_comments(code).lower()

    patterns = {
        "entity": r"\bentity\s+[a-z][a-z0-9_]*\s+is\b",
        "architecture": r"\barchitecture\s+[a-z][a-z0-9_]*\s+of\b",
        "library": r"\blibrary\s+[a-z][a-z0-9_]*\s*;",
        "use_clause": r"\buse\s+[a-z][a-z0-9_.]*\s*;",
        "process": r"\bprocess\s*(?:\([^)]*\))?\s*(?:is|begin)",
    }

    evidence = [
        name
        for name, pattern in patterns.items()
        if re.search(pattern, clean)
    ]

    detected = (
        "entity" in evidence
        or "architecture" in evidence
    )

    return detected, evidence


def _detect_verilog_family(
    code: str,
) -> tuple[bool, bool, list[str]]:
    clean = _strip_verilog_comments(code)

    verilog_patterns = {
        "module": r"\bmodule\s+[a-zA-Z_][a-zA-Z0-9_$]*",
        "endmodule": r"\bendmodule\b",
        "wire": r"\bwire\b",
        "reg": r"\breg\b",
        "always": r"\balways\b",
        "assign": r"\bassign\b",
    }

    systemverilog_patterns = {
        "logic": r"\blogic\b",
        "always_ff": r"\balways_ff\b",
        "always_comb": r"\balways_comb\b",
        "always_latch": r"\balways_latch\b",
        "typedef": r"\btypedef\b",
        "interface": r"\binterface\b",
        "package": r"\bpackage\b",
        "endpackage": r"\bendpackage\b",
        "enum": r"\benum\b",
        "struct": r"\bstruct\b",
        "union": r"\bunion\b",
        "modport": r"\bmodport\b",
        "property": r"\bproperty\b",
        "sequence": r"\bsequence\b",
        "clocking": r"\bclocking\b",
    }

    verilog_evidence = [
        name
        for name, pattern in verilog_patterns.items()
        if re.search(pattern, clean)
    ]

    systemverilog_evidence = [
        name
        for name, pattern in systemverilog_patterns.items()
        if re.search(pattern, clean)
    ]

    has_module = "module" in verilog_evidence
    has_verilog = (
        has_module
        and "endmodule" in verilog_evidence
    )

    has_systemverilog = (
        has_module
        and bool(systemverilog_evidence)
    )

    return (
        has_verilog,
        has_systemverilog,
        verilog_evidence + systemverilog_evidence,
    )


def detect_hdl_language(
    rtl_code: str,
    testbench: str = "",
) -> HDLDetectionResult:
    """
    Detect HDL language from RTL and testbench.

    This is a lexical heuristic, not a complete HDL parser.
    """

    if not isinstance(rtl_code, str):
        rtl_code = ""

    if not isinstance(testbench, str):
        testbench = ""

    sources = [
        ("rtl", rtl_code),
        ("testbench", testbench),
    ]

    has_vhdl = False
    has_verilog = False
    has_systemverilog = False

    evidence = []

    for source_name, source in sources:
        if not source.strip():
            continue

        is_vhdl, vhdl_evidence = _detect_vhdl(source)

        (
            is_verilog,
            is_systemverilog,
            verilog_evidence,
        ) = _detect_verilog_family(source)

        if is_vhdl:
            has_vhdl = True
            evidence.extend(
                f"{source_name}:{item}"
                for item in vhdl_evidence
            )

        if is_verilog:
            has_verilog = True
            evidence.extend(
                f"{source_name}:{item}"
                for item in verilog_evidence
            )

        if is_systemverilog:
            has_systemverilog = True

    # Verilog and SystemVerilog belong to the same language family.
    # A SystemVerilog testbench with Verilog RTL is not automatically
    # considered a mixed-language design.
    has_verilog_family = has_verilog or has_systemverilog

    if has_vhdl and has_verilog_family:
        language = HDLLanguage.MIXED
        detected = ("vhdl", "systemverilog" if has_systemverilog else "verilog")
        confidence = 0.95

    elif has_vhdl:
        language = HDLLanguage.VHDL
        detected = ("vhdl",)
        confidence = 0.90

    elif has_systemverilog:
        language = HDLLanguage.SYSTEMVERILOG
        detected = ("systemverilog",)
        confidence = 0.85

    elif has_verilog:
        language = HDLLanguage.VERILOG
        detected = ("verilog",)
        confidence = 0.85

    else:
        language = HDLLanguage.UNKNOWN
        detected = ()
        confidence = 0.0

    return HDLDetectionResult(
        language=language,
        confidence=confidence,
        evidence=tuple(evidence),
        detected_languages=detected,
    )

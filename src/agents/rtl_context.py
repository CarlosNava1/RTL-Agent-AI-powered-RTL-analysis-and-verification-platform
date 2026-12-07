
from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def build_rtl_context(state: dict[str, Any]) -> str:
    """Build a complete, labeled RTL context from the workflow state."""

    source_files = state.get("rtl_source_files") or []

    sections = [
        "RTL PROJECT SOURCE",
        "==================",
    ]

    if source_files:
        for index, source_file in enumerate(source_files, start=1):
            path = Path(source_file).expanduser().resolve()

            if not path.exists():
                raise FileNotFoundError(
                    f"RTL source file not found: {path}"
                )

            if not path.is_file():
                raise ValueError(
                    f"RTL source is not a file: {path}"
                )

            content = path.read_text(encoding="utf-8")

            sections.extend([
                "",
                f"SOURCE FILE {index}: {path}",
                "-" * 70,
                content,
                "-" * 70,
            ])
    else:
        rtl_code = state.get("rtl_code", "")

        if not rtl_code.strip():
            raise ValueError("No RTL source code is available.")

        sections.extend([
            "",
            f"SOURCE FILE: {state.get('source_file', 'design.sv')}",
            "-" * 70,
            rtl_code,
            "-" * 70,
        ])

    sections.extend([
        "",
        "PROJECT CONFIGURATION",
        "=====================",
        f"Top module: {state.get('top_module') or 'Not explicitly configured'}",
        f"HDL language: {state.get('hdl_language') or 'Auto-detected'}",
        f"Include directories: {state.get('rtl_include_dirs') or []}",
        f"Defines: {state.get('rtl_defines') or {}}",
    ])

    return "\n".join(sections)


def build_structural_context(state: dict[str, Any]) -> str:
    """
    Serialize structural and generic analysis without inventing
    missing evidence.
    """

    result = state.get("structural_analysis") or {}

    if not result:
        return "Structural analysis is not available."

    generic_analysis = (
        state.get("generic_analysis")
        or result.get("generic_analysis")
        or {}
    )

    context = {
        "status": result.get("status", "unknown"),
        "summary": result.get("summary", {}),
        "llm_context": result.get("llm_context", {}),
        "issues": result.get("issues", []),
        "metadata": result.get("metadata", {}),
        "generic_analysis": generic_analysis,
    }

    return json.dumps(
        context,
        indent=2,
        ensure_ascii=False,
        default=str,
    )

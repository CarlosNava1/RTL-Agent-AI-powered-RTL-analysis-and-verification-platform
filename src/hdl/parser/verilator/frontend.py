
import shutil
import subprocess
import tempfile

from pathlib import Path
from collections.abc import Mapping, Sequence

from src.hdl.parser.verilator.xml_parser import (
    VerilatorXMLParser,
    VerilatorXMLParserError,
)


class VerilatorFrontendError(Exception):
    """Raised when Verilator frontend execution fails."""


class VerilatorFrontend:
    """
    Verilog/SystemVerilog frontend backed by Verilator XML output.

    Supports:
    - Single-file RTL parsing through parse().
    - Multi-file RTL projects through parse_files().
    - Include directories.
    - Preprocessor definitions.
    - Original source location preservation.
    """

    name = "verilator_frontend"

    SUPPORTED_EXTENSIONS = {".v", ".sv"}

    def __init__(
        self,
        executable: str = "verilator",
        timeout: float = 30.0,
    ):
        self.executable = executable
        self.timeout = timeout
        self.xml_parser = VerilatorXMLParser()

    def is_available(self) -> bool:
        return shutil.which(self.executable) is not None

    def parse(
        self,
        rtl_code: str,
        top_module: str | None = None,
        source_file: str = "design.sv",
        language: str = "systemverilog",
        timeout: float | None = None,
    ):
        """Parse a single Verilog or SystemVerilog source string."""

        if not rtl_code or not rtl_code.strip():
            raise VerilatorFrontendError(
                "RTL source cannot be empty."
            )

        if language not in ("verilog", "systemverilog"):
            raise VerilatorFrontendError(
                f"Unsupported HDL language: {language}"
            )

        suffix = ".v" if language == "verilog" else ".sv"

        effective_timeout = self._validate_timeout(timeout)

        if not self.is_available():
            raise VerilatorFrontendError(
                f"Verilator executable not found: {self.executable}"
            )

        with tempfile.TemporaryDirectory(
            prefix="rtl_agent_verilator_"
        ) as temporary_directory:

            workdir = Path(temporary_directory)
            source_path = workdir / f"design{suffix}"

            source_path.write_text(
                rtl_code,
                encoding="utf-8",
            )

            xml_content, command, result = self._run_verilator(
                source_paths=[source_path],
                top_module=top_module,
                include_dirs=[],
                defines=None,
                timeout=effective_timeout,
                workdir=workdir,
            )

            source_map = {
                str(source_path.resolve()): source_file,
            }

            design = self._build_design(
                xml_content=xml_content,
                language=language,
                source_map=source_map,
                workdir=workdir,
            )

            design.source_file = source_file

            design.metadata.update(
                self._execution_metadata(command, result)
            )

            design.metadata["source_files"] = [source_file]

            return design

    def parse_files(
        self,
        source_files: Sequence[str | Path],
        top_module: str | None = None,
        include_dirs: Sequence[str | Path] | None = None,
        defines: Mapping[str, str | int | None] | None = None,
        timeout: float | None = None,
    ):
        """
        Parse a multi-file Verilog/SystemVerilog project.

        Source files are passed individually to Verilator. They are
        never concatenated.

        Relative source and include paths are resolved from the
        current working directory.
        """

        if not source_files:
            raise VerilatorFrontendError(
                "At least one RTL source file is required."
            )

        if not self.is_available():
            raise VerilatorFrontendError(
                f"Verilator executable not found: {self.executable}"
            )

        effective_timeout = self._validate_timeout(timeout)

        original_paths = [Path(path) for path in source_files]
        resolved_sources = []

        for path in original_paths:
            resolved = path.expanduser().resolve()

            if not resolved.exists():
                raise VerilatorFrontendError(
                    f"RTL source file does not exist: {path}"
                )

            if not resolved.is_file():
                raise VerilatorFrontendError(
                    f"RTL source path is not a file: {path}"
                )

            if resolved.suffix.lower() not in self.SUPPORTED_EXTENSIONS:
                raise VerilatorFrontendError(
                    f"Unsupported RTL source extension: {resolved.suffix}"
                )

            resolved_sources.append(resolved)

        if len(set(resolved_sources)) != len(resolved_sources):
            raise VerilatorFrontendError(
                "Duplicate RTL source files were provided."
            )

        resolved_include_dirs = []

        for directory in include_dirs or []:
            resolved = Path(directory).expanduser().resolve()

            if not resolved.exists() or not resolved.is_dir():
                raise VerilatorFrontendError(
                    f"Include directory does not exist: {directory}"
                )

            resolved_include_dirs.append(resolved)

        self._validate_defines(defines)

        # A project containing at least one .sv source is treated
        # as SystemVerilog. Verilator supports Verilog files in it.
        language = (
            "systemverilog"
            if any(path.suffix.lower() == ".sv"
                   for path in resolved_sources)
            else "verilog"
        )

        workdir = Path.cwd().resolve()

        with tempfile.TemporaryDirectory(
            prefix="rtl_agent_verilator_"
        ) as temporary_directory:

            xml_path = Path(temporary_directory) / "design.xml"

            xml_content, command, result = self._run_verilator(
                source_paths=resolved_sources,
                top_module=top_module,
                include_dirs=resolved_include_dirs,
                defines=defines,
                timeout=effective_timeout,
                workdir=workdir,
                xml_path=xml_path,
            )

            source_map = {
                str(resolved): str(original)
                for original, resolved in zip(
                    original_paths,
                    resolved_sources,
                )
            }

            design = self._build_design(
                xml_content=xml_content,
                language=language,
                source_map=source_map,
                workdir=workdir,
            )

            design.metadata.update(
                self._execution_metadata(command, result)
            )

            design.metadata.update(
                {
                    "source_files": [
                        str(path) for path in original_paths
                    ],
                    "include_dirs": [
                        str(path) for path in resolved_include_dirs
                    ],
                    "defines": dict(defines or {}),
                    "multi_file": True,
                }
            )

            return design

    def _run_verilator(
        self,
        source_paths: Sequence[Path],
        top_module: str | None,
        include_dirs: Sequence[Path],
        defines: Mapping[str, str | int | None] | None,
        timeout: float,
        workdir: Path,
        xml_path: Path | None = None,
    ):
        """Execute Verilator and return its XML and process result."""

        if xml_path is None:
            xml_path = workdir / "design.xml"

        command = [
            self.executable,
            "--xml-only",
            "--xml-output",
            str(xml_path),
            "--Wno-fatal",
        ]

        if top_module:
            command.extend(
                [
                    "--top-module",
                    top_module,
                ]
            )

        for directory in include_dirs:
            command.append(f"-I{directory}")

        for name, value in (defines or {}).items():
            if value is None:
                command.append(f"-D{name}")
            else:
                command.append(f"-D{name}={value}")

        command.extend(str(path) for path in source_paths)

        try:
            result = subprocess.run(
                command,
                cwd=workdir,
                capture_output=True,
                text=True,
                timeout=timeout,
                check=False,
            )

        except subprocess.TimeoutExpired as exc:
            raise VerilatorFrontendError(
                f"Verilator timed out after {timeout} seconds."
            ) from exc

        except OSError as exc:
            raise VerilatorFrontendError(
                f"Could not execute Verilator: {exc}"
            ) from exc

        if result.returncode != 0:
            diagnostics = "\n".join(
                part
                for part in (result.stdout, result.stderr)
                if part
            )

            raise VerilatorFrontendError(
                "Verilator analysis failed.\n"
                f"Exit code: {result.returncode}\n"
                f"{diagnostics}"
            )

        if not xml_path.exists():
            raise VerilatorFrontendError(
                "Verilator completed without generating XML."
            )

        return (
            xml_path.read_text(encoding="utf-8"),
            command,
            result,
        )

    def _build_design(
        self,
        xml_content: str,
        language: str,
        source_map: dict[str, str],
        workdir: Path,
    ):
        """Convert Verilator XML into RTL IR and restore source paths."""

        try:
            design = self.xml_parser.parse(
                xml_content=xml_content,
                source_file=None,
                language=language,
            )

        except VerilatorXMLParserError as exc:
            raise VerilatorFrontendError(
                f"Could not convert Verilator XML: {exc}"
            ) from exc

        self._remap_design_locations(
            design=design,
            source_map=source_map,
            workdir=workdir,
        )

        return design

    @staticmethod
    def _remap_design_locations(
        design,
        source_map: dict[str, str],
        workdir: Path,
    ) -> None:
        """Replace temporary/resolved paths with user source paths."""

        normalized_map = {
            str(Path(original).resolve()): display
            for original, display in source_map.items()
        }

        def remap(location):
            if location is None or not location.file:
                return

            raw_path = Path(location.file)

            if raw_path.is_absolute():
                resolved = raw_path.resolve()
            else:
                resolved = (workdir / raw_path).resolve()

            replacement = normalized_map.get(str(resolved))

            if replacement is not None:
                location.file = replacement

        for module in design.modules:
            remap(module.location)

            for port in module.ports:
                remap(port.location)

            for signal in module.signals:
                remap(signal.location)

            for parameter in module.parameters:
                remap(parameter.location)

            for instance in module.instances:
                remap(instance.location)

            for process in module.processes:
                remap(process.location)

        for evidence in design.evidence:
            remap(evidence.location)

    @staticmethod
    def _validate_defines(
        defines: Mapping[str, str | int | None] | None,
    ) -> None:
        if defines is None:
            return

        for name, value in defines.items():
            if not name or not name.replace("_", "a").isalnum():
                raise ValueError(
                    f"Invalid preprocessor definition name: {name!r}"
                )

            if value is not None and "\n" in str(value):
                raise ValueError(
                    f"Invalid newline in definition: {name}"
                )

    def _validate_timeout(self, timeout: float | None) -> float:
        effective_timeout = (
            self.timeout if timeout is None else timeout
        )

        if effective_timeout <= 0:
            raise ValueError("Timeout must be greater than zero.")

        return effective_timeout

    @staticmethod
    def _execution_metadata(command, result) -> dict:
        return {
            "frontend": "verilator_frontend",
            "tool": "verilator",
            "command": command,
            "return_code": result.returncode,
            "stdout": result.stdout,
            "stderr": result.stderr,
        }

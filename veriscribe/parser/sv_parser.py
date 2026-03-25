"""Main SVParser class for the parser subsystem.

This module provides the primary interface between pyslang (the slang C++
parser's Python bindings) and VeriScribe's internal documentation model.
"""

from __future__ import annotations

import contextlib
import logging
from pathlib import Path
from typing import Any

import pyslang

from veriscribe.config import InputConfig
from veriscribe.parser._types import Diagnostic, ParseResult, SymbolInfo, TriviaInfo
from veriscribe.parser.ast_visitors import ASTVisitor
from veriscribe.parser.trivia import TriviaExtractor

# Re-export the dataclasses so downstream code can do
# ``from veriscribe.parser.sv_parser import SymbolInfo``.
__all__ = [
    "Diagnostic",
    "ParseResult",
    "SVParser",
    "SymbolInfo",
    "TriviaInfo",
]

_log = logging.getLogger("veriscribe.parser")


class SVParser:
    """Wraps pyslang to parse SystemVerilog files and return structured SymbolInfo trees.

    This is the primary interface between the slang C++ parser and VeriScribe.
    It handles compilation setup, AST traversal, and trivia extraction.

    Args:
        config: Input configuration with include paths, defines, etc.
    """

    def __init__(self, config: InputConfig | None = None) -> None:
        """Initialise the parser with optional configuration.

        Args:
            config: Input configuration.  When ``None`` a default
                ``InputConfig`` is used.
        """
        if config is None:
            config = InputConfig()
        self.include_paths: list[Path] = [Path(p) for p in config.include_paths]
        self.defines: dict[str, str | int | bool] = dict(config.defines)
        self.encoding: str = config.file_encoding

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def parse_files(self, paths: list[Path]) -> ParseResult:
        """Parse multiple SV files as a single compilation unit.

        All files are compiled together so that cross-references (packages,
        module instantiations, etc.) resolve correctly.

        Args:
            paths: List of ``.sv`` / ``.svh`` file paths to parse.

        Returns:
            A ``ParseResult`` with all top-level symbols and diagnostics.
        """
        trees: list[pyslang.SyntaxTree] = []
        for p in paths:
            try:
                tree = pyslang.SyntaxTree.fromFile(str(p))
                trees.append(tree)
            except Exception:
                _log.warning("Failed to read %s, skipping.", p)

        return self._compile_and_extract(trees, paths)

    def parse_file(self, path: Path) -> ParseResult:
        """Parse a single file (convenience wrapper).

        Args:
            path: Path to a ``.sv`` / ``.svh`` file.

        Returns:
            A ``ParseResult`` for the given file.
        """
        return self.parse_files([path])

    def parse_text(self, text: str, file_name: str = "source") -> ParseResult:
        """Parse SystemVerilog source from an in-memory string.

        Useful for testing and small code snippets.

        Args:
            text: The SystemVerilog source text.
            file_name: A virtual file name used in diagnostics.

        Returns:
            A ``ParseResult``.
        """
        tree = pyslang.SyntaxTree.fromText(text)
        return self._compile_and_extract([tree], [Path(file_name)])

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------

    def _compile_and_extract(
        self,
        trees: list[pyslang.SyntaxTree],
        paths: list[Path],
    ) -> ParseResult:
        """Create a compilation, extract symbols and diagnostics.

        Args:
            trees: Already-parsed syntax trees.
            paths: Corresponding file paths (used in the result).

        Returns:
            A fully-populated ``ParseResult``.
        """
        comp = pyslang.Compilation()
        for tree in trees:
            comp.addSyntaxTree(tree)

        # Configure include search directories.
        sm = comp.sourceManager
        user_dirs = [str(p) for p in self.include_paths]
        for d in user_dirs:
            sm.addUserDirectories(d)

        # -- Diagnostics ------------------------------------------------
        diagnostics = self._collect_diagnostics(comp)
        has_error = any(d.severity == "error" for d in diagnostics)

        # -- Symbol extraction -----------------------------------------
        trivia_ext = TriviaExtractor(comp.sourceManager)
        visitor = ASTVisitor(trivia_ext, comp.sourceManager)

        symbols: list[SymbolInfo] = []

        # 1. Top-level instantiated modules / programs
        root = comp.getRoot()
        for inst in root.topInstances:
            sym_info = visitor.visit(inst)
            if sym_info is not None:
                symbols.append(sym_info)

        # 2. Packages
        for pkg in comp.getPackages():
            if pkg.name in ("std",):
                continue
            sym_info = visitor.visit(pkg)
            if sym_info is not None:
                symbols.append(sym_info)

        # 3. Compilation-unit scope (classes, standalone typedefs, etc.)
        for cu in root.compilationUnits:
            visitor.visit_compilation_unit(cu, symbols)

        # 4. Uninstantiated definitions (interfaces, modules not in topInstances)
        #    For modules/interfaces that are instantiated (but not top-level),
        #    find their instance body and extract the full structure (ports, params, etc.).
        top_names = {s.name for s in symbols}
        sub_instances: dict[str, Any] = {}
        self._find_all_sub_instances(root, sub_instances)

        for defn in comp.getDefinitions():
            if defn.name in top_names:
                continue
            # If this definition has an instantiation in the hierarchy, extract
            # from the instance body to get ports/parameters/members.
            if defn.name in sub_instances:
                inst_sym = sub_instances[defn.name]
                sym_info = visitor.visit(inst_sym)
                # The instance visitor uses the instance name (e.g. "u_rx");
                # rename to the definition name (e.g. "uart_rx").
                if sym_info is not None and sym_info.name != defn.name:
                    sym_info.name = defn.name
                    sym_info.qualified_name = defn.name
            else:
                sym_info = visitor.visit_definition(defn)
            if sym_info is not None:
                symbols.append(sym_info)

        return ParseResult(
            file_paths=list(paths),
            symbols=symbols,
            diagnostics=diagnostics,
            success=not has_error,
        )

    @staticmethod
    def _find_all_sub_instances(
        root: Any,
        result: dict[str, Any],
    ) -> None:
        """Locate module and interface instances inside the design hierarchy.

        Walks the top instances recursively and records the first
        ``InstanceSymbol`` found for each module or interface definition.
        This allows non-top-level modules (e.g. uart_rx instantiated inside
        uart_ctrl) to be extracted with their full port/parameter lists.

        Args:
            root: The pyslang ``RootSymbol``.
            result: Dict mapping definition name to the instance symbol.
        """
        for top_inst in root.topInstances:
            body = getattr(top_inst, "body", None)
            if body is None:
                continue

            def _walker(sym: Any) -> bool:
                try:
                    kind_name = str(sym.kind).rsplit(".", 1)[-1]
                except Exception:
                    return False
                if kind_name == "Instance" and (
                    getattr(sym, "isInterface", False) or getattr(sym, "isModule", False)
                ):
                    def_name = ""
                    try:
                        b = sym.body
                        def_name = b.name if b else ""
                    except Exception:
                        pass
                    if def_name and def_name not in result:
                        result[def_name] = sym
                    return False
                return kind_name in ("InstanceBody",)

            with contextlib.suppress(Exception):
                body.visit(_walker)

    @staticmethod
    def _collect_diagnostics(comp: pyslang.Compilation) -> list[Diagnostic]:
        """Extract diagnostics from a compilation.

        Args:
            comp: The pyslang compilation.

        Returns:
            A list of ``Diagnostic`` objects.
        """
        sm = comp.sourceManager
        result: list[Diagnostic] = []
        for diag in comp.getAllDiagnostics():
            is_error: bool = diag.isError()
            severity = "error" if is_error else "warning"

            loc = diag.location
            file_path: Path | None = None
            line: int | None = None
            column: int | None = None
            try:
                fname = sm.getFileName(loc)
                file_path = Path(fname) if fname else None
                line = sm.getLineNumber(loc)
                column = sm.getColumnNumber(loc)
            except Exception:
                pass

            code_str = str(diag.code)
            try:
                args_str = ", ".join(str(a) for a in diag.args) if diag.args else ""
            except Exception:  # noqa: BLE001
                args_str = ""
            message = f"{code_str}: {args_str}" if args_str else code_str

            result.append(
                Diagnostic(
                    severity=severity,
                    message=message,
                    file_path=file_path,
                    line=line,
                    column=column,
                )
            )
        return result

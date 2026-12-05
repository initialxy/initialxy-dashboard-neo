"""Structural import-boundary invariants (TODO 6.4).

The codebase claims several boundaries in prose — ARCH §5.1 (the typed
contract is the only HTTP path), A-1 (everything talks to the display
controller, never to the hardware), A-3 (the vendor library is quarantined
behind the provider protocol). Prose rots; these `ast` assertions fail
loudly the moment a change crosses a line.
"""

from __future__ import annotations

import ast
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SERVER = REPO / "server"
SCRIPTS = REPO / "scripts"


def _py_files(root: Path) -> list[Path]:
    """Every .py under `root`, minus caches."""
    return sorted(p for p in root.rglob("*.py") if "__pycache__" not in p.parts)


def _imports(tree: ast.Module) -> list[tuple[str, int]]:
    """(dotted module, line number) for every import — nested ones included."""
    found: list[tuple[str, int]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.extend((alias.name, node.lineno) for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module is not None:
            found.append((node.module, node.lineno))
    return found


def _is(module: str, root_pkg: str) -> bool:
    """`module` is `root_pkg` itself or a submodule of it."""
    return module == root_pkg or module.startswith(f"{root_pkg}.")


def _function_line_ranges(tree: ast.Module) -> list[tuple[int, int]]:
    """Inclusive line spans of every function body (defs included)."""
    return [
        (node.lineno, node.end_lineno if node.end_lineno is not None else node.lineno)
        for node in ast.walk(tree)
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)
    ]


def test_yfinance_imported_only_by_its_provider() -> None:
    """A-3: the vendor library is quarantined behind the provider protocol —
    only `server/market/yfinance_provider.py` may import `yfinance`."""
    allowed = SERVER / "market" / "yfinance_provider.py"
    offenders: list[str] = []
    for path in _py_files(SERVER) + _py_files(SCRIPTS):
        tree = ast.parse(path.read_text())
        for module, lineno in _imports(tree):
            if _is(module, "yfinance") and path != allowed:
                offenders.append(f"{path.relative_to(REPO)}:{lineno}")
    assert not offenders, f"yfinance must only be imported by its provider: {offenders}"


def test_epaper_never_imported_at_module_top_level() -> None:
    """A-1/FR-21: the vendor driver (PyPI `waveshare-epaper`, module
    `epaper`) is a Pi-only dependency; it may only load inside a function
    (`EPDDisplay.init`), never at import time — the rest of the suite runs
    on machines without the driver."""
    offenders: list[str] = []
    for path in _py_files(SERVER) + _py_files(SCRIPTS):
        tree = ast.parse(path.read_text())
        functions = _function_line_ranges(tree)
        for module, lineno in _imports(tree):
            if _is(module, "epaper"):
                inside_function = any(lo <= lineno <= hi for lo, hi in functions)
                if not inside_function:
                    offenders.append(f"{path.relative_to(REPO)}:{lineno}")
    assert not offenders, f"epaper must never be imported at module level: {offenders}"


def test_render_never_imports_fastapi() -> None:
    """A-2: the renderer is pure (data, settings) → image. It must not know
    the web service exists, so `server/render/` may never import FastAPI."""
    offenders: list[str] = []
    for path in _py_files(SERVER / "render"):
        tree = ast.parse(path.read_text())
        for module, lineno in _imports(tree):
            if _is(module, "fastapi"):
                offenders.append(f"{path.relative_to(REPO)}:{lineno}")
    assert not offenders, f"server/render must not import fastapi: {offenders}"

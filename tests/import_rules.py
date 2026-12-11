"""Static import checker behind tests/test_architecture.py.

It parses every module under src/skrand with ``ast`` (nothing is imported or
run), resolves each import, including relative ones, and compares the layer of
the importing module with the layer it imports.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass
from pathlib import Path

ROOT = "skrand"
ROOT_LAYER = "(root)"

# layer -> layers it may import (its own layer is always allowed).
# A new top-level package under skrand/ must be added here on purpose.
ALLOWED_IMPORTS: dict[str, set[str]] = {
    ROOT_LAYER: set(),
    "core": set(),
    "data": {"core"},
    "services": {"core", "data"},
    "web": {"core", "services"},
    # Composition root and entry point.
    "bootstrap": {"core", "data", "services", "web"},
    "wsgi": {"bootstrap"},
}

# Layers that may use dynamic imports (which this checker cannot follow).
DYNAMIC_IMPORT_ALLOWED = {"bootstrap"}
_DYNAMIC_IMPORT_NAMES = {"__import__", "import_module"}


@dataclass(frozen=True)
class Violation:
    module: str
    detail: str

    def __str__(self) -> str:
        return f"{self.module}: {self.detail}"


def layer_of(module: str) -> str:
    parts = module.split(".")
    if parts[0] != ROOT:
        raise ValueError(f"not a {ROOT} module: {module}")
    return parts[1] if len(parts) > 1 else ROOT_LAYER


def _resolve_from(node: ast.ImportFrom, package: str) -> str | None:
    """Absolute module named by a ``from ... import`` statement."""
    if node.level == 0:
        return node.module
    parts = package.split(".")
    keep = len(parts) - (node.level - 1)
    if keep < 1:
        return None
    base = ".".join(parts[:keep])
    return f"{base}.{node.module}" if node.module else base


def imported_modules(source: str, module: str, is_package: bool) -> set[str]:
    """Every ``skrand`` module the source imports, as dotted names.

    ``from a import b`` yields both ``a`` and ``a.b``, because ``b`` may be a
    submodule (``from skrand import data``).
    """
    package = module if is_package else module.rpartition(".")[0]
    found: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            base = _resolve_from(node, package)
            if base is None:
                continue
            found.add(base)
            found.update(f"{base}.{a.name}" for a in node.names if a.name != "*")
    return {name for name in found if name.split(".")[0] == ROOT}


def _dynamic_import_lines(source: str) -> list[int]:
    lines = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Call):
            func = node.func
            name = func.id if isinstance(func, ast.Name) else getattr(func, "attr", None)
            if name in _DYNAMIC_IMPORT_NAMES:
                lines.append(node.lineno)
    return lines


def check_source(source: str, module: str, is_package: bool = False) -> list[Violation]:
    """Violations for one module's source."""
    layer = layer_of(module)
    if layer not in ALLOWED_IMPORTS:
        return [Violation(module, f"unknown layer {layer!r}; add it to ALLOWED_IMPORTS")]

    violations = []
    allowed = ALLOWED_IMPORTS[layer] | {layer}
    for target in sorted(imported_modules(source, module, is_package)):
        target_layer = layer_of(target)
        if target_layer == ROOT_LAYER:
            continue  # bare "import skrand"; the attribute form is covered by from-imports
        if target_layer not in allowed:
            violations.append(
                Violation(module, f"layer {layer!r} may not import {target!r} (layer {target_layer!r})")
            )
    if layer not in DYNAMIC_IMPORT_ALLOWED:
        for line in _dynamic_import_lines(source):
            violations.append(Violation(module, f"dynamic import on line {line} is not allowed"))
    return violations


def module_name(path: Path, src_root: Path) -> tuple[str, bool]:
    parts = list(path.relative_to(src_root).with_suffix("").parts)
    is_package = parts[-1] == "__init__"
    if is_package:
        parts.pop()
    return ".".join(parts), is_package


def collect_violations(src_root: Path) -> list[Violation]:
    violations: list[Violation] = []
    for path in sorted((src_root / ROOT).rglob("*.py")):
        module, is_package = module_name(path, src_root)
        violations.extend(check_source(path.read_text(encoding="utf-8"), module, is_package))
    return violations

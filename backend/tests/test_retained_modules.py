"""Spec 0101 — o que permanece não depende do monitoramento, que sai na #535 (AC01 e AC04)."""

import ast
import subprocess
import sys
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[1]
APP = BACKEND / "app"
RETIRED = ("app.products", "app.monitoring", "app.marketplace")
# main.py monta as rotas das duas partes até a #535.
RETAINED_FILES = sorted(
    path for path in APP.rglob("*.py")
    if path != APP / "main.py" and path.relative_to(APP).parts[0] not in ("products", "monitoring", "marketplace")
)


def _imported(source: str) -> set[str]:
    names: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0, "use import absoluto"
            names.update(f"{node.module}.{alias.name}" for alias in node.names)
    return names


def _retired(names: set[str]) -> list[str]:
    return sorted(name for name in names if name.startswith(tuple(f"{package}." for package in RETIRED)) or name in RETIRED)


def test_guard_recognizes_every_import_form() -> None:
    source = "import app.products.models\nfrom app import monitoring\ndef f():\n    from app.marketplace.url import x\n"
    assert _retired(_imported(source)) == ["app.marketplace.url.x", "app.monitoring", "app.products.models"]


def test_retained_modules_do_not_import_monitoring() -> None:
    assert len(RETAINED_FILES) > 40
    offenders = {
        path.relative_to(APP).as_posix(): found
        for path in RETAINED_FILES
        if (found := _retired(_imported(path.read_text(encoding="utf-8"))))
    }
    assert offenders == {}


@pytest.mark.parametrize("module", [
    "app.auth.provision",
    "app.discovery.favorite_models",
    "app.monitoring.worker",
    "app.products.models",
    "app.research.cleanup",
    "app.research.models",
])
def test_module_loaded_alone_resolves_every_foreign_key(module: str) -> None:
    """Um processo isolado (worker, limpeza, comandos) só carrega os próprios imports."""
    code = (
        f"import {module}\n"
        "from app.db import Base\n"
        "print([key.column.table.name for table in Base.metadata.tables.values() for key in table.foreign_keys])\n"
    )
    result = subprocess.run(
        [sys.executable, "-c", code], cwd=BACKEND, capture_output=True, text=True, timeout=60, check=False,
    )
    assert result.returncode == 0, result.stderr

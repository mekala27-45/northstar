"""Scan authored source, templates, prose and workbook cell text."""
from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path

from openpyxl import load_workbook

SKIP = {".git", ".venv", "node_modules", ".next", "out", "__pycache__", "target", "dbt_packages", ".mypy_cache", ".ruff_cache", "warehouse-docs", ".cache", ".qa", "playwright-report", "test-results"}
TEXT = {".py", ".md", ".j2", ".tsx", ".ts", ".css", ".sql", ".yml", ".yaml", ".toml"}


def check_text(text: str) -> bool:
    return chr(0x2014) not in text


def authored_files(root: Path) -> Iterator[Path]:
    for directory, folders, names in os.walk(root):
        folders[:] = [name for name in folders if name not in SKIP]
        for name in names:
            yield Path(directory) / name


def check(root: Path) -> list[str]:
    checked = []
    for path in authored_files(root):
        relative = path.relative_to(root)
        if not path.is_file() or any(part in SKIP for part in relative.parts):
            continue
        if path.suffix in TEXT:
            if not check_text(path.read_text(encoding="utf-8")):
                raise ValueError(f"Prohibited dash: {relative}")
            checked.append(str(relative))
        elif path.suffix == ".xlsx" and "exports" in relative.parts:
            workbook = load_workbook(path, read_only=True)
            for sheet in workbook:
                for row in sheet.iter_rows(values_only=True):
                    if any(isinstance(v, str) and not check_text(v) for v in row):
                        raise ValueError(f"Prohibited dash in {relative}:{sheet.title}")
            workbook.close()
            checked.append(str(relative))
    if not checked:
        raise ValueError("No authored files were found")
    return checked


if __name__ == "__main__":
    print(f"Checked {len(check(Path(__file__).resolve().parents[1]))} files")

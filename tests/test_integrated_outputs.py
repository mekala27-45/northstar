from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest
from openpyxl import load_workbook

from packages.assistant.evaluate import evaluate
from packages.assistant.grammar import parse_question
from packages.assistant.service import answer
from packages.exports.build import build as build_exports
from packages.pipeline import assemble, write_manifest
from packages.render.build import render
from scripts.check_published_numbers import check

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def built_manifest() -> dict:
    if not (ROOT / "results/questions.json").exists():
        pytest.fail("The question pipeline must execute before integration verification")
    evaluation = evaluate(ROOT)
    assert evaluation["passed"] == evaluation["total"] == 60
    manifest = assemble(ROOT)
    manifest["exports"] = build_exports(ROOT, manifest)
    write_manifest(ROOT, manifest)
    render(ROOT, manifest)
    return manifest


def test_claim_gate_clean_and_deliberate_document_tamper(built_manifest: dict) -> None:
    assert check(ROOT)["questions"] == 12
    path = ROOT / "report/memo.md"
    before = path.read_text(encoding="utf-8")
    try:
        path.write_text(before + "\nInvented result: 1234567\n", encoding="utf-8")
        with pytest.raises(ValueError, match="differs"):
            check(ROOT)
    finally:
        path.write_text(before, encoding="utf-8")


def test_claim_gate_detects_browser_drift(built_manifest: dict) -> None:
    path = ROOT / "web/public/data/manifest.json"
    before = path.read_text(encoding="utf-8")
    try:
        path.write_text("{}", encoding="utf-8")
        with pytest.raises(ValueError, match="browser"):
            check(ROOT)
    finally:
        path.write_text(before, encoding="utf-8")


def test_executive_workbook_summary_formulas_and_native_tables(built_manifest: dict) -> None:
    workbook = load_workbook(ROOT / "exports/northstar-executive.xlsx", read_only=False)
    expected = json.loads((ROOT / "exports/workbook_expected.json").read_text())
    assert workbook.sheetnames == ["Summary", "Monthly", "Categories", "States", "Order data", "Notes"]
    for cell in expected:
        assert workbook["Summary"][cell].data_type == "f"
        assert "Monthly!" in workbook["Summary"][cell].value
    for name in ["Monthly", "Categories", "States"]:
        assert len(workbook[name].tables) == 1
    assert workbook["Summary"]._charts
    assert len(workbook["Summary"].conditional_formatting) == 2
    assert workbook["Order data"].max_row == built_manifest["metadata"]["order_count"] + 1
    workbook.close()


@pytest.mark.libreoffice
def test_native_recalculation_and_source_mutation(tmp_path: Path, built_manifest: dict) -> None:
    executable = shutil.which("soffice")
    if not executable:
        candidate = Path(r"C:\Program Files\LibreOffice\program\soffice.exe")
        executable = str(candidate) if candidate.exists() else None
    if not executable:
        pytest.skip("LibreOffice executable unavailable")
    source = ROOT / "exports/northstar-executive.xlsx"
    converted = tmp_path / "recalculated"
    converted.mkdir()
    subprocess.run([executable, f"-env:UserInstallation={(tmp_path / 'profile').as_uri()}", "--headless",
                    "--convert-to", "xlsx", "--outdir", str(converted), str(source)], check=True, capture_output=True, timeout=150)
    expected = json.loads((ROOT / "exports/workbook_expected.json").read_text())
    values = load_workbook(converted / source.name, data_only=True, read_only=True)
    for cell, target in expected.items():
        assert values["Summary"][cell].value == pytest.approx(target, rel=1e-8)
    values.close()
    mutable = load_workbook(source)
    mutable["Monthly"]["C2"] = float(mutable["Monthly"]["C2"].value or 0) + 123.45
    mutated = tmp_path / "mutated.xlsx"
    mutable.save(mutated)
    mutable.close()
    subprocess.run([executable, f"-env:UserInstallation={(tmp_path / 'profile2').as_uri()}", "--headless",
                    "--convert-to", "xlsx", "--outdir", str(converted), str(mutated)], check=True, capture_output=True, timeout=150)
    changed = load_workbook(converted / "mutated.xlsx", data_only=True, read_only=True)
    assert changed["Summary"]["B6"].value == pytest.approx(expected["B6"] + 123.45, rel=1e-8)
    changed.close()


@pytest.mark.parametrize("question", ["Orders after July", "Orders in December", "Orders by banana", "Orders for ZZ", "Orders in 2016 2017 2018", "Orders and freight value"])
def test_unrecognized_constraints_are_not_silently_ignored(question: str) -> None:
    assert parse_question(ROOT, question)["status"] == "clarification"


def test_paid_backend_disabled_before_dispatch(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("NORTHSTAR_LLM_BUDGET_USD", "0")
    assert answer(ROOT, "orders", backend="litellm")["status"] == "refused"
    assert answer(ROOT, "orders", backend="unknown")["status"] == "error"

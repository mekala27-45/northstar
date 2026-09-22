import re
from pathlib import Path

import pytest

from packages.pipeline import STAGES
from packages.render.build import outputs
from scripts.check_no_em_dash import check as dash_gate
from scripts.check_no_em_dash import check_text as no_dash
from scripts.check_vocabulary import check as word_gate
from scripts.check_vocabulary import check_text as no_buzzwords


def test_render_refuses_empty_evidence(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        outputs(tmp_path, {})


@pytest.mark.parametrize("checker,allowed,bad", [
    (no_dash, "An observed purchase", "An observed" + chr(0x2014) + "purchase"),
    (no_buzzwords, "Use the warehouse", "We " + "lever" + "age data"),
])
def test_prose_gate_pass_and_deliberate_violation(checker, allowed: str, bad: str) -> None:
    assert checker(allowed)
    assert not checker(bad)


@pytest.mark.parametrize("gate", [dash_gate, word_gate])
def test_prose_gate_refuses_nothing(tmp_path: Path, gate) -> None:
    with pytest.raises(ValueError):
        gate(tmp_path)


def test_makefile_and_dag_use_identical_pipeline_order() -> None:
    root = Path(__file__).resolve().parents[1]
    makefile = (root / "Makefile").read_text()
    dependencies = dict(re.findall(r"^(\w+):\s*(\w*)$", makefile, re.M))
    assert dependencies["data"] == ""
    assert all(dependencies[b] == a for a, b in zip(STAGES, STAGES[1:]))
    dag = (root / "dags/northstar.py").read_text()
    assert "from packages.pipeline import STAGES" in dag
    assert "for stage in STAGES" in dag

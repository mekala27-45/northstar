"""Recompute evidence without deleting source inputs or the audit ledger."""
from pathlib import Path

from packages.pipeline import STAGES, run_stage

root = Path(__file__).resolve().parents[1]
for stage in STAGES:
    run_stage(stage, root)
print("Canonical evidence rederived and publication gate verified.")

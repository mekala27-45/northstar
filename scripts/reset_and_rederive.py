"""Recompute evidence without deleting source inputs or the audit ledger."""
import sys
from pathlib import Path


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root))

    from packages.pipeline import STAGES, run_stage

    for stage in STAGES:
        run_stage(stage, root)
    print("Canonical evidence rederived and publication gate verified.")


if __name__ == "__main__":
    main()

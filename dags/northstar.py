"""The Airflow runner uses exactly the tested CLI stage order."""
from datetime import datetime

from airflow import DAG
from airflow.providers.standard.operators.bash import BashOperator

from packages.pipeline import STAGES

with DAG("northstar", start_date=datetime(2026, 1, 1), schedule="@daily", catchup=False,
         max_active_runs=1, tags=["analytics", "olist"]) as dag:
    previous = None
    for stage in STAGES:
        current = BashOperator(task_id=stage, bash_command=f"uv run python -m packages.pipeline {stage}")
        if previous is not None:
            previous >> current
        previous = current

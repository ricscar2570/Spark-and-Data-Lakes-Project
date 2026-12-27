"""Manual, synthetic-only integration DAG. Never loads the legacy scripts."""
from datetime import datetime, timezone
import os
from pathlib import Path
import subprocess
from airflow import DAG
from airflow.operators.python import PythonOperator

ROOT = Path(__file__).resolve().parents[1]


def generate(**context):
    audit = ROOT / ".local" / "dag" / str(context["dag_run"].id) / str(context["ti"].try_number)
    subprocess.run([os.environ["SPARK_PYTHON"], "-m", "governance.scale",
                    "--users", "100", "--audit", str(audit)], cwd=ROOT, check=True)
    manifest, = audit.glob("*/quality.json")
    return str(manifest)


def check_manifest(ti):
    subprocess.run([os.environ["GX_PYTHON"], "-m", "governance.quality",
                    ti.xcom_pull(task_ids="publish")], cwd=ROOT, check=True)


with DAG("stedi_research", start_date=datetime(2025, 1, 1, tzinfo=timezone.utc),
         schedule=None, catchup=False, max_active_runs=1) as dag:
    PythonOperator(task_id="publish", python_callable=generate, retries=1) >> PythonOperator(
        task_id="validate", python_callable=check_manifest)

# STEDI | Data Governance, Privacy & Data Quality Engineering

**Can thousands of people exercise at the same instant without mixing their sensor readings?** STEDI resolves device and account identities before pairing, enforces research consent at event time and verifies the exact release after reading it back from Iceberg.

[Verification runs](../../actions/workflows/governance.yml) · [Measured results](evidence/README.md) · [Policy and data dictionary](docs/policy.md) · [Operations](docs/operations.md)

## A concrete failure case

At 09:00 Alice's trainer reports a distance and Bob's phone reports acceleration. A time-only join invents a measurement. Here both readings are counted as unpaired. At the same instant, if both users send both readings, the result contains exactly two pairs. The [integration tests](tests/test_spark.py) cover both cases.

```mermaid
flowchart TD
    A["Typed sensor events"] --> J["Resolve kind and source"]
    R["Unique identity snapshot"] --> J
    J --> P["Check consent at event time and erasure"]
    P --> G["Group by pseudonym and UTC millisecond"]
    P --> Q["Rejection counts"]
    G --> Q
    G --> C["Reconcile against source manifest"]
    Q --> C
    C --> I["Private Iceberg candidate"]
    I --> V["Read back and compare"]
    V --> F["Atomic Parquet release"]
    V --> L["Aggregate metrics and lineage"]
```

## Run locally

Use synthetic data only. The Compose smoke test builds with internet access for dependencies, then runs with networking disabled. No AWS credentials are needed.

```bash
docker compose run --build --rm verify
```

Alternatively use Linux, Python 3.12 and Java 17 from the repository root.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r governance/requirements.txt
export SPARK_LOCAL_IP=127.0.0.1 ICEBERG_JAR="$PWD/.local/iceberg.jar"
mkdir -p .local
bash scripts/iceberg.sh
python -m pytest -q tests
python -m governance.scale --users 100000
```

The scale command generates data in Spark, checks every accepted pair and discards its temporary lake. To exercise a file-based release instead, create the 1,000-row fixture and use the exact source count.

```bash
python -m scripts.fixture
python -m governance.batch .local/fixture/events .local/fixture/registry.json \
  .local/fixture/test.key .local/release --expected 1000
```

Expect 360 pairs in `.local/release/current.parquet`, 180 denied and 100 erased source events. The other 720 readings form the 360 pairs. A small input sample can be regenerated without committing any keys or subject records.

## What is verified

| Component | Evidence |
| --- | --- |
| Identity and policy | Strict keys, bounds, Hypothesis properties, temporal consent and full-subject exclusion |
| PySpark and Iceberg | Mixed histories, collisions, exact replay, empty replacement, failed gates and full readback |
| Great Expectations | Seven checks on the scale manifest and a deliberately corrupted result |
| Airflow | Manual synthetic DAG exercised with dag.test() |
| Terraform | Three example storage zones with mocked provider tests only |
| Observability | GitHub job summary, Prometheus text and local OpenLineage run events |

## Scope and provenance

This is an independent local extension of the [original STEDI exercise](https://github.com/ricscar2570/Spark-and-Data-Lakes-Project/tree/90e8e2a0a6eda3f375a512f1ea8081d3691cdd75). The root PySpark scripts, SQL, Glue configuration, legacy requirements and screenshots remain historical material. **Do not run those scripts for this demo**. They target cloud storage, use inconsistent identity keys and include a time-only join. Historical compliance claims have not been established. The new path uses normalized synthetic inputs and pseudonymous outputs. It provides no regulatory certification or production deployment.

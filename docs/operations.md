# Operating the local demonstration

Run from the root of a clean checkout. Use isolated environments for the Spark engine, Airflow and Great Expectations (GX). The CI workflow contains the exact commands. With the root quickstart environment active, run the full suite as follows.

```bash
python -m venv .venv-gx
export GX_PYTHON="$PWD/.venv-gx/bin/python" GX_ANALYTICS_ENABLED=false
"$GX_PYTHON" -m pip install great_expectations==1.5.11 coverage==7.13.3
bash scripts/check.sh
python -m scripts.summary
```

The coverage gate includes every module in governance, including the batch and benchmark entry points and GX. Airflow and the container are separate integration checks. GX validates the synthetic benchmark manifest with known ratios. Never impose those ratios on new data. The general batch command validates its own accounting and compares row multisets in both directions.

## Publication and recovery

1. Use a private local directory, a consistent full source snapshot, and a trusted independent manifest count. Keep the key outside version control. The fixture key is for tests only.
2. Use one writer per output root and process snapshots in increasing order. The Linux file lock excludes overlapping releases. It cannot detect stale inputs. A trusted orchestrator must prevent out-of-order policy snapshots. A row count alone cannot detect an equal-size source substitution.
3. The batch command materializes a private Iceberg candidate, verifies it, writes a single Parquet file, verifies it again, and replaces current.parquet atomically on the same filesystem. The single file is a local-consumer convenience and a scaling limit. No incremental merge is used.
4. For a withdrawal or erasure, suspend access, update the complete registry, and rebuild. Verify the aggregate report and affected subject exclusion before restoring access. On error, keep access suspended. A pre-replacement failure leaves the prior file in place, which may contain withdrawn records. Never restore an older policy snapshot blindly.
5. The filesystem and audit log are separate writes. A crash after replacement may leave incomplete evidence. Treat missing COMPLETE as an incident, reconcile and rerun from the latest authoritative inputs. Protect and clean temporary directories, old releases and keys.

## Evidence and boundaries

Each audited run emits local OpenLineage START and COMPLETE or FAIL events in lineage.jsonl. Events contain logical dataset names. No metadata service is contacted. A successful run writes quality.json and a Prometheus text snapshot in quality.prom. Inspect the latest successful run per release and avoid summing historical gauges. The GitHub Actions summary displays the large benchmark. Failures before audit initialization are reported by process exit status.

The Airflow DAG is manually scheduled and exercises only the synthetic benchmark followed by independent GX validation. The Terraform example models three encrypted, private storage zones. Only formatting, provider initialization, validation and mocked plans are in CI. The legacy scripts never participate. No AWS credentials, OIDC, provisioning, telemetry destination or deployment job are required.

For production, address source attestation, key custody, retention, multi-device mappings, authorization, immutable audit storage, skew and recovery objectives. Reassess the research purpose and legal basis before using any real records.

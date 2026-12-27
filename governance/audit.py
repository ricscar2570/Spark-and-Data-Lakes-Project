"""Aggregate-only quality evidence and local OpenLineage events."""
from datetime import datetime, timezone
import json
from uuid import uuid4

PRODUCER = "https://github.com/ricscar2570/Spark-and-Data-Lakes-Project"


def lineage(run, state):
    def dataset(name):
        return {"namespace": "file:///stedi", "name": name}

    return {"eventTime": datetime.now(timezone.utc).isoformat(), "eventType": state,
            "run": {"runId": run}, "job": dataset("governance.research.v1"),
            "producer": PRODUCER,
            "schemaURL": "https://openlineage.io/spec/2-0-2/OpenLineage.json#/definitions/RunEvent",
            "inputs": [dataset(n) for n in ("events", "registry")],
            "outputs": [dataset("lake.stedi.research")] if state == "COMPLETE" else []}


def audited(root, action):
    run = str(uuid4())
    folder = root / run
    folder.mkdir(parents=True)

    def emit(state):
        with (folder / "lineage.jsonl").open("a") as stream:
            print(json.dumps(lineage(run, state)), file=stream)

    emit("START")
    try:
        result = action()
        (folder / "quality.json").write_text(json.dumps(result, sort_keys=True))
        (folder / "quality.prom").write_text("".join(
            f'stedi_input_events{{decision="{name}"}} {n}\n'
            for name, n in sorted(result["decisions"].items())))
        emit("COMPLETE")
        return result
    except Exception:
        emit("FAIL")
        raise

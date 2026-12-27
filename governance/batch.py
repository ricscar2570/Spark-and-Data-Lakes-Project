"""Publish a verified, local synthetic Parquet snapshot to a single-reader directory."""
import argparse
from dataclasses import fields
import fcntl
import json
import os
from pathlib import Path
import tempfile
from pyspark import StorageLevel
from .audit import audited
from .engine import classify, publish, session
from .policy import Subject, FIELDS


def subjects(path):
    def unique(pairs):
        record = dict(pairs)
        if len(pairs) != len(record):
            raise ValueError("duplicate key")
        return record
    records = json.loads(path.read_text(), object_pairs_hook=unique)
    names = {f.name for f in fields(Subject)}
    if not isinstance(records, list) or not all(isinstance(r, dict) and set(r) == names for r in records):
        raise ValueError("registry schema drift")
    return [Subject(**r) for r in records]


def rebuild(spark, events, people, key, declared):
    if type(declared) is not int or declared < 1:
        raise ValueError("expected positive manifest count")
    grouped = classify(events, people, key).persist(StorageLevel.DISK_ONLY)
    try:
        counts = publish(grouped, declared)
        actual = spark.table("lake.stedi.research")
        expected = grouped.where("reason = 'paired'").select(*FIELDS)
        if (tuple(actual.columns) != FIELDS or actual.exceptAll(expected).count()
                or expected.exceptAll(actual).count()):
            raise ValueError("release mismatch")
        return actual, {"events": declared, "decisions": counts,
                        "pairs": counts.get("paired", 0)//2}
    finally:
        grouped.unpersist()


def export(spark, root, events, people, key, declared):
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    output = root/"current.parquet"
    with (root/".writer").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)

        def action():
            actual, report = rebuild(spark, events, people, key, declared)
            with tempfile.TemporaryDirectory(dir=root) as staging:
                target = Path(staging)/"release"
                actual.coalesce(1).write.parquet(target.as_uri())
                part, = target.glob("*.parquet")
                check = spark.read.parquet(part.as_uri())
                if (tuple(check.columns) != FIELDS or check.exceptAll(actual).count()
                        or actual.exceptAll(check).count()):
                    raise ValueError("export mismatch")
                os.chmod(part, 0o600)
                os.replace(part, output)
            return report
        return audited(root/"audit", action)


def main():
    parser = argparse.ArgumentParser()
    for name in ("events", "registry", "key", "output"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--expected", type=int, required=True)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as root:
        spark = session(root)
        try:
            events = spark.read.parquet(args.events.resolve(strict=True).as_uri())
            print(json.dumps(export(spark, args.output.resolve(), events, subjects(args.registry),
                                    args.key.read_bytes(), args.expected)))
        finally:
            spark.stop()


if __name__ == "__main__":
    main()

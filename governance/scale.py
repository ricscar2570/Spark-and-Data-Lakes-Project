"""Synthetic collision benchmark. Every subject shares the same 50 ticks."""
import argparse
import json
import secrets
import tempfile
import time
from pathlib import Path
from pyspark import StorageLevel
from pyspark.sql import functions as F
from .audit import audited
from .engine import session, classify, publish
from .policy import Subject, token, FIELDS

BASE = 1700000000000


def fixture(spark, users):
    people = [Subject(str(i), f"d{i}", f"a{i}", BASE + 5, BASE + 45, i % 10 == 0)
              for i in range(users)]
    events = spark.range(users * 100, numPartitions=16).selectExpr(
        f"id % {users} as u", f"id div {users} as slot").selectExpr(
        "if(slot%2=0,'step','acc') kind", "concat(if(slot%2=0,'d','a'),u) source",
        f"{BASE}L + (slot div 2) ts_ms",
        "double(if(slot%2=0,u%10000,u%101)) value",
        "if(slot%2=0,null,double(u div 10000)) y",
        "if(slot%2=0,null,double(slot div 2)) z")
    return people, events


def run(spark, users):
    if users < 10 or users % 10 or users > 100000:
        raise ValueError("use multiples of 10 up to 100000")
    key = secrets.token_bytes(32)
    people, events = fixture(spark, users)
    start = time.perf_counter()
    grouped = classify(events, people, key).persist(StorageLevel.DISK_ONLY)
    expected = dict(erased=10*users, denied=18*users, paired=72*users)

    def gate(pairs, counts):
        if counts != expected:
            raise ValueError("policy totals differ")

    counts = publish(grouped, users*100, gate)
    elapsed = time.perf_counter()-start
    grouped.unpersist()
    actual = spark.table("lake.stedi.research")
    oracle = spark.createDataFrame([(token(key, str(i)), i) for i in range(users) if i % 10],
                                   "token string, idx long")
    valid = actual.join(F.broadcast(oracle), "token", "left").where(
        f"idx is not null and ts_ms between {BASE+5} and {BASE+44} and distance=idx%10000 "
        f"and x=idx%101 and y=idx div 10000 and z=ts_ms-{BASE}")
    n = users*36
    if (tuple(actual.columns) != FIELDS or actual.count() != n or
            valid.select("token", "ts_ms").distinct().count() != n):
        raise ValueError("Iceberg readback differs")
    return dict(users=users, events=users*100, decisions=counts, distinct_verified_pairs=n,
                publish_seconds=round(elapsed, 4), events_per_second=round(users*100/elapsed),
                end_to_end_seconds=round(time.perf_counter()-start, 4), spark=spark.version)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--users", type=int, default=100)
    parser.add_argument("--audit", type=Path, default=Path(".local/audit"))
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as root:
        spark = session(root)
        try:
            print(json.dumps(audited(args.audit, lambda: run(spark, args.users)), sort_keys=True))
        finally:
            spark.stop()

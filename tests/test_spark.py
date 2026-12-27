import pytest
from pyspark import StorageLevel
from governance.engine import session, classify, publish
from governance.policy import Subject, SCHEMA, token, FIELDS
from governance.scale import run

KEY = b"q" * 32
A = Subject("alice", "da", "a@example.org", 5)
B = Subject("bob", "db", "b@example.org", 1)
TABLE = "lake.stedi.research"


@pytest.fixture(scope="module")
def spark(tmp_path_factory):
    s = session(tmp_path_factory.mktemp("iceberg"))
    yield s
    s.stop()


def pair(p, time, value):
    return [("step", p.serial, time, value, None, None),
            ("acc", p.account, time, value, 0., -1.)]


def process(spark, rows, people, verify=None):
    df = spark.createDataFrame(rows, SCHEMA)
    grouped = classify(df, people, KEY).persist(StorageLevel.DISK_ONLY)
    try:
        counts = publish(grouped, len(rows), verify)
        data = spark.table(TABLE)
        assert tuple(data.columns) == FIELDS
        return counts, sorted(map(tuple, data.collect()))
    finally:
        grouped.unpersist()


def test_collisions_replay_revoke_erase(spark):
    rows = pair(A, 5, 1.) + pair(B, 5, 2.) + pair(A, 6, 3.)
    expected = sorted([(token(KEY, u), t, v, v, 0., -1.)
                       for u, t, v in [("alice", 5, 1.), ("bob", 5, 2.), ("alice", 6, 3.)]])
    for data in [rows, rows[::-1]]:
        assert process(spark, data, [B, A]) == ({"paired": 6}, expected)

    def fail(*args):
        raise RuntimeError("quality gate")
    with pytest.raises(RuntimeError, match="quality gate"):
        process(spark, rows[:2], [A], fail)
    assert sorted(map(tuple, spark.table(TABLE).collect())) == expected
    revoked = Subject("alice", A.serial, A.account, 5, 6)
    erased = Subject("bob", B.serial, B.account, 1, erased=True)
    assert process(spark, rows, [revoked, erased]) == (
        {"paired": 2, "denied": 2, "erased": 2}, [(token(KEY, "alice"), 5, 1., 1., 0., -1.)])
    assert process(spark, rows, [Subject("alice", A.serial, A.account, None), erased]) == (
        {"denied": 4, "erased": 2}, [])


def test_quarantine(spark):
    rows = (pair(A, 4, 1.) + pair(A, 8, 2.) + pair(A, 8, 3.)[:1] +
            pair(A, 9, 1.)[:1]*2 + pair(A, 10, 1.)[:1] + pair(B, 10, 1.)[1:] +
            pair(B, 11, 1.) + pair(A, 12, 1.))
    bad = [("acc", A.account, 15, v, 0., 0.) for v in [None, float("nan"), float("inf"), -101.]]
    bad += [("step", A.serial, None, 1., None, None), ("step", A.serial, 12, -1., None, None),
            ("step", A.serial, 11, 0., 1., None), ("other", "da", 10, 1., None, None)]
    counts, result = process(spark, rows+bad, [A])
    assert counts == {"denied": 2, "conflict": 5, "invalid": 8, "unknown": 3,
                      "unpaired": 1, "paired": 2}
    assert result == [(token(KEY, "alice"), 12, 1., 1., 0., -1.)]


def test_cross_user_half_pairs(spark):
    assert process(spark, pair(A, 12, 1.)[:1]+pair(B, 12, 2.)[1:], [A, B]) == (
        {"unpaired": 2}, [])


def test_drift(spark):
    with pytest.raises(ValueError, match="drift"):
        classify(spark.createDataFrame([], SCHEMA + ", email string"), [A], KEY)
    with pytest.raises(ValueError, match="drift"):
        classify(spark.createDataFrame([], SCHEMA.replace("long", "string")), [A], KEY)


def test_scale(spark):
    with pytest.raises(ValueError):
        run(spark, 1)
    assert run(spark, 100)["distinct_verified_pairs"] == 3600


def test_local_release(spark, tmp_path):
    import json
    from dataclasses import asdict, replace
    from governance.batch import subjects, export
    path = tmp_path/"people.json"
    for bad in ['[{"id": 1, "id": 2}]', '[{}]', '{}']:
        path.write_text(bad)
        with pytest.raises(ValueError):
            subjects(path)
    path.write_text(json.dumps([asdict(A)]))
    rows = spark.createDataFrame(pair(A, 5, 1.), SCHEMA)
    root = tmp_path/"out"
    assert export(spark, root, rows, subjects(path), KEY, 2)["pairs"] == 1
    published = root/"current.parquet"
    before = published.read_bytes()
    for n in (0, 3):
        with pytest.raises(ValueError):
            export(spark, root, rows, [A], KEY, n)
        assert before == published.read_bytes()
    assert export(spark, root, rows, [replace(A, erased=True)], KEY, 2)["pairs"] == 0
    assert spark.read.parquet(published.as_uri()).count() == 0
    assert published.stat().st_mode & 0o777 == 0o600


def test_randomized_reference(spark):
    """Independent Python oracle over mixed device histories and timestamp collisions."""
    import random
    from collections import Counter
    rng = random.Random(2026)
    people, rows, expected = [], [], []
    counts = Counter()
    for uid in range(120):
        p = Subject(str(uid), f"d{uid}", f"a{uid}", rng.randrange(6), rng.randrange(10, 20),
                    erased=uid % 13 == 0)
        people.append(p)
        for t in range(20):
            step, acc = pair(p, t, float(uid % 100))
            batch = rng.choice([[step, acc], [step], [acc], [step, acc, acc], [step, acc]])
            rows.extend(batch)
            if p.erased:
                reason = "erased"
            elif not p.grant <= t < p.revoke:
                reason = "denied"
            elif len(batch) == 3:
                reason = "conflict"
            elif len(batch) == 1:
                reason = "unpaired"
            else:
                reason = "paired"
                expected.append((token(KEY, str(uid)), t, step[3], acc[3], 0., -1.))
            counts[reason] += len(batch)
    rng.shuffle(rows)
    assert process(spark, rows, people) == (counts, sorted(expected))

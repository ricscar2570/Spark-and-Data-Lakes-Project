from dataclasses import replace
import json
import pytest
from hypothesis import given, strategies as st
from governance.policy import Subject, registry, token, reconcile, MAX_TIME
from governance.audit import audited

KEY = b"k" * 32
BASE = Subject("u", "d", "a", 0)


@pytest.mark.parametrize("field", ["subject", "serial", "account"])
@pytest.mark.parametrize("bad", [None, "", " ", "A", "A@b", "s ", "a\n", "á", "x"*129,
                                 True, 0, "a/b", "u:1", "x\x00", [], {}, "x,y"])
def test_identity(field, bad):
    with pytest.raises(ValueError, match="identity"):
        registry([replace(BASE, **{field: bad})], KEY)


@pytest.mark.parametrize("field", ["subject", "serial", "account"])
def test_ambiguous(field):
    other = Subject("v", "e", "b", 0)
    with pytest.raises(ValueError, match="identity"):
        registry([BASE, replace(other, **{field: getattr(BASE, field)})], KEY)


@pytest.mark.parametrize("field", ["grant", "revoke"])
@pytest.mark.parametrize("bad", [True, False, -1, MAX_TIME, MAX_TIME+1, 0.1, "1", {}, [], float("nan")])
def test_bad_dates(field, bad):
    with pytest.raises(ValueError, match="time"):
        registry([replace(BASE, **{field: bad})], KEY)


@pytest.mark.parametrize("grant,revoke", [(None, 1), (0, 0), (100, 99)])
def test_bad_order(grant, revoke):
    with pytest.raises(ValueError, match="interval"):
        registry([replace(BASE, grant=grant, revoke=revoke)], KEY)


@pytest.mark.parametrize("value", [None, 0, 1, "true", [], ""])
def test_no_implicit_erasure_casts(value):
    with pytest.raises(ValueError, match="erasure"):
        registry([replace(BASE, erased=value)], KEY)


@pytest.mark.parametrize("key", [None, "s"*32, b"", b"k"*31, 32])
def test_key(key):
    with pytest.raises(ValueError, match="key"):
        registry([BASE], key)


def test_empty():
    with pytest.raises(ValueError, match="empty"):
        registry([], KEY)


@given(st.binary(min_size=32, max_size=64), st.integers(0, 10**12))
def test_purpose_key(key, subject):
    uid = str(subject)
    rows = registry([replace(BASE, subject=uid)], key)
    assert rows[0][2] == rows[1][2] == token(key, uid)
    assert len(rows[0][2]) == 64
    assert token(key, uid) != token(key+b"x", uid)
    assert token(key, uid) != token(key, uid+"x")


@pytest.mark.parametrize("counts,total,pairs", [
    ({}, 0, 0), ({"denied": 1}, 2, 0), ({"paired": 1}, 1, 1),
    ({"paired": 2}, 2, 0), ({"unpaired": 2}, 2, 1),
    ({"other": 1}, 1, 0), ({"denied": -1}, 1, 0), ({"invalid": True}, 1, 0),
    ({"unknown": 1.0}, 1, 0), ({"erased": 3}, 2, 0)])
def test_accounting_failure(counts, total, pairs):
    with pytest.raises(ValueError):
        reconcile(counts, total, pairs)


@given(st.integers(0, 100000), st.integers(1, 10000))
def test_counts(pairs, denied):
    reconcile({"paired": 2*pairs, "denied": denied}, pairs*2+denied, pairs)


@pytest.mark.parametrize("fail", [False, True])
def test_audit(tmp_path, fail):
    def action():
        if fail:
            raise ValueError("private source")
        return {"decisions": {"paired": 2}}
    if fail:
        with pytest.raises(ValueError):
            audited(tmp_path, action)
    else:
        assert audited(tmp_path, action) == action()
    folder, = tmp_path.iterdir()
    log = (folder/"lineage.jsonl").read_text()
    assert "private source" not in log
    a, b = map(json.loads, log.splitlines())
    assert a["run"] == b["run"]
    assert a["eventType"] == "START"
    assert b["eventType"] == ("FAIL" if fail else "COMPLETE")
    assert len(b["outputs"]) == int(not fail)
    assert (folder/"quality.prom").exists() == (not fail)

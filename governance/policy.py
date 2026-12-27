"""Research policy v1. One device and one accelerometer account per subject."""
from dataclasses import dataclass
import hmac
import re

MAX_TIME = 4102444800000
FIELDS = ("token", "ts_ms", "distance", "x", "y", "z")
SCHEMA = "kind string, source string, ts_ms long, value double, y double, z double"
LOOKUP = "kind string, source string, token string, grant_ms long, revoke_ms long, erased boolean"


@dataclass(frozen=True)
class Subject:
    subject: str
    serial: str
    account: str
    grant: int | None
    revoke: int | None = None
    erased: bool = False


def token(key, subject):
    if not isinstance(key, bytes) or len(key) < 32:
        raise ValueError("need a 256-bit or longer pseudonym key")
    return hmac.digest(key, ("stedi/research/v1/" + subject).encode(), "sha256").hex()


def registry(people, key):
    seen = [set(), set(), set()]
    rows = []
    for person in people:
        for index, value in enumerate((person.subject, person.serial, person.account)):
            if (not isinstance(value, str) or not re.fullmatch(r"[a-z0-9._@+-]{1,128}", value)
                    or value in seen[index]):
                raise ValueError("ambiguous or noncanonical identity")
            seen[index].add(value)
        for t in (person.grant, person.revoke):
            if t is not None and (type(t) is not int or not 0 <= t < MAX_TIME):
                raise ValueError("invalid policy time")
        if type(person.erased) is not bool:
            raise ValueError("invalid erasure state")
        if person.revoke is not None and (person.grant is None or person.revoke <= person.grant):
            raise ValueError("invalid interval")
        for kind, source in (("step", person.serial), ("acc", person.account)):
            rows.append((kind, source, token(key, person.subject),
                         person.grant, person.revoke, person.erased))
    if not rows:
        raise ValueError("empty identity snapshot")
    return rows


def reconcile(counts, total, pairs):
    reasons = {"invalid", "unknown", "erased", "denied", "conflict", "unpaired", "paired"}
    if set(counts) - reasons or any(type(n) is not int or n < 0 for n in counts.values()):
        raise ValueError("unexpected quality metric")
    if total <= 0 or sum(counts.values()) != total or counts.get("paired", 0) != pairs * 2:
        raise ValueError("source reconciliation failed")

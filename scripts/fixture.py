"""Generate a small normalized input with a fresh, private test key."""
from dataclasses import asdict
import json
from pathlib import Path
import secrets
from governance.engine import session
from governance.scale import fixture

root = Path(".local/fixture").resolve()
root.mkdir(mode=0o700, parents=True, exist_ok=True)
spark = session(root/"lake")
try:
    people, events = fixture(spark, 10)
    events.write.mode("overwrite").parquet((root/"events").as_uri())
    (root/"registry.json").write_text(json.dumps(list(map(asdict, people))))
    key = root/"test.key"
    if not key.exists():
        key.touch(mode=0o600, exist_ok=False)
        key.write_bytes(secrets.token_bytes(32))
finally:
    spark.stop()

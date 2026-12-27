# Research contract v1

The data owner supplies a complete immutable event snapshot, an independent row count and a current identity snapshot. The application accepts one trainer and one accelerometer account per subject, one consent window and one purpose. It rejects ambiguous mappings. Reassignment and multiple grant cycles require a new version of the contract.

| Dataset | Grain and classification | Required fields |
| --- | --- | --- |
| Registry JSON array | Restricted, one entry per person | subject, serial, account, grant, revoke, erased |
| Landing Parquet | Restricted, one reading | kind STRING, source STRING, ts_ms BIGINT, value DOUBLE, y DOUBLE, z DOUBLE, in order |
| Research Parquet | Pseudonymous, one pair per token and tick | token STRING, ts_ms BIGINT, distance DOUBLE, x DOUBLE, y DOUBLE, z DOUBLE |
| Audit | Internal, one run | UUID directory, run events, aggregate counts and metrics |

Registry identifiers must be unique within each namespace, lowercase ASCII and match `[a-z0-9._@+-]{1,128}`. A step source identifies a serial. An acc source identifies an account. There is no implicit email-to-serial comparison. The registry joins the two namespaces through subject. Do not silently normalize ambiguous source keys.

All times are UTC epoch milliseconds from zero up to but excluding 4102444800000. A missing grant is represented by null and denies access. A nullable revoke ends eligibility at that instant. An erased flag of true excludes the entire history. These are demonstration rules. A revocation does not automatically erase earlier eligible history.

For step readings, value is distance in fixture units from 0 to 10,000, with null y and z. For acc readings the three values are x, y, z, each from -100 to 100. Bounds are illustrative and inclusive. Missing, infinite and NaN measurements fail. The engine requires typed inputs. A schema mismatch blocks the batch, while malformed field values are counted individually.

## Decision priority

1. Invalid fields, then unknown identities, erasure, then denied consent.
2. Among eligible events at a token and tick, any repeated side rejects the whole eligible group as a conflict. An unmatched side is unpaired. No nearest-neighbor matching or interpolation occurs.
3. Exactly one reading per side produces one pair. Rejected rows are quarantined logically by reason. Only aggregate counts persist. Investigate raw data in its source boundary.
4. Every input must be accounted for and the paired input count must be twice the output count. A nonempty batch can legitimately replace the release with zero pairs. A completely empty source manifest fails closed.

## Privacy boundary

HMAC-SHA256 binds the subject to the research v1 purpose. The demo creates a random 32-byte key. Reusing the same key preserves linkage. Rotation requires rebuilding the snapshot. Tokens, timestamps and movement patterns can identify people indirectly. Access to the result still needs control. No raw source identifier is permitted in the six-column release.

Erasure affects the next rebuilt release. It does not wipe source records, previously copied files, logs, backups, Spark spill, or snapshots retained by callers that reuse an Iceberg catalog. The CLI uses a fresh temporary catalog per batch. For live systems, define authorization, retention and deletion evidence separately. Never use real personal data with this demo.

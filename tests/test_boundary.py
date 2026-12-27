"""Static regression checks complement the runnable local jobs."""
import hashlib
import json
from pathlib import Path
import re


def test_original_assets():
    manifest = json.loads(Path("evidence/legacy.json").read_text())
    assert len(manifest) == 26
    for name, digest in manifest.items():
        data = Path(name).read_bytes()
        header = f"blob {len(data)}\0".encode()
        assert hashlib.sha1(header+data).hexdigest() == digest, name


def test_no_cloud_steps():
    workflows = list(Path(".github/workflows").glob("*.y*ml"))
    assert workflows == [Path(".github/workflows/governance.yml")]
    assert "contents: read" in workflows[0].read_text()
    targets = workflows + [Path("Dockerfile"), Path("compose.yaml")]
    for directory in ("governance", "scripts", "orchestration"):
        targets.extend(p for p in Path(directory).iterdir() if p.suffix in {".py", ".sh"})
    for p in targets:
        assert not re.search(
            r"boto3|s3a?://|aws-actions|aws_access_key|aws_secret|id-token:|terraform\s+(apply|destroy)|"
            r"\baws\s+(s3|glue|sts|redshift)|\$\{\{\s*secrets\.|landing_to_trusted|machine_learning_curated",
            p.read_text(), re.I), p
    assert 'mock_provider "aws" {}' in Path("infra/privacy.tftest.hcl").read_text()
    assert "network_mode: none" in Path("compose.yaml").read_text()

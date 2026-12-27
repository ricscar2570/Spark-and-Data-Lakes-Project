"""Write a GitHub job summary from the CI benchmark, without any subject records."""
import json
from pathlib import Path

report = json.loads(Path("scale.json").read_text())
print("## STEDI · Synthetic research release")
print("\n| Metric | Value |\n|---|---:|")
for name in ("users", "events", "distinct_verified_pairs", "publish_seconds",
             "end_to_end_seconds", "events_per_second"):
    print(f"| {name.replace('_', ' ').capitalize()} | {report[name]:,} |")
print("\n### Input reconciliation\n")
for reason, count in sorted(report["decisions"].items()):
    print(f"- {reason.capitalize()} {count:,} ({count/report['events']:.0%})")

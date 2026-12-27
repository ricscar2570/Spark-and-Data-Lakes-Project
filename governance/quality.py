"""Independent Great Expectations check of the synthetic benchmark manifest."""
import json
from pathlib import Path
import sys
import pandas as pd
import great_expectations as gx


def validate(result):
    users = result["users"]
    row = {**result["decisions"], "users": users, "events": result["events"],
           "pairs": result["distinct_verified_pairs"]}
    context = gx.get_context(mode="ephemeral")
    source = context.data_sources.add_pandas(name="quality")
    asset = source.add_dataframe_asset(name="metrics")
    batch = asset.add_batch_definition_whole_dataframe("all").get_batch(
        batch_parameters={"dataframe": pd.DataFrame([row])})
    checks = [gx.expectations.ExpectTableColumnsToMatchSet(
        column_set=["users", "events", "paired", "denied", "erased", "pairs"], exact_match=True),
        gx.expectations.ExpectColumnValuesToBeBetween(column="users", min_value=10, max_value=100000)]
    for name, factor in [("events", 100), ("paired", 72), ("denied", 18), ("erased", 10), ("pairs", 36)]:
        checks.append(gx.expectations.ExpectColumnValuesToBeInSet(column=name, value_set=[users*factor]))
    if not all(batch.validate(check).success for check in checks):
        raise ValueError("benchmark quality regression")


if __name__ == "__main__":
    result = json.loads(Path(sys.argv[1]).read_text())
    validate(result)
    try:
        validate(dict(result, distinct_verified_pairs=result["distinct_verified_pairs"]+1))
    except ValueError as exc:
        if str(exc) != "benchmark quality regression":
            raise
        print("GX PASS - seven checks and injected failure detected")
    else:
        raise AssertionError("corrupt manifest accepted")

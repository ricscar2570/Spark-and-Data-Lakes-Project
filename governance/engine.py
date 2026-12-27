"""Batch governance over typed Spark DataFrames. No network storage adapters."""
from pathlib import Path
import os
from pyspark.sql import SparkSession, functions as F
from .policy import SCHEMA, LOOKUP, MAX_TIME, FIELDS, registry, reconcile


def session(root):
    jar = Path(os.environ["ICEBERG_JAR"]).resolve(strict=True)
    return (SparkSession.builder.master("local[2]").appName("stedi-local")
            .config("spark.ui.enabled", "false")
            .config("spark.jars", str(jar))
            .config("spark.sql.session.timeZone", "UTC")
            .config("spark.sql.shuffle.partitions", "24")
            .config("spark.sql.adaptive.enabled", "false")
            .config("spark.sql.catalog.lake", "org.apache.iceberg.spark.SparkCatalog")
            .config("spark.sql.catalog.lake.type", "hadoop")
            .config("spark.sql.catalog.lake.warehouse", Path(root).resolve().as_uri())
            .getOrCreate())


def classify(events, people, key):
    spark = events.sparkSession
    if events.dtypes != spark.createDataFrame([], SCHEMA).dtypes:
        raise ValueError("landing schema drift")
    mapping = spark.createDataFrame(registry(people, key), LOOKUP)
    c = F.col
    valid = (c("source").rlike(r"^[a-z0-9._@+-]{1,128}$") &
             c("ts_ms").between(0, MAX_TIME-1) &
             (((c("kind") == "step") & c("value").between(0, 10000) &
               c("y").isNull() & c("z").isNull()) |
              ((c("kind") == "acc") & c("value").between(-100, 100) &
               c("y").between(-100, 100) & c("z").between(-100, 100))))
    status = (F.when(~F.coalesce(valid, F.lit(False)), "invalid")
              .when(c("token").isNull(), "unknown")
              .when(c("erased"), "erased")
              .when(c("grant_ms").isNull() | (c("ts_ms") < c("grant_ms")) |
                    (c("ts_ms") >= c("revoke_ms")), "denied")
              .otherwise("eligible"))
    tagged = events.join(F.broadcast(mapping), ["kind", "source"], "left").select(
        "token", "ts_ms", "kind", "value", "y", "z", status.alias("decision"))
    # Fail closed on any repeated eligible side, including exact retries within a batch.
    step = c("kind") == "step"
    grouped = tagged.groupBy("token", "ts_ms", "decision").agg(
        F.count("*").alias("n"), F.count(F.when(step, 1)).alias("steps"),
        F.max(F.when(step, c("value"))).alias("distance"),
        F.max(F.when(~step, c("value"))).alias("x"),
        F.max("y").alias("y"), F.max("z").alias("z"))
    return grouped.withColumn("reason", F.when(c("decision") != "eligible", c("decision"))
                              .when((c("steps") > 1) | (c("n")-c("steps") > 1), "conflict")
                              .when(c("n") == 1, "unpaired").otherwise("paired"))


def publish(grouped, total, verify=None):
    """Single writer. Full table replacement handles withdrawals, even an empty result."""
    spark = grouped.sparkSession
    counts = {r.reason: r.rows for r in grouped.groupBy("reason").agg(F.sum("n").alias("rows")).collect()}
    pairs = grouped.where("reason = 'paired'").select(*FIELDS)
    reconcile(counts, total, pairs.count())
    if verify is not None:
        verify(pairs, counts)
    spark.sql("CREATE NAMESPACE IF NOT EXISTS lake.stedi")
    spark.sql("""CREATE TABLE IF NOT EXISTS lake.stedi.research
              (token STRING, ts_ms BIGINT, distance DOUBLE, x DOUBLE, y DOUBLE, z DOUBLE)
              USING iceberg TBLPROPERTIES ('read.parquet.vectorization.enabled'='false')""")
    pairs.writeTo("lake.stedi.research").overwrite(F.lit(True))
    return counts

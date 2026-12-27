# Reproducible measurements

[Four aggregate runs](runs.jsonl) · [First large manifest](scale.json) · [Legacy Git blob baseline](legacy.json)

Linux x86-64, Python 3.12.16, Java 17, PySpark 3.5.4 in local[2], Iceberg 1.7.1, 24 shuffle partitions. Each invocation starts a new process and uses fresh synthetic identities and a fresh warehouse. Shared compute, no latency guarantee.

| Events | Subjects | Publish seconds | Events/s to publish | Including readback, s | Verified pairs |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 10,000,000 | 100,000 | 54.0112 | 185,147 | 65.6814 | 3,600,000 |
| 1,000,000 | 10,000 | 15.9934 | 62,526 | 18.6325 | 360,000 |
| 10,000,000 | 100,000 | 58.0101 | 172,384 | 73.1107 | 3,600,000 |
| 10,000,000 | 100,000 | 50.7805 | 196,926 | 62.9704 | 3,600,000 |

Median of the three large runs was 54.0112 seconds to publish, 65.6814 seconds through verification. An earlier JVM crash during vectorized Iceberg readback produced no result. Tables now explicitly disable Parquet vectorization. The four recorded runs use that setting.

## Oracle

Every subject shares the same 50 millisecond ticks and produces two events per tick. One in ten subjects is erased. Of the 90,000 remaining, each contributes 10 denied and 40 eligible ticks. Thus 1,000,000 erased + 1,800,000 denied + 7,200,000 paired readings equals 10,000,000. The expected output is 90,000 × 40 distinct keys.

The verifier reads Iceberg, rejoins an independently constructed token-to-index map, checks time bounds and all four measurements, and compares valid distinct key count with total output and expected cardinality. Tests cover malformed and conflicting inputs separately. The benchmark has synchronized observations, uniform subjects and no malformed rows. It does not measure source file ingestion, the single-file export or cloud throughput.

The clock starts after session setup, Python fixture list and lazy Spark plan creation. It covers registry validation and tokenization, generated Spark data, join, classification, accounting and Iceberg commit. End-to-end time adds the independent readback. GX runs separately. To repeat, follow the root setup and run the following.

```bash
for users in 100000 10000 100000 100000; do
  python -m governance.scale --users "$users"
done
```

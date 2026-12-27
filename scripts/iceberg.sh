set -eu
: "${ICEBERG_JAR:?set ICEBERG_JAR to an absolute local path}"
curl -fsSL --retry 3 https://repo.maven.apache.org/maven2/org/apache/iceberg/iceberg-spark-runtime-3.5_2.12/1.7.1/iceberg-spark-runtime-3.5_2.12-1.7.1.jar -o "$ICEBERG_JAR"
echo "cdf7357865d8d91764e0f147a2d76bc3e1e2b8792ddc0d3be329b3d34aaf218c  $ICEBERG_JAR" | sha256sum -c

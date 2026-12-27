FROM eclipse-temurin:17-jre AS java
FROM python:3.12-slim-bookworm
COPY --from=java /opt/java/openjdk /opt/java/openjdk
ENV JAVA_HOME=/opt/java/openjdk SPARK_LOCAL_IP=127.0.0.1 ICEBERG_JAR=/opt/iceberg.jar AWS_EC2_METADATA_DISABLED=true
RUN apt-get update && apt-get install -y --no-install-recommends curl procps && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY scripts/iceberg.sh scripts/
COPY governance/requirements.txt governance/
RUN bash scripts/iceberg.sh && pip install --no-cache-dir -r governance/requirements.txt && useradd -m runner && chown runner /app
COPY governance/ governance/
USER runner
ENTRYPOINT ["python","-m","governance.scale"]

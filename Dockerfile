FROM python:3.12-slim

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV FPH_CONFIG=/config/config.toml
ENV FPH_DATA_DIR=/data

COPY pyproject.toml README.md LICENSE ./
COPY src ./src
COPY config.example.toml ./

# gcp extras are required for Cloud Storage / Firestore state on Cloud Run Jobs.
RUN pip install --no-cache-dir ".[gcp]" \
    && mkdir -p /config /data \
    && cp config.example.toml /config/config.toml

VOLUME ["/config", "/data"]
ENTRYPOINT ["free-piano-hunter"]
CMD ["scan", "--craigslist-only"]

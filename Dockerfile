# Standardized Docker image for running Task Factory (Innodata AI Hackathon - Track 1).
# Build:  docker build -t task-factory .
# Smoke:  docker run --rm task-factory smoke
# Run:    docker run --rm -v /var/run/docker.sock:/var/run/docker.sock -v "$PWD/output:/app/output" \
#           -e TASKFACTORY_GCP_PROJECT=... -e TASKFACTORY_GCP_LOCATION=global task-factory \
#           run --repo configs/repos/pallets_click.yaml --config configs/click_run.yaml --llm vertex
FROM python:3.12-slim

WORKDIR /app
RUN apt-get update -qq \
    && apt-get install -y -qq --no-install-recommends git less curl ca-certificates docker.io \
    && (apt-get install -y -qq --no-install-recommends docker-compose-v2 docker-buildx 2>/dev/null \
        || (mkdir -p /usr/local/lib/docker/cli-plugins \
            && curl -fsSL https://github.com/docker/compose/releases/download/v2.32.4/docker-compose-linux-x86_64 -o /usr/local/lib/docker/cli-plugins/docker-compose \
            && chmod +x /usr/local/lib/docker/cli-plugins/docker-compose)) \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml README.md ./
COPY pipeline ./pipeline
COPY mcp_servers ./mcp_servers
COPY backend ./backend
COPY configs ./configs
COPY tests ./tests
COPY output/README.md ./output/README.md

RUN pip install --no-cache-dir -e ".[vertex,harbor,api]"

ENTRYPOINT ["python", "-m", "pipeline.cli"]
CMD ["smoke"]

# Standardized Docker image for running Task Factory (Innodata AI Hackathon - Track 1).
# Build:  docker build -t task-factory .
# Smoke:  docker run --rm task-factory smoke
# Run:    docker run --rm -v /var/run/docker.sock:/var/run/docker.sock -v "$PWD/output:/app/output" \
#           -e TASKFACTORY_GCP_PROJECT=... -e TASKFACTORY_GCP_LOCATION=global task-factory \
#           run --repo configs/repos/pallets_click.yaml --config configs/click_run.yaml --llm vertex
FROM python:3.12-slim

WORKDIR /app
RUN apt-get update -qq \
    && apt-get install -y -qq --no-install-recommends git curl ca-certificates docker.io \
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

# Harbor 0.25.x starting environment for add-memoization-decorato-c10-0017 (pallets_click @ cf19179e8e2fd54c601378cec9e0d21bb12b6fb1).
FROM python:3.12-slim
WORKDIR /app

RUN apt-get update -qq \
    && apt-get install -y -qq --no-install-recommends git less \
    && rm -rf /var/lib/apt/lists/*
RUN git clone --quiet https://github.com/pallets/click.git /app \
    && git -c advice.detachedHead=false checkout --quiet cf19179e8e2fd54c601378cec9e0d21bb12b6fb1
RUN pip install --no-cache-dir -e . pytest


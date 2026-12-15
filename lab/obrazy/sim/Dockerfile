# Obraz symulatorów (CNC, PLC, stacja CAD). Kontekst budowania to katalog główny repo (docker-bake.hcl),
# bo zależności instaluje uv z uv.lock: jedno źródło wersji z pyproject.toml.
FROM ghcr.io/astral-sh/uv:0.13.15@sha256:9e1afff0fa28872489c48436636abdb8b81f1a7cb4ad2052e73cb28b834f0027 AS uv

FROM python:3.13-slim@sha256:168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7
RUN useradd --system --uid 10001 --no-create-home --shell /usr/sbin/nologin sim
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 \
    UV_PYTHON_DOWNLOADS=never \
    PATH=/app/.venv/bin:$PATH \
    PYTHONUNBUFFERED=1
COPY pyproject.toml uv.lock ./
RUN --mount=from=uv,source=/uv,target=/usr/local/bin/uv \
    uv sync --frozen --no-dev --no-install-project --no-cache
COPY lab/obrazy/sim/wtsim ./wtsim
RUN python -m compileall -q wtsim
ENTRYPOINT ["python", "-m", "wtsim.brama"]
CMD ["python", "-m", "wtsim.cnc"]

# Obraz symulatorów (CNC, PLC, stacja CAD). Kontekst budowania to katalog główny repo (docker-bake.hcl),
# bo zależności instaluje uv z uv.lock: jedno źródło wersji z pyproject.toml.
FROM ghcr.io/astral-sh/uv:0.13.13@sha256:b22461f453ec935bce4a4c3f81f6a0b108868936a28d19ba268187a561bb27af AS uv

FROM python:3.15-slim@sha256:08a4c22c92b79ec821a7ad49768480039ee5b7accac3955228e75366e30abc8e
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

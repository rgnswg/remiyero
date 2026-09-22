# syntax=docker/dockerfile:1

# 1. Builder stage con la imagen oficial de uv
FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim AS builder

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Cachear dependencias copiando únicamente los manifests
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-install-project --no-dev

# Copiar el código fuente y sincronizar el proyecto
COPY app/ ./app/
RUN uv sync --frozen --no-dev


# 2. Runtime stage ultra liviano
FROM python:3.12-slim-bookworm AS runtime

WORKDIR /app

# Copiar el entorno virtual y la aplicación
COPY --from=builder /app/.venv /app/.venv
COPY --from=builder /app/app /app/app
COPY pyproject.toml README.md ./

# Configurar el PATH para usar directamente el venv
ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1

# Puerto para el servidor OAuth callback de RemiliaNET
EXPOSE 8000

CMD ["python", "-m", "app.main"]

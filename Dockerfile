FROM python:3.13-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 UV_COMPILE_BYTECODE=1
COPY --from=ghcr.io/astral-sh/uv:0.13 /uv /bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev
COPY . .
ENV PATH="/app/.venv/bin:$PATH"
RUN useradd --create-home app && mkdir -p /app/var/archive && chown -R app /app/var
USER app
EXPOSE 8000
CMD ["gunicorn", "parliamentgit.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "2"]

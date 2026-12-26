FROM python:3.13-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 UV_COMPILE_BYTECODE=1
COPY --from=ghcr.io/astral-sh/uv:0.13 /uv /bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock .python-version ./
RUN uv sync --frozen --no-dev
COPY . .
ENV PATH="/app/.venv/bin:$PATH"
# Static files are collected at build time with throw-away settings; nothing secret is baked into the image.
# They are collected in public mode: only then are the files with a digest in their name and the list that maps each
# name to them written, which public mode looks every static file up in (without it every page answers 500). The
# plain names are written too, so the same image serves static files with public mode off.
RUN DJANGO_HTTPS=1 SITE_URL=https://build.invalid DJANGO_SECRET_KEY=build-only-not-a-secret-0123456789-0123456789-0123456789 DATABASE_URL=sqlite:///:memory: python manage.py collectstatic --noinput \
 && useradd --create-home app && mkdir -p /app/var/archive /app/var/inbox /app/var/bulk && chown -R app /app/var
USER app
EXPOSE 8000
# Asks /healthz under the name of the site (SITE_URL), the only host a deployment allows; see parliamentgit/healthcheck.py.
HEALTHCHECK --interval=30s --timeout=5s --retries=3 CMD ["python", "-m", "parliamentgit.healthcheck"]
# Threaded workers: a "sync" worker reports to gunicorn only between requests, so --timeout would cut any answer that
# takes a reader longer than that to receive (a CSV download on a slow line). A threaded worker reports while its
# threads answer; --timeout then only restarts a worker process that has stopped responding.
CMD ["gunicorn", "parliamentgit.wsgi:application", "--bind", "0.0.0.0:8000", "--worker-class", "gthread", "--workers", "2", "--threads", "4", "--timeout", "30", "--access-logfile", "-", "--access-logformat", "%(t)s \"%(r)s\" %(s)s %(b)s"]

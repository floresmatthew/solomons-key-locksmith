FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1
WORKDIR /app
COPY pyproject.toml ./
COPY src ./src
COPY tools/rom-peek/src ./tools/rom-peek/src

# Test image: docker build --target test -t skrand-test . && docker run --rm skrand-test
FROM base AS test
RUN pip install ".[dev]"
COPY tests ./tests
COPY tools/rom-peek/tests ./tools/rom-peek/tests
COPY docs/rom ./docs/rom
CMD ["python", "-m", "pytest"]

# Runtime image (default target)
FROM base AS runtime
RUN pip install . \
    && useradd --create-home --uid 10001 app
USER app
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s \
    CMD python -c "import sys, urllib.request; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2).status == 200 else 1)"
# One worker with threads: the in-memory data layer is per process.
CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "1", "--threads", "4", "skrand.wsgi:app"]

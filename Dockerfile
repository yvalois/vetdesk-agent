FROM python:3.12-slim AS base
WORKDIR /demo
ENV PATH="/demo/.venv/bin:$PATH" PYTHONDONTWRITEBYTECODE=1 COVERAGE_FILE=/tmp/.coverage
COPY --from=ghcr.io/astral-sh/uv:0.10.12 /uv /usr/local/bin/uv
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-cache
COPY app.py index.html ./

FROM base AS tests
RUN uv sync --locked --no-cache
COPY test_demo.py ./
USER 10001
CMD ["python", "-m", "pytest"]

FROM base AS runtime
USER 10001
EXPOSE 8000
CMD ["uvicorn", "app:api", "--host", "0.0.0.0", "--port", "8000"]

FROM python:3.13-slim AS build
RUN pip install --no-cache-dir uv==0.11.32
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project
COPY alembic.ini ./
COPY migrations migrations
COPY src src
RUN uv sync --locked --no-dev

# One image runs the API, the workers, the scheduler and migrations.
FROM python:3.13-slim
RUN useradd --system --uid 10001 --no-create-home app \
  && install -d -o app -m 700 /var/lib/gradeorsell/photos /var/log/gradeorsell
WORKDIR /app
COPY --from=build /app /app
ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1
USER app
EXPOSE 8000
# Only the reverse proxy can reach this port, so its forwarded address is trusted. The proxy keeps
# an idle connection for two minutes. The API keeps it longer, so that it never closes one that
# is just being used again.
CMD ["uvicorn", "gradeorsell.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*", "--no-server-header", "--timeout-keep-alive", "130"]

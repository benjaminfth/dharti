FROM python:3.13-slim AS base
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app

FROM base AS validators
RUN python -m pip install --no-cache-dir --prefix=/validators \
    openapi-spec-validator==0.9.0 openapi-schema-validator==0.9.0 PyYAML==6.0.5

FROM node:22-alpine AS desktop
WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm ci --ignore-scripts --no-audit --no-fund
COPY frontend/ ./
COPY desk/whatsapp/ui/ /app/desk/whatsapp/ui/
RUN npm run build

FROM base AS runtime_sources
COPY shared/ shared/
COPY desk/ desk/
RUN python -c "import shutil; shutil.copytree('/app', '/runtime', ignore=shutil.ignore_patterns('tests', 'tests.py', 'test_*.py', 'readiness.py', 'ui'))"

FROM base AS app
COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt && python -m pip check
COPY manage.py .
COPY config/ config/
COPY --from=runtime_sources /runtime/ ./
COPY templates/ templates/
COPY mobile/templates/ mobile/templates/
COPY mobile/static/ mobile/static/
COPY mobile/static/ staticfiles/
COPY --from=desktop /app/static/shared/dist/ static/shared/dist/
COPY --from=desktop /app/static/shared/dist/ staticfiles/shared/dist/
RUN chown -R 10001:10001 /app/staticfiles
USER 10001:10001

FROM app AS verify
COPY shared/ shared/
COPY desk/ desk/
COPY --from=validators /validators/ /usr/local/
RUN python -m pip check
COPY planning/docs/check_contract.py planning/docs/openapi.yaml planning/docs/
COPY ops/verify.py ops/
CMD ["python", "ops/verify.py"]

FROM app AS web
EXPOSE 8000
CMD ["gunicorn", "config.wsgi:application", "--no-control-socket", "--bind", "0.0.0.0:8000", "--workers", "2"]

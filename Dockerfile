FROM node:24-slim AS desktop
WORKDIR /build/frontend
COPY frontend/package*.json ./
RUN npm ci --no-fund --no-audit
COPY frontend/ ./
RUN npm run build

FROM python:3.13-slim AS base
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app

FROM base AS validators
RUN python -m pip install --no-cache-dir --prefix=/validators \
    openapi-spec-validator==0.9.0 openapi-schema-validator==0.9.0 PyYAML==6.0.5

FROM base AS app
COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt && python -m pip check
COPY manage.py .
COPY config/ config/
COPY shared/ shared/
COPY desk/ desk/
COPY field/ field/
COPY ledger/ ledger/
COPY templates/ templates/
COPY --from=desktop /build/static/shared/dist/ static/shared/dist/
RUN mkdir /app/staticfiles && chown 10001:10001 /app/staticfiles
USER 10001:10001
RUN DJANGO_SECRET_KEY="$(python -c 'import secrets;print(secrets.token_hex(48))')" DATABASE_URL=postgresql://localhost/build python manage.py collectstatic --noinput

FROM app AS verify
COPY --from=validators /validators/ /usr/local/
RUN python -m pip check
COPY planning/docs/check_contract.py planning/docs/openapi.yaml planning/docs/
COPY ops/verify.py ops/
CMD ["python", "ops/verify.py"]

FROM app AS web
EXPOSE 8000
CMD ["gunicorn", "config.wsgi:application", "--no-control-socket", "--bind", "0.0.0.0:8000", "--workers", "2"]

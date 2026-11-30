# ---- Stage 1: build Tailwind CSS ----
FROM node:20-slim AS css
WORKDIR /app
COPY theme ./theme
COPY templates ./templates
COPY django_finance ./django_finance
WORKDIR /app/theme/static_src
RUN npm ci --no-audit --no-fund && npm run build

# ---- Stage 2: Python runtime ----
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    DJANGO_SETTINGS_MODULE=django_finance.config.settings.base \
    SQLITE_PATH=/data/db.sqlite3
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
COPY --from=css /app/theme/static/css/dist ./theme/static/css/dist
RUN useradd --create-home appuser && mkdir -p /data && chown -R appuser /app /data
USER appuser
RUN SECRET_KEY=build python manage.py collectstatic --noinput
EXPOSE 8000
CMD ["sh", "-c", "python manage.py migrate --noinput && gunicorn django_finance.config.wsgi:application --bind 0.0.0.0:8000 --workers 2"]

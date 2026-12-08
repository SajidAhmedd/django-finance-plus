#!/bin/sh
# Container start-up: migrate the database, optionally load demo data, then serve with Gunicorn.
set -e
python manage.py migrate --noinput
if [ "${SEED_DEMO_DATA:-0}" = "1" ]; then
  python manage.py seed_demo_data --email "${DEMO_EMAIL:-demo@example.com}" --password "${DEMO_PASSWORD:-demo12345}"
fi
exec gunicorn django_finance.config.wsgi:application --bind "0.0.0.0:${PORT:-8000}" --workers 2 --timeout 60 --access-logfile -

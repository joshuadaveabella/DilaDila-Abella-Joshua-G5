#!/usr/bin/env bash
# Build script used by the hosting platform (Render): installs packages, collects static files,
# applies the database migrations and (optionally) loads the demo data.
set -o errexit

pip install -r requirements.txt
python manage.py collectstatic --no-input
python manage.py migrate --no-input

# Demo categories, phrases and the two test accounts (safe to run again: it never duplicates rows)
if [ "${SEED_DEMO_DATA:-False}" = "True" ]; then
  python manage.py seed_demo
fi

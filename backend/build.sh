#!/usr/bin/env bash
# Render build script: install, collect admin static files, update the database.
set -o errexit
pip install -r requirements.txt
python manage.py collectstatic --no-input
python manage.py migrate --no-input
# Demo accounts + sample data (safe to run on every deploy; it never duplicates)
if [ "${DEMO_MODE:-False}" = "True" ]; then
  python manage.py seed_demo
fi

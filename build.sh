#!/usr/bin/env bash
# Render build script: install deps, build the React app, collect static files.
# Migrations run in the start command (see render.yaml), not here.
set -o errexit

echo "==> Installing backend dependencies"
pip install -r backend/requirements.txt

echo "==> Building frontend"
cd frontend
npm ci
npm run build
cd ..

echo "==> Collecting static files"
cd backend
python manage.py collectstatic --noinput

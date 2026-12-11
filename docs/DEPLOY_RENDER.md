# Deploying to Render (single Web Service + PostgreSQL)

One Render **Web Service** runs everything: Django serves the built React app
and the API from the same URL (e.g. `https://attendance-management-system.onrender.com`),
backed by a Render **PostgreSQL** database.

> **Why PostgreSQL, not the local SQLite file?** Render's disk is ephemeral —
> SQLite data is wiped on every redeploy/restart. PostgreSQL on Render persists.

> **Free-plan warning:** Render's free PostgreSQL expires **30 days** after
> creation (1 GB), and free web services sleep when idle (~30-60 s to wake).
> Before the database expires, upgrade it to a paid plan in the Render
> dashboard (Database > Settings) or export a backup. The web service itself
> can stay free.

---

## What was prepared in the code

| Piece | File |
|---|---|
| Production deps: `gunicorn` (web server), `whitenoise` (static files), `dj-database-url` | `backend/requirements.txt` |
| `DATABASE_URL` support (Render injects it), auto `ALLOWED_HOSTS` from `RENDER_EXTERNAL_HOSTNAME`, HTTPS/security settings when `DEBUG=False`, WhiteNoise storage | `backend/config/settings.py` |
| Serves `frontend/dist` + SPA fallback for React routes (`/`, `/login`, `/attendance`, ...), `/api/health/` checks the database | `backend/config/urls.py` |
| Frontend calls same-origin `/api` in production builds (localhost API only in `npm run dev`) | `frontend/src/api/client.js` |
| Render build: pip install, `npm ci && npm run build`, `collectstatic` | `build.sh` |
| Blueprint: Web Service + PostgreSQL, env vars, health check, start command (migrate + gunicorn) | `render.yaml` |
| Pinned Python for Render | `.python-version` (3.12.3) |

The start command is:

```bash
cd backend && python manage.py migrate --noinput && gunicorn config.wsgi:application --bind 0.0.0.0:$PORT --workers 2 --threads 4 --timeout 120
```

---

## Option A — Blueprint (recommended, ~5 minutes)

1. Push this repo to GitHub (`main` branch). Render deploys from GitHub.
2. Go to https://dashboard.render.com > **New +** > **Blueprint**.
3. Select the `attendance-management-system` repository. Render reads
   `render.yaml` and shows the two resources it will create:
   - Web Service: `attendance-management-system`
   - PostgreSQL: `attendance-db`
4. Click **Apply**. Render asks for nothing else:
   - `DJANGO_SECRET_KEY` is auto-generated (`generateValue: true`)
   - `DATABASE_URL` is wired from the database automatically
   - `DJANGO_DEBUG=false`, `DJANGO_TIME_ZONE=Asia/Kathmandu`,
     `PYTHON_VERSION`, `NODE_VERSION` are set from `render.yaml`
5. Wait for the first deploy to finish (check the **Logs** tab; first build
   takes a few minutes — it installs Python + Node deps and builds the frontend).
6. Open your service URL, e.g. `https://attendance-management-system.onrender.com`.
   You should see the login page. Verify the API:
   `https://attendance-management-system.onrender.com/api/health/`
   returns `{"status": "ok", ..., "database": "ok"}`

Roles/permissions are seeded automatically by a migration hook, so a fresh
database is ready — you only need to create your admin user (next section).

## Option B — Manual Web Service + Database

If you prefer creating services by hand:

1. **New + > PostgreSQL**: name it e.g. `attendance-db`, plan Free.
   When ready, copy its **Internal Database URL**.
2. **New + > Web Service**: connect the same GitHub repo, then set:
   - **Root Directory:** *(leave blank — repo root)*
   - **Runtime:** Python
   - **Build Command:** `./build.sh`
   - **Start Command:** `cd backend && python manage.py migrate --noinput && gunicorn config.wsgi:application --bind 0.0.0.0:$PORT --workers 2 --threads 4 --timeout 120`
   - **Health Check Path:** `/api/health/`
3. **Environment variables** (Web Service > Environment):

   | Key | Value | Notes |
   |---|---|---|
   | `PYTHON_VERSION` | `3.12.3` | matches local dev |
   | `NODE_VERSION` | `22.17.1` | used by `build.sh` for the frontend build |
   | `DJANGO_SECRET_KEY` | *(generate a long random string)* | never reuse the local dev key |
   | `DJANGO_DEBUG` | `false` | |
   | `DJANGO_TIME_ZONE` | `Asia/Kathmandu` | office timezone |
   | `DATABASE_URL` | *(the PostgreSQL Internal Database URL)* | takes precedence over `DB_ENGINE`/`POSTGRES_*` |

   Do **not** set `DJANGO_ALLOWED_HOSTS` or `CORS_ALLOWED_ORIGINS` for the
   single-service setup: Render's hostname is picked up automatically
   (`RENDER_EXTERNAL_HOSTNAME`). Migrations run on every start, so a fresh
   database needs no extra step.

---

## Create your admin account (fresh database)

The production database starts **empty** — there are no demo users.
**Do not run `seed_demo` on production**: it creates 35 accounts with known
passwords (`admin / Admin@12345`, ...).

Create the first administrator from your own machine using the database's
**External Database URL** (Render dashboard > your PostgreSQL > Connect):

```powershell
# PowerShell — use the External Database URL so your PC can reach Render
$env:DATABASE_URL = "postgresql://user:password@host:port/dbname"
cd backend
.\.venv\Scripts\python.exe manage.py migrate        # in case the service has not booted yet
.\.venv\Scripts\python.exe manage.py createsuperuser
```

Answer the prompts (username, email, password), then unset the variable:

```powershell
Remove-Item Env:DATABASE_URL
```

Then sign in at your Render URL with that account and create real staff
accounts from the **Users** page. (If your Render plan includes the Shell,
you can run the same `createsuperuser` command there instead, without
touching `DATABASE_URL`.)

## Moving your existing local data (optional)

Your local `backend/db.sqlite3` is **not** deployed. To bring existing users
and records over, use Django's dump/load against the external database URL:

```powershell
$env:DATABASE_URL = "postgresql://..."   # Render external URL
cd backend
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py dumpdata --exclude auth.permission --exclude contenttypes > ..\data.json
.\.venv\Scripts\python.exe manage.py loaddata ..\data.json
```

(Only do this against an empty production database, and test first — see the
note in the README. Powershell piping of dumpdata output may mangle unicode;
if in doubt, skip this and create fresh accounts instead.)

---

## After deploy — checklist

- [ ] `GET /` shows the React login page (not a JSON banner or 404).
- [ ] `GET /api/health/` returns `database: "ok"`.
- [ ] Admin login works; change the password after first sign-in if needed.
- [ ] Django admin at `/admin/` loads with styling (WhiteNoise serves static files).
- [ ] Clock in/out works — times use `Asia/Kathmandu` regardless of server region.

## Updating the app later

Push to `main` on GitHub, Render auto-deploys (runs `build.sh`, then the
start command, which re-runs migrations). Watch progress in the service's
**Logs**/**Events** tabs. Manual deploy anytime: **Manual Deploy > Deploy
latest commit**.

## Troubleshooting

| Symptom | Fix |
|---|---|
| `DisallowedHost` / 400 errors | The hostname must be allowed. Render sets `RENDER_EXTERNAL_HOSTNAME` automatically — check you did not override `DJANGO_ALLOWED_HOSTS` with a wrong value. Custom domains: add the bare hostname to `DJANGO_ALLOWED_HOSTS` and the `https://...` URL to `CORS_ALLOWED_ORIGINS` (`CSRF_TRUSTED_ORIGINS` is derived from it). |
| Frontend calls `127.0.0.1:8000` | Rebuild: the bundle picks `/api` when `VITE_API_URL` is unset. If you set `VITE_API_URL`, it must be the backend's public `https://.../api` URL and be set **before** build (Render env vars apply to builds). |
| Blank page at `/some/route` after refresh | SPA fallback in `backend/config/urls.py` handles this — make sure the deploy used the current code and `frontend/dist` was built (`build.sh` runs `npm run build`). |
| Static files (admin) unstyled / 404 | `collectstatic` must run at build time (in `build.sh`). Re-trigger a deploy. |
| `database is unavailable` on health check | Check `DATABASE_URL` on the web service matches the PostgreSQL instance, and that the database service is not expired/suspended. |
| Deploy succeeds but site sleeps / slow first load | Normal on the free plan — the instance spins down after inactivity. |
| Login/CSRF errors after adding a custom domain | Add `https://your-domain` to `CORS_ALLOWED_ORIGINS`; `CSRF_TRUSTED_ORIGINS` is built from it automatically. |

## Splitting the frontend later (optional)

The code still supports a separate frontend host: deploy `frontend/` as a
Render Static Site (build `npm run build`, publish `dist`, rewrite `/*` to
`/index.html`) with `VITE_API_URL=https://<backend>/api`, and set
`CORS_ALLOWED_ORIGINS=https://<frontend-host>` on the backend. Not needed
for the single-service setup above.

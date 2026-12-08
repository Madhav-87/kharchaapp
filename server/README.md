# Student Finance Backend

Django REST API scaffold for the Student Finance React application. API routes
are versioned under `/api/v1/`; the health check is available at
`GET /api/v1/health/` (`GET /api/health/` remains as a compatibility alias).

## Local setup

From this directory, create and activate a virtual environment, install
`requirements.txt`, then copy `.env.example` to `.env` and set a private Django
secret and your MySQL credentials. The default database name is
`student_finance`. The authoritative MySQL schema referenced by this project is
not present in this checkout; recover and review it before creating application
tables or starting database-backed features. See
[`docs/mysql-compatibility.md`](docs/mysql-compatibility.md) for the blocked
schema status and verification inventory. Do not infer or apply a replacement
schema from Django models.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
python manage.py runserver
```

The React development server proxies `/api` requests to Django at
`http://127.0.0.1:8000`. Its API helper uses `/api/v1` by default; set
`VITE_API_BASE_URL` only when the API is hosted at a different base URL.

For a production WSGI deployment, serve `config.wsgi:application` with Gunicorn
behind HTTPS. Set `DJANGO_DEBUG=False`, a random 50+ character
`DJANGO_SECRET_KEY`, explicit HTTPS `DJANGO_ALLOWED_HOSTS` and
`CORS_ALLOWED_ORIGINS`, and dedicated MySQL credentials. If TLS terminates at a
trusted reverse proxy, set `HTTPS_REDIRECT_AT_PROXY=True`; set
`TRUST_X_FORWARDED_PROTO=True` only when that proxy overwrites the forwarded
protocol header. Run `python manage.py check --deploy` as part of release
validation. Configure `CSRF_TRUSTED_ORIGINS`, an HTTPS
`FRONTEND_PASSWORD_RESET_URL`, SMTP with TLS/SSL, and a strong
`UPI_CALLBACK_SECRET`, `REDIS_URL`, and FCM project/service-account credentials
before enabling production traffic. Production settings fail fast when these
required integration values are missing.

Production DRF throttling uses Redis-backed Django cache shared across web
workers. It uses `REDIS_CACHE_URL` when set, otherwise `REDIS_URL` (or
`CELERY_BROKER_URL`). Keep Redis private to the application network and use TLS
and authentication when the Redis provider supports them.

The app modules map schema-owned tables and views through unmanaged Django
models. No `student_finance_schema_mysql.sql` is included in this checkout, so
there is currently no reproducible database bootstrap procedure. Do not use
Django migrations or an inferred schema to create or alter those objects. Once
the authoritative SQL is recovered, version it with a release identifier and
checksum, apply it only to a disposable verification database first, and record
the matching schema version. See
[`docs/mysql-compatibility.md`](docs/mysql-compatibility.md) for the field and
MySQL compatibility decisions.

## Configuration

See `.env.example` for settings. Existing variable names such as `SECRET_KEY`,
`DEBUG`, `ALLOWED_HOSTS`, `FRONTEND_URL`, and `CELERY_BROKER_URL` remain
supported for local setups. `DJANGO_SECRET_KEY` is required (or its legacy
`SECRET_KEY` equivalent); the server refuses to start without it.

Account/authentication endpoints use short-lived signed bearer access tokens
and rotating refresh tokens stored as hashes. Configure `GOOGLE_CLIENT_ID` for
Google sign-in and SMTP settings for password reset email in production. See
[`docs/accounts-auth.md`](docs/accounts-auth.md) for the endpoint contract.

Category customization and saved-payee endpoints are documented in
[`docs/categories-payees.md`](docs/categories-payees.md).

Manual expense creation, editing, soft deletion, filtering, and pagination are
documented in [`docs/expenses.md`](docs/expenses.md).

Monthly and category budgets, usage calculations, and threshold alert behavior
are documented in [`docs/budgets-alerts.md`](docs/budgets-alerts.md).

UPI intent initiation, idempotency, payment status transitions, verified
callbacks, and stale-payment reconciliation are documented in
[`docs/payments.md`](docs/payments.md).

The in-app notification inbox, device token management, and FCM delivery setup
are documented in [`docs/notifications-fcm.md`](docs/notifications-fcm.md).

Dashboard summaries, spend trends, category breakdowns, and budget usage are
documented in [`docs/analytics-dashboard.md`](docs/analytics-dashboard.md).

Support issues, privacy export/deletion requests, and audit event handling are
documented in [`docs/support-privacy-audit.md`](docs/support-privacy-audit.md).

Celery uses `REDIS_URL` or `CELERY_BROKER_URL`, defaulting to
`redis://localhost:6379/0`. Start Redis before running a worker.
Run a Celery worker for payment reconciliation, notification delivery, and
privacy export generation; run Celery Beat for scheduled payment reconciliation.

## Project layout

- `config/` contains Django settings, route configuration, and Celery setup.
- `apps/` contains the domain applications.
- `common/` contains shared API utilities and middleware.
- `scripts/` contains data/bootstrap script entry points.

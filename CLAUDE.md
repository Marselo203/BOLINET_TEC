# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

**BOLINET_TEC** is an internal Django 5.2 web platform for Bolivisión (Bolivia) that manages IT inventory, technical maintenance reports, SIM card consumption data, and streaming signal monitoring. Database: PostgreSQL. Cache/sessions: Redis.

## Development Commands

```bash
# Activate virtual environment (always required first)
source .venv/bin/activate

# Run dev server
python manage.py runserver 0.0.0.0:8000

# Apply migrations
python manage.py migrate

# Make migrations for a specific app
python manage.py makemigrations <app_name>

# Django system check
python manage.py check

# Show migration state
python manage.py showmigrations

# Collect static files (needed after changes in prod)
python manage.py collectstatic --noinput

# Seed roles/permissions
python manage.py bootstrap_roles
python manage.py seed_roles
python manage.py setup_permissions

# Import Técnica inventory from Excel
python manage.py import_tecnica_excel

# Cron job management (django-crontab)
python manage.py crontab add
python manage.py crontab show
python manage.py crontab remove
```

## Environment Setup

Copy `.env.example` to `.env` and fill in:

```env
DJANGO_SECRET_KEY=...
DJANGO_DEBUG=0
POSTGRES_DB=Bolinet
POSTGRES_USER=postgres
POSTGRES_PASSWORD=...
POSTGRES_HOST=127.0.0.1
POSTGRES_PORT=5432
UPTIMEROBOT_API_KEY=...
TELEGRAM_BOT_TOKEN=...
```

PostgreSQL also requires the `pg_trgm` extension:
```sql
CREATE EXTENSION IF NOT EXISTS pg_trgm;
```

## Architecture

```
core/               # Django project config + all inventory models + middleware
tecnica/            # Technical dept: equipment, maintenance orders, shift reports, PDF export
SISTEMAS/
  sims/             # SIM card consumption scrapers (Entel + Tigo), cron jobs
  mantenimiento/    # SISTEMAS department maintenance (separate from tecnica)
  impresoras/       # Printer/toner inventory and movement tracking
  pages/            # Module hub (entry dashboard), routes users by role
  Monitores/        # RTMP stream monitoring, VNC/noVNC scraper viewer
templates/          # Global base templates
static/             # Global CSS/JS (theme, modal-crud, advanced-select)
media/              # Uploaded files (equipment photos, captchas)
logs/               # Django log output (django.log)
```

Note: `SISTEMAS/` Django apps are registered as `sims`, `mantenimiento`, `pages`, `Monitores`, `impresoras` — the `SISTEMAS/` directory prefix is not part of the app label.

## Key Patterns

### Access Control

Every protected view must use either `@role_required(predicate_fn)` (function views) or `RoleRequiredMixin` + `test_func()` (class-based views). Both are in `core.decorators`. Raw `@login_required` alone is insufficient — it won't enforce role rules.

The `UnauthorizedRedirectMiddleware` intercepts failed `@user_passes_test` redirects for authenticated users, sending them to their own dashboard instead of the login page.

Groups that control module access: `Jefe de Técnica`, `Técnicos`, `Jefe_de_Sistemas`, `Sistemas`, `Admin`.

### Session Token

`TokenMiddleware` (in `core/middleware.py`) generates a session token on login containing `groups`, `permissions`, `modules`, and `generated_at`. The token expires after 8 hours and regenerates if the user's groups change. Access it in views via `request.user_token` and in templates via the `token_context` context processor.

### Models

- **`core/models.py`** contains all inventory models (PC, Tablet, Switch, Router, Accesorio, Sims, Consumos, Responsables, etc.).
- Models using soft delete inherit `TimeStampedSoftDelete` (adds `is_deleted`, `created_at`, `updated_at`, `created_by`, `updated_by`). Never hard-delete these — set `is_deleted=True`.
- `UserProfile` extends `User` with a `force_password_change` flag, enforced by `ForcePasswordChangeMiddleware`.

### SIM Scrapers (`SISTEMAS/sims/`)

Scrapers use Selenium with Firefox headless (via `PyVirtualDisplay`/Xvfb) and Playwright as an alternative adapter. Cron jobs run daily at 19:30 via `django-crontab`. Logs go to `/var/log/django-cron.log`. Tesseract OCR is used for captcha reading from captured screenshots stored in `media/sims/`.

### PDF Generation (`tecnica/views_pdf.py`)

Shift reports (`InformeTurno`) are exported as PDFs using `reportlab`. The PDF logic lives in `views_pdf.py`, separate from the main CRUD views.

### HTMX / Modal CRUD

`static/js/modal-crud.js` handles the shared inline AJAX modal pattern used throughout. API search endpoints (`/tecnica/api/search/<resource>/`) return JSON for typeahead selects (via `django-select2` and custom JS).

## Production Deployment

Gunicorn + systemd service (`bolinet-django.service`). Optional Nginx reverse proxy.

```bash
gunicorn core.wsgi:application --bind 0.0.0.0:8000 --workers 4
```

Logs: `logs/django.log` (app) and `/var/log/django-cron.log` (cron).

import os
from datetime import timedelta

from .dev import *

_DEV_SECRET_KEY = SECRET_KEY

DEBUG = False

# The container always binds port 8004, so the port suffix from dev.py would
# be constant here too. Keep the default name (override via SESSION_COOKIE_NAME).
SESSION_COOKIE_NAME = os.environ.get("SESSION_COOKIE_NAME", "sessionid")

for template_engine in TEMPLATES:
    template_engine["OPTIONS"]["debug"] = False

INSTALLED_APPS = tuple(app for app in INSTALLED_APPS if app != "debug_toolbar")
MIDDLEWARE = tuple(
    middleware
    for middleware in MIDDLEWARE
    if middleware != "debug_toolbar.middleware.DebugToolbarMiddleware"
)

# PostgreSQL with PostGIS (service name "db" in docker-compose)
DATABASES = {
    "default": {
        "ENGINE": "django.contrib.gis.db.backends.postgis",
        "NAME": os.environ.get("POSTGRES_DB", "django"),
        "USER": os.environ.get("POSTGRES_USER", "django"),
        "PASSWORD": os.environ.get("POSTGRES_PASSWORD", "django"),
        "HOST": os.environ.get("POSTGRES_HOST", "db"),
        "PORT": os.environ.get("POSTGRES_PORT", "5432"),
    }
}

CELERY_BROKER_URL = os.environ.get("CELERY_BROKER_URL", "redis://redis:6379/0")
CELERY_RESULT_BACKEND = os.environ.get("CELERY_RESULT_BACKEND", "redis://redis:6379/0")
CELERY_TASK_ALWAYS_EAGER = False

# Celery default concurrency is the number of CPU cores, which lets a single
# container balloon to several GiB on large hosts. Bound it (each prefork child
# loads a full Django instance) and recycle children so long-running workers do
# not accumulate memory. All values are overridable per environment via env
# vars (e.g. in Coolify).
CELERY_WORKER_CONCURRENCY = int(os.environ.get("CELERY_WORKER_CONCURRENCY", "1"))
CELERY_WORKER_MAX_TASKS_PER_CHILD = int(
    os.environ.get("CELERY_WORKER_MAX_TASKS_PER_CHILD", "100")
)
CELERY_WORKER_MAX_MEMORY_PER_CHILD = int(
    os.environ.get("CELERY_WORKER_MAX_MEMORY_PER_CHILD", "400")
)
CELERY_WORKER_PREFETCH_MULTIPLIER = int(
    os.environ.get("CELERY_WORKER_PREFETCH_MULTIPLIER", "1")
)
CELERY_WORKER_POOL = os.environ.get("CELERY_WORKER_POOL", "prefork")

CELERY_BEAT_SCHEDULE = {
    "publish-results-reminders-hourly": {
        "task": "send_publish_results_reminders",
        "schedule": timedelta(hours=1),
        "args": (),
    },
    "send-recently-started-project-notifications": {
        "task": "send_recently_started_project_notifications",
        # Coverage window is NOTIFICATION_PROJECT_STARTED_HOURS (default 72h);
        # the tasks deduplicate, so frequent runs are safe and each project is
        # notified exactly once.
        "schedule": timedelta(days=1),
    },
    "send-recently-completed-project-notifications": {
        "task": "send_recently_completed_project_notifications",
        # Coverage window is NOTIFICATION_PROJECT_COMPLETED_HOURS (default 72h).
        "schedule": timedelta(days=1),
    },
    "send_upcoming-event-notifications": {
        "task": "send_upcoming_event_notifications",
        # Coverage window is NOTIFICATION_EVENT_STARTING_HOURS (default 72h).
        "schedule": timedelta(days=1),
    },
    "refresh_project_summaries": {
        "task": "refresh_project_summaries",
        "schedule": timedelta(minutes=30),
    },
}

ALLOWED_HOSTS = ["*"]

WAGTAILADMIN_BASE_URL = os.environ.get("WAGTAILADMIN_BASE_URL", "http://localhost:8004")

# Serve MEDIA_ROOT from Django when there is no separate reverse proxy for
# media (dev container deployments). Production overrides this via the
# SERVE_MEDIA env var / /data/.env (SERVE_MEDIA=false) and serves media via
# nginx instead.
SERVE_MEDIA = os.environ.get("SERVE_MEDIA", "1") not in ("0", "false")

# Instance-specific settings, rendered by Salt into a .env file inside the
# named volume mounted at /data (docker-compose.yml). The .env format is kept
# as-is (APLUS_CONFIG / APLUS_SOCIAL_ACCOUNTS / APLUS_SENTRY_URL). Coolify
# overrides container env vars, so the file is read directly instead of via
# os.environ.
import json
import os

from dotenv import dotenv_values

_APLUS_INSTANCE_ENV = dotenv_values("/data/.env") or {}


def _load_json_value(name, default="{}"):
    raw = _APLUS_INSTANCE_ENV.get(name)
    if not raw:
        return json.loads(default)
    return json.loads(raw)


_instance = _load_json_value("APLUS_CONFIG")
globals().update(_instance)

if globals().get("SECRET_KEY") in (
    None,
    "",
    _DEV_SECRET_KEY,
    "dev-only-secret",
):
    env_secret_key = os.environ.get("SECRET_KEY")
    if env_secret_key and env_secret_key not in (_DEV_SECRET_KEY, "dev-only-secret"):
        SECRET_KEY = env_secret_key
    else:
        from django.core.exceptions import ImproperlyConfigured

        raise ImproperlyConfigured(
            "SECRET_KEY must be configured via APLUS_CONFIG or SECRET_KEY."
        )

if _APLUS_INSTANCE_ENV.get("APLUS_SOCIAL_ACCOUNTS"):
    SOCIALACCOUNT_PROVIDERS = json.loads(_APLUS_INSTANCE_ENV["APLUS_SOCIAL_ACCOUNTS"])

if _APLUS_INSTANCE_ENV.get("APLUS_SENTRY_URL"):
    import sentry_sdk
    from sentry_sdk.integrations.django import DjangoIntegration

    sentry_sdk.init(
        dsn=_APLUS_INSTANCE_ENV["APLUS_SENTRY_URL"],
        integrations=[DjangoIntegration()],
        release=os.environ.get("GITREF", ""),
    )

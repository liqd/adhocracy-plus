import os
import sys

from .base import *

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = True

for template_engine in TEMPLATES:
    template_engine["OPTIONS"]["debug"] = True

# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = "k3l^@x53$l5@y(fo6ivgplj&q^^rmtl^enzse5ozxuepx0$s()"


# Cookies are not scoped by port, so parallel dev servers on the same host
# would overwrite each other's "sessionid" cookie. Include the port in the name.
# CSRF_COOKIE_NAME is left untouched: its name is hardcoded in static JS assets.
def _dev_server_port():
    argv = sys.argv
    executable = os.path.basename(argv[0])
    if executable.endswith("manage.py") and "runserver" in argv:
        for arg in argv[argv.index("runserver") + 1 :]:
            if arg.startswith("-"):
                continue
            return arg.rsplit(":", 1)[-1]
        # Django's default address:port when none is given.
        return "8000"
    if executable.startswith("granian"):
        for index, arg in enumerate(argv):
            if arg == "--port" and index + 1 < len(argv):
                return argv[index + 1]
            if arg.startswith("--port="):
                return arg.split("=", 1)[1]
    return None


_dev_port = _dev_server_port()
if _dev_port and not _dev_port.isdigit():
    _dev_port = None
if _dev_port:
    SESSION_COOKIE_NAME = f"sessionid_{_dev_port}"

INSTALLED_APPS += ("allauth.socialaccount.providers.dummy",)

try:
    import debug_toolbar
except ImportError:
    pass
else:
    INSTALLED_APPS += ("debug_toolbar",)
    MIDDLEWARE += ("debug_toolbar.middleware.DebugToolbarMiddleware",)

    INTERNAL_IPS = ("127.0.0.1", "localhost")

WAGTAILADMIN_BASE_URL = f"http://localhost:{_dev_port or 8004}"
SITE_ID = 1

if os.getenv("DATABASE") == "postgresql":
    DATABASES = {
        "default": {
            "ENGINE": "django.contrib.gis.db.backends.postgis",
            "NAME": "django",
            "USER": "django",
            "PASSWORD": "",
            "HOST": "",
            "PORT": "5556",
            "OPTIONS": {},
        }
    }

CELERY_TASK_ALWAYS_EAGER = True

# The local.py import happens at the end of this file so that it can overwrite
# any defaults in dev.py.
# Special cases are:
# 1) ADDITIONAL_APPS in local.py should be appended to INSTALLED_APPS.
# 2) CKEDITOR_URL should be inserted into CKEDITOR_CONFIGS in the correct location.

try:
    from .local import *
except ImportError:
    pass

try:
    from .polygons import *
except ImportError:
    pass

try:
    INSTALLED_APPS += tuple(ADDITIONAL_APPS)
except NameError:
    pass

try:
    CKEDITOR_CONFIGS["collapsible-image-editor"]["embed_provider"] = CKEDITOR_URL
    CKEDITOR_CONFIGS["video-editor"]["embed_provider"] = CKEDITOR_URL
except NameError:
    pass

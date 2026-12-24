from .dev import *

A4_ORGANISATION_FACTORY = "tests.factories.OrganisationFactory"
A4_USER_FACTORY = "tests.factories.UserFactory"

ACCOUNT_EMAIL_VERIFICATION = "optional"
ACCOUNT_EMAIL_CONFIRMATION_COOLDOWN = 0

SITE_ID = 1

WAGTAILADMIN_BASE_URL = "http://localhost:8004"

try:
    from .polygons import *
except ImportError:
    pass

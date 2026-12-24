"""Resolve the page a sidebar request was opened on to suggested nuggets."""

from urllib.parse import unquote
from urllib.parse import urlsplit

from django.db.models import Q
from django.urls import Resolver404
from django.urls import resolve
from django.urls import reverse
from wagtail.models import Page

from adhocracy4.modules import models as module_models

from .localization import get_content_language
from .models import LearningNuggetPage
from .page_contexts import MODULE_CONTEXT_PREFIX
from .page_contexts import MODULE_VIEW_NAME
from .page_contexts import VIEW_NAME_CONTEXTS
from .visibility import live_public_nuggets

MAX_FROM_PATH_LENGTH = 500

# ``wagtail.urls`` serves all CMS pages (which resolve through the catch-all)
# and ``landing_view`` shadows the Wagtail homepage at ``/``.
WAGTAIL_SERVE_VIEW = "wagtail_serve"
LANDING_PAGE_VIEW = "landing_page"

ALLOWED_FROM_VIEW_NAMES = frozenset(
    {
        WAGTAIL_SERVE_VIEW,
        LANDING_PAGE_VIEW,
        MODULE_VIEW_NAME,
        *VIEW_NAME_CONTEXTS,
    }
)


def learning_center_prefix():
    """Return the URL path prefix of the Learning Center (e.g. ``/learning-center``)."""
    return urlsplit(reverse("learning_nuggets:index")).path.rstrip("/")


def _resolve(path):
    """Resolve a path, retrying with a trailing slash once."""
    try:
        return resolve(path)
    except (Resolver404, ValueError):
        if not path.endswith("/"):
            try:
                return resolve(f"{path}/")
            except (Resolver404, ValueError):
                pass
    return None


def _sanitise_path(path):
    """Return a safe, linkable path, or an empty string.

    Only paths that resolve to a suggestion target or a Wagtail page are
    allowed. This also excludes credential-bearing routes such as project
    invitation links and account views from being forwarded or re-emitted.
    """
    path = path[:MAX_FROM_PATH_LENGTH]
    if not path.startswith("/") or path.startswith(("//", "/\\")):
        return ""

    prefix = learning_center_prefix()
    if path == prefix or path.startswith(f"{prefix}/"):
        return ""

    match = _resolve(path)
    if match is None or match.view_name not in ALLOWED_FROM_VIEW_NAMES:
        return ""
    return path


def clean_from_path(value):
    """Return a safe same-origin path, or an empty string.

    The sidebar passes the page it was opened on as ``from``. The value is only
    used to look up suggestions, but it still must resolve to a path and must
    not point back into the Learning Center.
    """
    raw = (value or "").strip()
    if raw.startswith(("//", "/\\")):
        return ""

    try:
        path = urlsplit(raw).path
    except ValueError:
        return ""
    return _sanitise_path(path)


def request_from_path(request):
    """Return the origin page path for a sidebar request.

    The explicit ``from`` parameter is authoritative. ``HX-Current-URL`` is a
    fallback for deep links and for links that forgot to forward the value; it
    is only trusted when it does not point back into the Learning Center (htmx
    updates it when navigating within the sidebar). The browser sends the
    header percent-encoded, so its path is decoded before matching.
    """
    from_path = clean_from_path(request.GET.get("from"))
    if from_path:
        return from_path

    header = request.headers.get("HX-Current-URL", "")
    if not header:
        return ""
    try:
        header_path = urlsplit(header).path
    except ValueError:
        return ""
    return _sanitise_path(unquote(header_path))


def _module_blueprint_type(module_slug, user):
    if not module_slug:
        return ""
    module = (
        module_models.Module.objects.select_related("project")
        .filter(slug=module_slug)
        .first()
    )
    if module is None or not user.has_perm("a4projects.view_project", module.project):
        return ""
    return module.blueprint_type or ""


def resolve_page_contexts(request, from_path):
    """Return the matched platform context keys and Wagtail page IDs."""
    if not from_path:
        return set(), set()

    match = _resolve(from_path)
    if match is None:
        return set(), set()

    if match.view_name in (WAGTAIL_SERVE_VIEW, LANDING_PAGE_VIEW):
        # ``find_for_request`` caches its route on the request. This view is
        # not served by Wagtail, so nothing else reads that cache afterwards.
        page = Page.find_for_request(request, from_path)
        if page is not None and all(
            restriction.accept_request(request)
            for restriction in page.get_view_restrictions()
        ):
            return set(), {page.pk}
        return set(), set()

    context_key = VIEW_NAME_CONTEXTS.get(match.view_name)
    if context_key:
        return {context_key}, set()

    if match.view_name == MODULE_VIEW_NAME:
        blueprint_type = _module_blueprint_type(
            match.kwargs.get("module_slug"), request.user
        )
        if blueprint_type:
            return {f"{MODULE_CONTEXT_PREFIX}{blueprint_type}"}, set()

    return set(), set()


def suggested_nuggets(request, from_path, language_code=None):
    """Return the live, public nuggets linked to the current page."""
    context_keys, page_ids = resolve_page_contexts(request, from_path)
    if not context_keys and not page_ids:
        return []

    if language_code is None:
        language_code = get_content_language(getattr(request, "LANGUAGE_CODE", None))

    filters = Q()
    if context_keys:
        filters |= Q(suggested_contexts__key__in=context_keys)
    if page_ids:
        # Suggestions are copied when a nugget is translated, so the stored
        # page can be in another language than the page currently viewed.
        page_translation_keys = Page.objects.filter(pk__in=page_ids).values_list(
            "translation_key", flat=True
        )
        filters |= Q(
            suggested_pages__page__translation_key__in=list(page_translation_keys)
        )

    # Uncategorized nuggets cannot be opened in the sidebar (they have no
    # detail URL), so they are not suggested either.
    resolved = [
        nugget
        for nugget in live_public_nuggets(language_code=language_code)
        if nugget.category_id
    ]
    if not resolved:
        return []

    matching_pks = set(
        LearningNuggetPage.objects.filter(pk__in=[nugget.pk for nugget in resolved])
        .filter(filters)
        .values_list("pk", flat=True)
    )
    return [nugget for nugget in resolved if nugget.pk in matching_pks]

"""Resolve the page a sidebar request was opened on to suggested nuggets."""

from urllib.parse import urlsplit

from django.db.models import Q
from django.urls import Resolver404
from django.urls import resolve
from django.urls import reverse
from wagtail.models import Page

from adhocracy4.modules import models as module_models

from .page_contexts import MODULE_CONTEXT_PREFIX
from .page_contexts import MODULE_VIEW_NAME
from .page_contexts import STATIC_PAGE_CONTEXTS
from .visibility import live_public_nuggets

MAX_FROM_PATH_LENGTH = 500

# ``wagtail.urls`` serves all CMS pages (which resolve through the catch-all)
# and ``landing_view`` shadows the Wagtail homepage at ``/``.
WAGTAIL_SERVE_VIEW = "wagtail_serve"
LANDING_PAGE_VIEW = "landing_page"


def learning_center_prefix():
    """Return the URL path prefix of the Learning Center (e.g. ``/learning-center``)."""
    return urlsplit(reverse("learning_nuggets:index")).path.rstrip("/")


def clean_from_path(value):
    """Return a safe same-origin path, or an empty string.

    The sidebar passes the page it was opened on as ``from``. The value is only
    used to look up suggestions, but it still must resolve to a path and must
    not point back into the Learning Center.
    """
    raw = (value or "").strip()
    if raw.startswith("//"):
        return ""

    try:
        path = urlsplit(raw).path[:MAX_FROM_PATH_LENGTH]
    except ValueError:
        return ""
    if not path.startswith("/"):
        return ""

    prefix = learning_center_prefix()
    if path == prefix or path.startswith(f"{prefix}/"):
        return ""
    return path


def request_from_path(request):
    """Return the origin page path for a sidebar request.

    The explicit ``from`` parameter is authoritative. ``HX-Current-URL`` is a
    fallback for deep links and for links that forgot to forward the value; it
    is only trusted when it does not point back into the Learning Center (htmx
    updates it when navigating within the sidebar).
    """
    from_path = clean_from_path(request.GET.get("from"))
    if from_path:
        return from_path
    return clean_from_path(request.headers.get("HX-Current-URL", ""))


def _resolve(path):
    """Resolve a path, retrying with a trailing slash once."""
    try:
        return resolve(path)
    except Resolver404:
        if not path.endswith("/"):
            try:
                return resolve(f"{path}/")
            except Resolver404:
                pass
    return None


def _module_blueprint_type(module_slug):
    if not module_slug:
        return ""
    return (
        module_models.Module.objects.filter(slug=module_slug)
        .values_list("blueprint_type", flat=True)
        .first()
        or ""
    )


def resolve_page_contexts(request, from_path):
    """Return the matched platform context keys and Wagtail page IDs."""
    if not from_path:
        return set(), set()

    match = _resolve(from_path)
    if match is not None and match.view_name in (
        WAGTAIL_SERVE_VIEW,
        LANDING_PAGE_VIEW,
    ):
        # ``find_for_request`` caches its route on the request. This view is
        # not served by Wagtail, so nothing else reads that cache afterwards.
        page = Page.find_for_request(request, from_path)
        return set(), {page.pk} if page is not None else set()

    if match is None:
        return set(), set()

    context_keys = {
        key
        for key, view_names in STATIC_PAGE_CONTEXTS.items()
        if match.view_name in view_names
    }

    if match.view_name == MODULE_VIEW_NAME:
        blueprint_type = _module_blueprint_type(match.kwargs.get("module_slug"))
        if blueprint_type:
            context_keys.add(f"{MODULE_CONTEXT_PREFIX}{blueprint_type}")

    return context_keys, set()


def suggested_nuggets(request, from_path):
    """Return the live, public nuggets linked to the current page."""
    context_keys, page_ids = resolve_page_contexts(request, from_path)
    if not context_keys and not page_ids:
        return []

    filters = Q()
    if context_keys:
        filters |= Q(suggested_contexts__key__in=context_keys)
    if page_ids:
        filters |= Q(suggested_pages__page_id__in=page_ids)

    # Uncategorized nuggets cannot be opened in the sidebar (they have no
    # detail URL), so they are not suggested either.
    return list(
        live_public_nuggets().filter(category__isnull=False).filter(filters).distinct()
    )


def permission_level_sort_key(level):
    """Sort key used by the category index and the suggestion groups."""
    return (
        level is None,
        level.order if level is not None else 0,
        level.name if level is not None else "",
    )

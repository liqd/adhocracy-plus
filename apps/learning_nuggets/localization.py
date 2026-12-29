"""Language resolution helpers for the multi-lingual Learning Center.

German is the primary content language. English content falls back to the
German original whenever no live English translation is available.
"""

from django.conf import settings
from django.utils import translation
from wagtail.coreutils import get_supported_content_language_variant
from wagtail.models import Locale

DEFAULT_CONTENT_LANGUAGE = "de"
SECOND_CONTENT_LANGUAGE = "en"


def content_language_codes():
    """Return the configured content language codes in preference order."""
    return [code for code, _name in settings.WAGTAIL_CONTENT_LANGUAGES]


def get_content_language(language_code=None):
    """Return the supported content language for a language code.

    Unsupported or unknown languages fall back to German.
    """
    if language_code is None:
        language_code = translation.get_language() or settings.LANGUAGE_CODE

    try:
        language_code = get_supported_content_language_variant(language_code)
    except LookupError:
        language_code = None

    supported = content_language_codes()
    if language_code in supported:
        return language_code
    if DEFAULT_CONTENT_LANGUAGE in supported:
        return DEFAULT_CONTENT_LANGUAGE
    return supported[0]


def language_chain(language_code=None):
    """Return the fallback chain: active language first, then German."""
    active = get_content_language(language_code)
    chain = [active]
    if (
        DEFAULT_CONTENT_LANGUAGE in content_language_codes()
        and DEFAULT_CONTENT_LANGUAGE not in chain
    ):
        chain.append(DEFAULT_CONTENT_LANGUAGE)
    return chain


def default_content_locale():
    """Return the Locale object used for newly created German content."""
    return Locale.objects.get(language_code=DEFAULT_CONTENT_LANGUAGE)


def resolve_translations(queryset, language_code=None):
    """Return one object per translation family using fallback rules.

    For each ``translation_key``, the object in the active language is used
    when it is present in the queryset. Otherwise the German object is used.
    The queryset is expected to already contain any visibility/liveness
    filters, so an unpublished translation is excluded and the German object
    becomes the fallback.
    """
    chain = language_chain(language_code)
    priority = {code: index for index, code in enumerate(chain)}
    selected = {}

    for obj in queryset.filter(locale__language_code__in=chain).select_related(
        "locale"
    ):
        rank = priority[obj.locale.language_code]
        current = selected.get(obj.translation_key)
        if current is None or rank < current[0]:
            selected[obj.translation_key] = (rank, obj)

    return [obj for _rank, obj in selected.values()]

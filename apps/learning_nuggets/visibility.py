from django.http import Http404

from .localization import language_chain
from .localization import resolve_translations
from .models import LearningCategory
from .models import LearningCenterPage
from .models import LearningNuggetPage
from .models import PermissionLevel


def localized_permission_levels(language_code=None):
    """Return one permission level per translation family, ordered locally."""
    levels = resolve_translations(PermissionLevel.objects.all(), language_code)
    return sorted(levels, key=lambda level: (level.order, level.name))


def localized_categories(language_code=None):
    """Return one category per translation family in display order."""
    levels = {
        level.translation_key: level
        for level in localized_permission_levels(language_code)
    }
    categories = resolve_translations(
        LearningCategory.objects.select_related("permission_level"),
        language_code,
    )
    for category in categories:
        if category.permission_level_id:
            category.permission_level = levels.get(
                category.permission_level.translation_key, category.permission_level
            )
    return sorted(categories, key=lambda category: (category.order, category.name))


def category_queryset():
    """Return the base category queryset with its related permission level."""
    return LearningCategory.objects.select_related("permission_level")


def localized_category(category_slug, language_code=None):
    """Resolve a category by its slug, preferring the active language."""
    categories = localized_categories(language_code)
    for category in categories:
        if category.slug == category_slug:
            return category, categories

    # Allow the German slug to resolve when a translation uses a different slug.
    row = (
        category_queryset()
        .filter(
            slug=category_slug, locale__language_code__in=language_chain(language_code)
        )
        .first()
    )
    if row is None:
        return None, categories
    for category in categories:
        if category.translation_key == row.translation_key:
            return category, categories
    return row, categories


def live_public_nugget_queryset():
    """Return the base queryset for live, public nuggets."""
    return (
        LearningNuggetPage.objects.live()
        .public()
        .select_related(
            "category",
            "category__permission_level",
            "icon",
            "locale",
        )
    )


def localize_nuggets(nuggets, language_code=None):
    """Attach localized categories to resolved nuggets and order them."""
    categories = {
        category.translation_key: category
        for category in localized_categories(language_code)
    }
    localized = resolve_translations(nuggets, language_code)
    for nugget in localized:
        if nugget.category_id:
            nugget.category = categories.get(
                nugget.category.translation_key, nugget.category
            )
    return sorted(localized, key=lambda nugget: nugget.order)


def live_public_nuggets(language_code=None, category=None):
    """Return one translated live, public nugget per translation family.

    Only live pages that are not inside a private section are returned. The
    active language wins when it has a live, public nugget; otherwise the
    German original is used. Category filtering happens after resolving the
    nugget families so the category of the active translation is used.
    """
    nuggets = localize_nuggets(live_public_nugget_queryset(), language_code)
    if category is None:
        return nuggets
    return [
        nugget
        for nugget in nuggets
        if nugget.category_id
        and nugget.category.translation_key == category.translation_key
    ]


def live_public_category_by_slug(category_slug, language_code=None):
    """Return the live, public category for a slug, or raise ``Http404``."""
    live_public_center(language_code=language_code)
    category, _categories = localized_category(category_slug, language_code)
    if category is None:
        raise Http404
    return category


def _nugget_translation_key_for_slug(nugget_slug, language_code=None):
    """Resolve a slug in the active language chain to a translation family."""
    chain = language_chain(language_code)
    candidates = live_public_nugget_queryset().filter(
        slug=nugget_slug, locale__language_code__in=chain
    )
    keys_by_language = {}
    for candidate in candidates:
        keys_by_language.setdefault(
            candidate.locale.language_code, candidate.translation_key
        )
    for code in chain:
        if code in keys_by_language:
            return keys_by_language[code]
    return None


def live_public_nugget(category, nugget_slug, language_code=None):
    """Return the resolved live, public nugget in a category for a slug.

    The slug may belong to any language in the active fallback chain, so a
    German slug also resolves its English translation when English is active.
    """
    nuggets = live_public_nuggets(language_code=language_code, category=category)
    for nugget in nuggets:
        if nugget.slug == nugget_slug:
            return nugget
    translation_key = _nugget_translation_key_for_slug(nugget_slug, language_code)
    if translation_key is not None:
        for nugget in nuggets:
            if nugget.translation_key == translation_key:
                return nugget
    raise Http404


def live_public_center(language_code=None):
    """Return the live Learning Center page if it is publicly viewable.

    The custom views bypass ``wagtail.urls``, so the page's own view
    restrictions are not enforced by Wagtail. If a center exists but is
    private, the whole Learning Center is hidden (mirroring the ``.public()``
    filtering used for nuggets).
    """
    pages = resolve_translations(
        LearningCenterPage.objects.live().public().select_related("locale"),
        language_code,
    )
    if pages:
        return pages[0]
    if LearningCenterPage.objects.live().exists():
        raise Http404
    return None

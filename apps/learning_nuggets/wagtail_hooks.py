from django.urls import include
from django.urls import path
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from wagtail import hooks
from wagtail.admin import widgets as wagtailadmin_widgets
from wagtail.admin.ui.menus import MenuItem
from wagtail.models import Locale
from wagtail.snippets.bulk_actions.delete import DeleteBulkAction

from .models import LearningPageContext
from .translation_views import TRANSLATABLE_PAGE_MODELS
from .translation_views import TRANSLATABLE_SNIPPET_MODELS
from .translation_views import TranslateLearningPageView
from .translation_views import TranslateLearningSnippetView


class ProtectedPageContextDeleteBulkAction(DeleteBulkAction):
    """Block bulk deletion of the seeded page contexts for superusers too.

    ``DeleteBulkAction.check_perm`` checks Django permissions directly, so the
    viewset's permission policy does not cover it. This action is registered
    after Wagtail's default action and wins for ``LearningPageContext``.
    """

    models = [LearningPageContext]

    def check_perm(self, snippet):
        return False

    @classmethod
    def execute_action(cls, objects, user=None, **kwargs):
        return 0, 0


hooks.register("register_bulk_action", ProtectedPageContextDeleteBulkAction, order=100)


def _has_untranslated_locale(instance):
    translated_ids = instance.get_translations(inclusive=True).values_list(
        "locale_id", flat=True
    )
    return Locale.objects.exclude(id__in=translated_ids).exists()


def _is_translatable_page(page):
    specific_class = getattr(page, "specific_class", None)
    return bool(specific_class) and issubclass(specific_class, TRANSLATABLE_PAGE_MODELS)


def _page_translation_url(page):
    return reverse("learning_nuggets_translation:translate_page", args=[page.pk])


def _snippet_translation_url(snippet):
    model = type(snippet)
    return reverse(
        "learning_nuggets_translation:translate_snippet",
        args=[model._meta.app_label, model._meta.model_name, snippet.pk],
    )


@hooks.register("register_admin_urls")
def register_translation_admin_urls():
    urls = [
        path(
            "page/<int:page_id>/",
            TranslateLearningPageView.as_view(),
            name="translate_page",
        ),
        path(
            "snippet/<slug:app_label>/<slug:model_name>/<int:pk>/",
            TranslateLearningSnippetView.as_view(),
            name="translate_snippet",
        ),
    ]
    return [
        path(
            "learning-nuggets/translation/",
            include(
                (urls, "learning_nuggets_translation"),
                namespace="learning_nuggets_translation",
            ),
        )
    ]


@hooks.register("register_page_listing_more_buttons")
def page_listing_translate_buttons(page, user, next_url=None):
    if (
        page.is_root()
        or not _is_translatable_page(page)
        or not page.permissions_for_user(user).can_edit()
        or not _has_untranslated_locale(page)
    ):
        return
    yield wagtailadmin_widgets.Button(
        _("Translate"),
        _page_translation_url(page),
        icon_name="globe",
        priority=60,
    )


@hooks.register("register_page_header_buttons")
def page_header_translate_buttons(page, user, view_name, next_url=None):
    if (
        page.is_root()
        or not _is_translatable_page(page)
        or not page.permissions_for_user(user).can_edit()
        or not _has_untranslated_locale(page)
    ):
        return
    yield wagtailadmin_widgets.Button(
        _("Translate"),
        _page_translation_url(page),
        icon_name="globe",
        attrs={
            "title": _("Translate this page")
            % {"title": page.get_admin_display_title()}
        },
        priority=80,
    )


@hooks.register("register_snippet_listing_buttons")
def register_snippet_translation_buttons(snippet, user, next_url=None):
    model = type(snippet)
    if model not in TRANSLATABLE_SNIPPET_MODELS:
        return
    policy = model.snippet_viewset.permission_policy
    if not policy.user_has_permission_for_instance(user, "change", snippet):
        return
    if not _has_untranslated_locale(snippet):
        return
    yield MenuItem(
        _("Translate"),
        _snippet_translation_url(snippet),
        icon_name="globe",
        priority=100,
    )

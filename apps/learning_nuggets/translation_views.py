from django import forms
from django.core.exceptions import PermissionDenied
from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import Http404
from django.shortcuts import get_object_or_404
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from django.views.generic import TemplateView
from wagtail.admin import messages
from wagtail.coreutils import find_available_slug
from wagtail.models import Locale
from wagtail.models import Page
from wagtail.snippets.views.snippets import get_snippet_model_from_url_params

from .models import LearningCategory
from .models import LearningCenterPage
from .models import LearningNuggetPage
from .models import PermissionLevel

TRANSLATABLE_PAGE_MODELS = (LearningCenterPage, LearningNuggetPage)
TRANSLATABLE_SNIPPET_MODELS = (LearningCategory, PermissionLevel)


class TranslateForm(forms.Form):
    locale = forms.ModelChoiceField(
        queryset=Locale.objects.none(),
        label=_("Translate to"),
        empty_label=None,
    )

    def __init__(self, instance, *args, **kwargs):
        super().__init__(*args, **kwargs)
        translated_locale_ids = instance.get_translations(inclusive=True).values_list(
            "locale_id", flat=True
        )
        self.fields["locale"].queryset = Locale.objects.exclude(
            id__in=translated_locale_ids
        )


class PageTranslateForm(TranslateForm):
    include_subtree = forms.BooleanField(
        required=False,
        label=_("Translate child pages too"),
    )

    def __init__(self, page, *args, **kwargs):
        super().__init__(page, *args, **kwargs)
        if not page.get_children().exists():
            self.fields.pop("include_subtree")


def _check_translation_permissions(source, destination_parent, user):
    """Check that the user may copy a page below the destination parent.

    ``Page.copy()`` skips Wagtail's permission checks, so the translation
    action verifies each copied page and destination explicitly.
    """
    if user is None:
        return
    if not source.permissions_for_user(user).can_edit():
        raise PermissionDenied
    if not destination_parent.permissions_for_user(user).can_add_subpage():
        raise PermissionDenied


def copy_page_for_translation(page, locale, include_subtree=False, user=None):
    """Copy a Learning Center page into another locale.

    Unlike Wagtail's ``copy_for_translation()``, this does not require the
    parent page to have its own translation. Child pages are placed under the
    parent translation when it exists, otherwise under the existing parent so
    CMS pages can stay single, dual-field records.
    """
    with transaction.atomic():
        return _copy_page_for_translation(
            page, locale, include_subtree=include_subtree, user=user
        )


def _copy_page_for_translation(page, locale, include_subtree, user):
    source = page if page.live else page.get_latest_revision_as_object()
    source = source.specific
    parent = source.get_parent().specific

    translated_parent = None
    if not parent.is_root():
        translated_parent = parent.get_translation_or_none(locale)
    if translated_parent is None and isinstance(source, LearningNuggetPage):
        if isinstance(parent, LearningCenterPage):
            translated_parent = _copy_page_for_translation(
                parent, locale, include_subtree=False, user=user
            )
    if translated_parent is None:
        translated_parent = parent

    _check_translation_permissions(source, translated_parent, user)

    slug = find_available_slug(translated_parent, source.slug)
    translated = source.copy(
        to=translated_parent,
        update_attrs={"locale": locale, "slug": slug},
        copy_revisions=False,
        keep_live=False,
        reset_translation_key=False,
        log_action="wagtail.copy_for_translation",
        user=user,
    )

    if include_subtree:
        for child in source.get_children():
            if child.has_translation(locale):
                continue
            _copy_page_for_translation(
                child.specific,
                locale,
                include_subtree=True,
                user=user,
            )

    return translated


class TranslateViewMixin(TemplateView):
    template_name = "a4_candy_learning_nuggets/translate.html"
    object = None
    form_class = TranslateForm

    def get_title(self):
        return _("Translate")

    def get_subtitle(self):
        return self.object.get_admin_display_title()

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            {
                "title": self.get_title(),
                "subtitle": self.get_subtitle(),
                "object": self.object,
            }
        )
        context.setdefault("form", self.get_form())
        return context

    def get_form(self):
        if self.request.method == "POST":
            return self.form_class(self.object, self.request.POST)
        return self.form_class(self.object)

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            raise PermissionDenied
        self.object = self.get_object(request)
        return super().dispatch(request, *args, **kwargs)


class TranslateLearningPageView(TranslateViewMixin):
    form_class = PageTranslateForm

    def get_object(self, request):
        page = get_object_or_404(Page, pk=self.kwargs["page_id"]).specific
        if not isinstance(page, TRANSLATABLE_PAGE_MODELS):
            raise Http404
        if not page.permissions_for_user(request.user).can_edit():
            raise PermissionDenied
        return page

    def get_subtitle(self):
        return self.object.get_admin_display_title()

    def post(self, request, *args, **kwargs):
        form = self.get_form()
        if form.is_valid():
            locale = form.cleaned_data["locale"]
            include_subtree = form.cleaned_data.get("include_subtree", False)
            translated = copy_page_for_translation(
                self.object,
                locale,
                include_subtree=include_subtree,
                user=request.user,
            )
            messages.success(request, _("The translation was created."))
            return redirect(reverse("wagtailadmin_pages:edit", args=[translated.pk]))
        return self.render_to_response(self.get_context_data(form=form))


class TranslateLearningSnippetView(TranslateViewMixin):
    def get_object(self, request):
        model = get_snippet_model_from_url_params(
            self.kwargs["app_label"], self.kwargs["model_name"]
        )
        if model not in TRANSLATABLE_SNIPPET_MODELS:
            raise Http404
        instance = get_object_or_404(model, pk=self.kwargs["pk"])
        policy = model.snippet_viewset.permission_policy
        if not policy.user_has_permission_for_instance(
            request.user, "change", instance
        ):
            raise PermissionDenied
        return instance

    def get_subtitle(self):
        return str(self.object)

    def post(self, request, *args, **kwargs):
        form = self.get_form()
        if form.is_valid():
            locale = form.cleaned_data["locale"]
            translated = self.object.copy_for_translation(locale)
            try:
                with transaction.atomic():
                    translated.full_clean()
                    translated.save()
            except ValidationError as exc:
                for message in exc.messages:
                    form.add_error(None, message)
                return self.render_to_response(self.get_context_data(form=form))
            messages.success(request, _("The translation was created."))
            edit_url_name = type(self.object).snippet_viewset.get_url_name("edit")
            return redirect(reverse(edit_url_name, args=[translated.pk]))
        return self.render_to_response(self.get_context_data(form=form))

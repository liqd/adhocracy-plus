from django import forms
from django.db import models
from django.urls import reverse
from django.utils.text import slugify
from django.utils.translation import gettext_lazy as _
from modelcluster.fields import ParentalKey
from modelcluster.fields import ParentalManyToManyField
from wagtail.admin.panels import FieldPanel
from wagtail.admin.panels import MultiFieldPanel
from wagtail.admin.panels import MultipleChooserPanel
from wagtail.admin.panels import PageChooserPanel
from wagtail.fields import StreamField
from wagtail.images import get_image_model_string
from wagtail.models import Orderable
from wagtail.models import Page
from wagtail.permission_policies import ModelPermissionPolicy
from wagtail.search import index
from wagtail.snippets.models import register_snippet
from wagtail.snippets.views.snippets import SnippetViewSet

from .blocks import LearningContentBlock


@register_snippet
class PermissionLevel(models.Model):
    """Editable permission level that groups learning categories."""

    name = models.CharField(max_length=60, unique=True)
    order = models.IntegerField(default=0)

    panels = [
        FieldPanel("name"),
        FieldPanel("order"),
    ]

    class Meta:
        ordering = ["order", "name"]
        verbose_name = "Permission Level"
        verbose_name_plural = "Permission Levels"

    def __str__(self):
        return self.name


class LearningPageContext(models.Model):
    """Linkable platform page type used for sidebar suggestions.

    The rows are seeded by a data migration. ``key`` is the stable identifier
    used by the matcher and must not be edited through the admin.
    """

    key = models.CharField(max_length=64, unique=True, editable=False)
    label = models.CharField(max_length=120)
    order = models.IntegerField(default=0)

    panels = [
        FieldPanel("key", read_only=True),
        FieldPanel("label"),
        FieldPanel("order"),
    ]

    class Meta:
        ordering = ["order", "label"]
        verbose_name = "Learning Page Context"
        verbose_name_plural = "Learning Page Contexts"

    def __str__(self):
        return self.label


class LearningPageContextPermissionPolicy(ModelPermissionPolicy):
    """Allow editing contexts, but not creating or deleting them."""

    def user_has_permission(self, user, action):
        if action in {"add", "delete"}:
            return False
        return super().user_has_permission(user, action)


class LearningPageContextViewSet(SnippetViewSet):
    model = LearningPageContext

    @property
    def permission_policy(self):
        return LearningPageContextPermissionPolicy(self.model)


register_snippet(LearningPageContextViewSet)


@register_snippet
class LearningCategory(models.Model):
    name = models.CharField(
        max_length=60,
        verbose_name=_("Internal name"),
        help_text=_(
            "Internal name used in Wagtail, e.g. to tell categories with the "
            "same public name apart."
        ),
    )
    public_name = models.CharField(
        max_length=60,
        blank=True,
        verbose_name=_("Public name"),
        help_text=_(
            "Name shown in the Learning Center. Leave empty to use the "
            "internal name."
        ),
    )
    description = models.CharField(max_length=255, blank=True)
    slug = models.SlugField(unique=True, blank=True)
    permission_level = models.ForeignKey(
        PermissionLevel,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="categories",
    )
    order = models.IntegerField(default=0)

    panels = [
        FieldPanel("name"),
        FieldPanel("public_name"),
        FieldPanel("description"),
        FieldPanel("slug"),
        FieldPanel("permission_level"),
        FieldPanel("order"),
    ]

    class Meta:
        ordering = ["order", "name"]
        verbose_name = "Learning Category"
        verbose_name_plural = "Learning Categories"

    @property
    def display_name(self):
        """Name shown in the Learning Center, falling back to the internal name."""
        return self.public_name or self.name

    def save(self, *args, update_fields=None, **kwargs):
        if not self.slug:
            base_slug = slugify(self.public_name) or slugify(self.name)
            max_length = self._meta.get_field("slug").max_length
            unique_slug = base_slug[:max_length]
            counter = 1

            while LearningCategory.objects.filter(slug=unique_slug).exists():
                suffix = f"-{counter}"
                unique_slug = f"{base_slug[: max_length - len(suffix)]}{suffix}"
                counter += 1

            self.slug = unique_slug

        if update_fields:
            update_fields = {"slug"}.union(update_fields)
        super().save(*args, update_fields=update_fields, **kwargs)

    def ordered_nuggets(self):
        """Live, non-private nuggets of this category in display order."""
        return (
            LearningNuggetPage.objects.live()
            .public()
            .select_related("icon")
            .filter(category=self)
            .order_by("order")
        )

    def __str__(self):
        return self.name


class LearningCenterPage(Page):
    """
    Singleton page model for the Learning Center.
    Will contain all learning nuggets organized by category.
    """

    max_count = 1  # Ensures only one instance can be created

    parent_page_types = ["a4_candy_cms_pages.HomePage"]
    subpage_types = ["LearningNuggetPage"]

    class Meta:
        verbose_name = "Learning Center Page"


class LearningNuggetPage(Page, Orderable):
    category = models.ForeignKey(
        LearningCategory,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="nuggets",
    )

    icon = models.ForeignKey(
        get_image_model_string(),
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        help_text=_("Upload a PNG icon for this nugget (recommended size: 24x24px)."),
    )

    read_length = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text=_("Estimated reading time in minutes."),
    )

    content = StreamField(
        [("learning_nugget", LearningContentBlock())],
        use_json_field=True,
        blank=True,
    )

    suggested_contexts = ParentalManyToManyField(
        "LearningPageContext",
        blank=True,
        related_name="nuggets",
        verbose_name=_("Suggested platform pages"),
    )

    search_fields = Page.search_fields + [
        index.SearchField("content"),
    ]

    content_panels = Page.content_panels + [
        FieldPanel("category"),
        FieldPanel("icon"),
        FieldPanel("read_length"),
        FieldPanel("content"),
        FieldPanel("order"),
        MultiFieldPanel(
            [
                FieldPanel(
                    "suggested_contexts",
                    widget=forms.CheckboxSelectMultiple,
                ),
                MultipleChooserPanel(
                    "suggested_pages",
                    chooser_field_name="page",
                ),
            ],
            heading=_("Suggested for pages"),
            classname="collapsible",
        ),
    ]

    parent_page_types = ["LearningCenterPage"]
    subpage_types = []
    order = models.IntegerField(default=0)

    def get_absolute_url(self):
        if self.category:
            return reverse(
                "learning_nuggets:nugget-detail",
                kwargs={"category_slug": self.category.slug, "nugget_slug": self.slug},
            )
        return "#"  # Fallback if no category

    class Meta:
        verbose_name = "Learning Nugget Page"
        ordering = ["order"]


class LearningNuggetSuggestedPage(Orderable):
    """A Wagtail page on which a learning nugget is suggested."""

    nugget = ParentalKey(
        "LearningNuggetPage",
        on_delete=models.CASCADE,
        related_name="suggested_pages",
    )
    page = models.ForeignKey(
        "wagtailcore.Page",
        on_delete=models.CASCADE,
        related_name="+",
        verbose_name=_("Page"),
    )

    panels = [PageChooserPanel("page")]

    class Meta:
        ordering = ["sort_order"]
        verbose_name = "Suggested page"
        verbose_name_plural = "Suggested pages"
        constraints = [
            models.UniqueConstraint(
                fields=["nugget", "page"],
                name="unique_nugget_suggested_page",
            )
        ]

    def __str__(self):
        return self.page.title if self.page_id else ""

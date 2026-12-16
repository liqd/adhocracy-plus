from django import template
from django.core import signing
from django.urls import reverse
from wagtail.embeds.embeds import get_embed
from wagtail.embeds.exceptions import EmbedException
from wagtail.images.shortcuts import get_rendition_or_not_found

from apps.learning_nuggets.suggestions import clean_from_path
from apps.learning_nuggets.views import EMBED_THUMBNAIL_SALT

register = template.Library()


@register.filter
def learning_from_path(value):
    """Return the sanitized origin path, or an empty string."""
    return clean_from_path(value)


@register.simple_tag
def get_first_nugget_image(nugget, rendition_spec):
    """Gets the first thumbnail from a nugget's content StreamField."""
    for block in nugget.specific.content:
        if block.block_type == "learning_nugget":
            image = block.value.get("thumbnail")
            if image:
                return get_rendition_or_not_found(image, rendition_spec)
    return None


@register.filter(name="filter_by_block_type")
def filter_by_block_type(blocks, block_type):
    """Filters StreamField blocks by their block_type."""
    return [block for block in blocks if block.block_type == block_type and block.value]


@register.filter
def same_heading(value, other):
    """Compare two headings ignoring case and whitespace, but not diacritics.

    ``slugify`` would also drop umlauts and punctuation, so distinct headings
    such as "Fördern" and "Fordern" would be treated as equal.
    """
    normalised = " ".join(str(value or "").split()).casefold()
    return normalised == " ".join(str(other or "").split()).casefold()


@register.simple_tag
def embed_thumbnail_url(url):
    """Return a same-origin proxy URL for the video's preview image."""
    if not url:
        return ""

    try:
        embed = get_embed(url)
    except EmbedException:
        return ""

    thumbnail_url = getattr(embed, "thumbnail_url", None)
    if not thumbnail_url:
        return ""

    token = signing.dumps(thumbnail_url, salt=EMBED_THUMBNAIL_SALT)
    return reverse("learning_nuggets:embed-thumbnail", kwargs={"token": token})

from django import template
from wagtail.images.shortcuts import get_rendition_or_not_found

register = template.Library()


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

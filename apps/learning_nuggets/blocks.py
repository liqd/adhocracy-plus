import re
from html import unescape

from django.core.exceptions import ValidationError
from django.utils.html import strip_tags
from django.utils.translation import gettext_lazy as _
from wagtail import blocks
from wagtail.documents.blocks import DocumentChooserBlock
from wagtail.embeds.blocks import EmbedBlock
from wagtail.images.blocks import ImageBlock

from apps.cms.blocks import VideoBlock


class LearningExtrasBlock(blocks.StreamBlock):
    image = ImageBlock(
        required=False,
        help_text=_(
            "Upload an image that visually captures the content "
            "(recommended size: 600x400px, 3:2 ratio)"
        ),
    )
    video = VideoBlock(
        required=False,
        help_text=_(
            "Upload or select an instructional video to complement the written content "
            "(MP4 format recommended - 20 MB). Use the embed option below for "
            "larger videos hosted on YouTube or Vimeo."
        ),
    )
    embed = EmbedBlock(
        required=False,
        label=_("Video embed"),
        help_text=_(
            "Paste a YouTube or Vimeo link to embed a video without uploading a file. "
            "Recommended for videos larger than 20 MB."
        ),
    )
    document = DocumentChooserBlock(
        required=False,
        help_text=_(
            "Upload related documents such as worksheets, guides, "
            "or additional resources (PDF format recommended)"
        ),
    )

    class Meta:
        label = "Media & Resources"
        icon = "placeholder"
        help_text = "Add optional media or documents as needed."


RICH_TEXT_MEDIA_RE = re.compile(r"<(?:img|embed|iframe|video|audio)\b", re.IGNORECASE)


def _has_renderable_extras(extras):
    """Return whether an extras stream renders anything on the page."""
    for child in extras or []:
        if child.block_type == "video":
            # The video template only renders with a selected media file or a
            # transcript; title and description are shown within the media block.
            if child.value.get("media") or child.value.get("transcript"):
                return True
        elif child.value:
            return True
    return False


class LearningContentBlock(blocks.StructBlock):
    title = blocks.CharBlock(
        required=False,
        max_length=100,
        label=_("Section heading (optional)"),
        help_text=_(
            "Optional heading for this content section (max 100 characters). "
            "Leave it empty or repeat the page title to show only the page title."
        ),
    )
    description = blocks.RichTextBlock(
        required=False,
        help_text=_(
            "Provide a comprehensive description of the learning nugget, "
            "including key takeaways and learning objectives"
        ),
    )
    thumbnail = ImageBlock(
        required=False,
        help_text=_(
            "Upload a representative image that visually captures the content "
            "(recommended size: 600x400px, 3:2 ratio)"
        ),
    )
    extras = LearningExtrasBlock(
        required=False,
        label="Extras",
        help_text=_(
            "Choose optional content: videos, video embeds, images, or documents."
        ),
    )

    def clean(self, value):
        value = super().clean(value)

        description = value.get("description")
        description_html = str(description) if description else ""
        description_text = unescape(strip_tags(description_html)).replace("\xa0", " ")

        has_text = (
            bool((value.get("title") or "").strip())
            or bool(description_text.strip())
            or bool(RICH_TEXT_MEDIA_RE.search(description_html))
        )

        if not has_text and not value.get("thumbnail"):
            if not _has_renderable_extras(value.get("extras")):
                raise ValidationError(_("Please add some content to this block."))

        return value

    class Meta:
        template = "a4_candy_learning_nuggets/blocks/learning_content_block.html"
        icon = "media"
        label = "Learning Nugget Content"

import wagtail.fields
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("a4_candy_learning_nuggets", "0009_permission_level_and_nugget_metadata"),
    ]

    operations = [
        migrations.AddField(
            model_name="learningcategory",
            name="public_name",
            field=models.CharField(
                blank=True,
                help_text="Name shown in the Learning Center. Leave empty to use the internal name.",
                max_length=60,
                verbose_name="Public name",
            ),
        ),
        migrations.AlterField(
            model_name="learningcategory",
            name="name",
            field=models.CharField(
                help_text="Internal name used in Wagtail, e.g. to tell categories with the same public name apart.",
                max_length=60,
                verbose_name="Internal name",
            ),
        ),
        migrations.AlterField(
            model_name="learningnuggetpage",
            name="content",
            field=wagtail.fields.StreamField(
                [("learning_nugget", 12)],
                blank=True,
                block_lookup={
                    0: (
                        "wagtail.blocks.CharBlock",
                        (),
                        {
                            "help_text": "Optional heading for this content section (max 100 characters). Leave it empty or repeat the page title to show only the page title.",
                            "label": "Section heading (optional)",
                            "max_length": 100,
                            "required": False,
                        },
                    ),
                    1: (
                        "wagtail.blocks.RichTextBlock",
                        (),
                        {
                            "help_text": "Provide a comprehensive description of the learning nugget, including key takeaways and learning objectives",
                            "required": False,
                        },
                    ),
                    2: (
                        "wagtail.images.blocks.ImageBlock",
                        [],
                        {
                            "help_text": "Upload a representative image that visually captures the content (recommended size: 600x400px, 3:2 ratio)"
                        },
                    ),
                    3: (
                        "wagtail.images.blocks.ImageBlock",
                        [],
                        {
                            "help_text": "Upload an image that visually captures the content (recommended size: 600x400px, 3:2 ratio)"
                        },
                    ),
                    4: (
                        "wagtail.blocks.CharBlock",
                        (),
                        {"max_length": 130, "required": False},
                    ),
                    5: (
                        "wagtail.blocks.CharBlock",
                        (),
                        {
                            "help_text": "Please insert a short description of the video (character limit 500).",
                            "max_length": 500,
                            "required": False,
                        },
                    ),
                    6: (
                        "wagtail.documents.blocks.DocumentChooserBlock",
                        (),
                        {
                            "help_text": "Please upload or choose a media file with any of the following extensions: MP4, WebM, MP3, WAV",
                            "required": False,
                        },
                    ),
                    7: (
                        "wagtail.blocks.RichTextBlock",
                        (),
                        {
                            "features": [
                                "bold",
                                "italic",
                                "ol",
                                "ul",
                                "link",
                                "document-link",
                            ],
                            "help_text": "You can add the video's transcript here (unlimited characters).",
                            "required": False,
                        },
                    ),
                    8: (
                        "wagtail.blocks.StructBlock",
                        [
                            [
                                ("title", 4),
                                ("description", 5),
                                ("media", 6),
                                ("transcript", 7),
                            ]
                        ],
                        {
                            "help_text": "Upload or select an instructional video to complement the written content (MP4 format recommended - 20 MB). Use the embed option below for larger videos hosted on YouTube or Vimeo.",
                            "required": False,
                        },
                    ),
                    9: (
                        "wagtail.embeds.blocks.EmbedBlock",
                        (),
                        {
                            "help_text": "Paste a YouTube or Vimeo link to embed a video without uploading a file. Recommended for videos larger than 20 MB.",
                            "label": "Video embed",
                            "required": False,
                        },
                    ),
                    10: (
                        "wagtail.documents.blocks.DocumentChooserBlock",
                        (),
                        {
                            "help_text": "Upload related documents such as worksheets, guides, or additional resources (PDF format recommended)",
                            "required": False,
                        },
                    ),
                    11: (
                        "wagtail.blocks.StreamBlock",
                        [[("image", 3), ("video", 8), ("embed", 9), ("document", 10)]],
                        {
                            "help_text": "Choose optional content: videos, video embeds, images, or documents.",
                            "label": "Extras",
                            "required": False,
                        },
                    ),
                    12: (
                        "wagtail.blocks.StructBlock",
                        [
                            [
                                ("title", 0),
                                ("description", 1),
                                ("thumbnail", 2),
                                ("extras", 11),
                            ]
                        ],
                        {},
                    ),
                },
            ),
        ),
    ]

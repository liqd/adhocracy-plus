import uuid

from django.db import migrations

DEFAULT_LANGUAGE_CODE = "de"
SECOND_LANGUAGE_CODE = "en"


def bootstrap_content_locales(apps, schema_editor):
    """Move pre-i18n content into the German locale and add English.

    Before Wagtail i18n was enabled there was a single locale created from
    ``LANGUAGE_CODE`` (English). All existing content is German, so that
    default locale is re-labelled as German (keeping its primary key so all
    existing pages stay attached) and a new English locale is created.
    """
    Locale = apps.get_model("wagtailcore", "Locale")
    Page = apps.get_model("wagtailcore", "Page")
    PermissionLevel = apps.get_model("a4_candy_learning_nuggets", "PermissionLevel")
    LearningCategory = apps.get_model("a4_candy_learning_nuggets", "LearningCategory")

    german = Locale.objects.filter(language_code=DEFAULT_LANGUAGE_CODE).first()
    english = Locale.objects.filter(language_code=SECOND_LANGUAGE_CODE).first()

    if german is None:
        if english is not None:
            english.language_code = DEFAULT_LANGUAGE_CODE
            english.save(update_fields=["language_code"])
            german = english
            english = None
        else:
            german = Locale.objects.create(language_code=DEFAULT_LANGUAGE_CODE)

    if english is None:
        english = Locale.objects.filter(language_code=SECOND_LANGUAGE_CODE).first()
    if english is None:
        english = Locale.objects.create(language_code=SECOND_LANGUAGE_CODE)

    # If both locales already existed, treat existing page families without a
    # German counterpart as German pre-i18n content.
    german_translation_keys = set(
        Page.objects.filter(locale_id=german.pk).values_list(
            "translation_key", flat=True
        )
    )
    for page in Page.objects.filter(locale_id=english.pk).iterator():
        if page.translation_key not in german_translation_keys:
            Page.objects.filter(pk=page.pk).update(locale_id=german.pk)

    for model in (PermissionLevel, LearningCategory):
        for instance in model.objects.all().iterator():
            instance.locale_id = german.pk
            if instance.translation_key is None:
                instance.translation_key = uuid.uuid4()
            instance.save(update_fields=["locale", "translation_key"])


class Migration(migrations.Migration):
    dependencies = [
        ("a4_candy_learning_nuggets", "0014_bootstrap_translatable_snippets"),
    ]

    operations = [
        migrations.RunPython(bootstrap_content_locales, migrations.RunPython.noop),
    ]

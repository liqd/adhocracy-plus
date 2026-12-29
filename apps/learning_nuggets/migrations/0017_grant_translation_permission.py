from django.db import migrations


class Migration(migrations.Migration):
    """No-op migration kept for history.

    Translation is scoped to Learning Center pages and snippets in the app's
    own admin workflow and now uses their normal edit permissions, so the
    former global ``simple_translation`` permission is not needed.
    """

    dependencies = [
        ("a4_candy_learning_nuggets", "0016_switch_translatable_snippets"),
    ]

    operations = []

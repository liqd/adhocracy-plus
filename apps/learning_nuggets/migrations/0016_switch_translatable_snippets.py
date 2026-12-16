import uuid

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("a4_candy_learning_nuggets", "0015_bootstrap_translatable_data"),
    ]

    operations = [
        migrations.AlterField(
            model_name="permissionlevel",
            name="locale",
            field=models.ForeignKey(
                editable=False,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="+",
                to="wagtailcore.locale",
                verbose_name="locale",
            ),
        ),
        migrations.AlterField(
            model_name="permissionlevel",
            name="translation_key",
            field=models.UUIDField(default=uuid.uuid4, editable=False),
        ),
        migrations.AlterField(
            model_name="learningcategory",
            name="locale",
            field=models.ForeignKey(
                editable=False,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="+",
                to="wagtailcore.locale",
                verbose_name="locale",
            ),
        ),
        migrations.AlterField(
            model_name="learningcategory",
            name="translation_key",
            field=models.UUIDField(default=uuid.uuid4, editable=False),
        ),
        migrations.AlterUniqueTogether(
            name="permissionlevel",
            unique_together={("translation_key", "locale")},
        ),
        migrations.AlterUniqueTogether(
            name="learningcategory",
            unique_together={("translation_key", "locale")},
        ),
        migrations.AddConstraint(
            model_name="permissionlevel",
            constraint=models.UniqueConstraint(
                fields=("locale", "name"),
                name="unique_permission_level_name_per_locale",
            ),
        ),
        migrations.AddConstraint(
            model_name="learningcategory",
            constraint=models.UniqueConstraint(
                fields=("locale", "slug"),
                name="unique_learning_category_slug_per_locale",
            ),
        ),
    ]

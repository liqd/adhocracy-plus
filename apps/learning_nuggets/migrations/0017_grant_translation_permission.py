from django.db import migrations


def grant_submit_translation_permission(apps, schema_editor):
    """Allow existing editors to create translations.

    ``wagtail.contrib.simple_translation`` adds a new permission that existing
    Wagtail editor groups do not have. Grant it to groups that can already
    edit pages or learning nugget snippets, so they can create translations of
    content they are allowed to edit.
    """
    Group = apps.get_model("auth", "Group")
    Permission = apps.get_model("auth", "Permission")
    GroupPagePermission = apps.get_model("wagtailcore", "GroupPagePermission")
    GroupCollectionPermission = apps.get_model(
        "wagtailcore", "GroupCollectionPermission"
    )

    permission = Permission.objects.filter(
        content_type__app_label="simple_translation",
        codename="submit_translation",
    ).first()
    if permission is None:
        return

    page_group_ids = set(
        GroupPagePermission.objects.filter(
            permission__content_type__app_label="wagtailcore",
            permission__codename__in=("change_page", "add_page"),
        ).values_list("group_id", flat=True)
    )
    snippet_group_ids = set(
        GroupCollectionPermission.objects.filter(
            permission__content_type__app_label="a4_candy_learning_nuggets",
            permission__codename__startswith="change_",
        ).values_list("group_id", flat=True)
    )
    for group in Group.objects.filter(pk__in=page_group_ids | snippet_group_ids):
        group.permissions.add(permission)


class Migration(migrations.Migration):
    dependencies = [
        ("a4_candy_learning_nuggets", "0016_switch_translatable_snippets"),
        ("simple_translation", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(
            grant_submit_translation_permission, migrations.RunPython.noop
        ),
    ]

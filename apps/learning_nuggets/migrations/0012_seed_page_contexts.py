from django.db import migrations

# Keep this list in sync with apps/learning_nuggets/page_contexts.py. The
# migration is intentionally self-contained so it keeps working if the registry
# moves or is renamed later.
PAGE_CONTEXTS = [
    ("organisation", "Organisation page"),
    ("project", "Project page"),
    ("project-dashboard", "Project dashboard"),
    ("project-settings", "Project settings"),
    ("moderation-dashboard", "Moderation dashboard"),
    ("module:BS", "Module page: Brainstorming"),
    ("module:MBS", "Module page: Spatial Brainstorming"),
    ("module:IC", "Module page: Idea Challenge"),
    ("module:MIC", "Module page: Spatial Idea Challenge"),
    ("module:TR", "Module page: Text Review"),
    ("module:PO", "Module page: Poll"),
    ("module:PB", "Module page: Participatory Budgeting"),
    ("module:IE", "Module page: Interactive Event"),
    ("module:TP", "Module page: Prioritization"),
    ("module:DB", "Module page: Debate"),
]


def seed_page_contexts(apps, schema_editor):
    LearningPageContext = apps.get_model(
        "a4_candy_learning_nuggets", "LearningPageContext"
    )
    for index, (key, label) in enumerate(PAGE_CONTEXTS):
        LearningPageContext.objects.update_or_create(
            key=key,
            defaults={"label": label, "order": (index + 1) * 10},
        )


def remove_page_contexts(apps, schema_editor):
    LearningPageContext = apps.get_model(
        "a4_candy_learning_nuggets", "LearningPageContext"
    )
    LearningPageContext.objects.filter(
        key__in=[key for key, _ in PAGE_CONTEXTS]
    ).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("a4_candy_learning_nuggets", "0011_suggested_content"),
    ]

    operations = [
        migrations.RunPython(seed_page_contexts, remove_page_contexts),
    ]

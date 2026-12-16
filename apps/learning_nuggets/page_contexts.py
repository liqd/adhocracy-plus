"""Page types a learning nugget can be suggested on.

The context keys are stored in :class:`~apps.learning_nuggets.models.LearningPageContext`
and referenced by the nugget selections. ``VIEW_NAME_CONTEXTS`` maps the Django
URL name of a platform page to its context key; module pages are matched
dynamically from ``Module.blueprint_type``.

Adding a new platform page type requires a code change here (to extend the
matcher) and a data migration that seeds the corresponding
``LearningPageContext`` row.
"""

MODULE_CONTEXT_PREFIX = "module:"
MODULE_VIEW_NAME = "module-detail"

# Django URL name -> context key for the platform pages that can be linked.
# Module pages are handled separately because their blueprint type is looked up.
VIEW_NAME_CONTEXTS = {
    "organisation": "organisation",
    "project-detail": "project",
    "a4dashboard:project-list": "project-dashboard",
    "a4dashboard:dashboard-basic-edit": "project-settings",
    "a4dashboard:project-moderation": "moderation-dashboard",
}

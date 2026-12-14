"""Page types a learning nugget can be suggested on.

The keys are stored in :class:`~apps.learning_nuggets.models.LearningPageContext`
and are matched against the URL of the page the user is currently on. They must
stay stable, because the stored selections reference them.

Adding a new platform page type requires a code change here (to extend the
matcher) and a data migration that seeds the corresponding
``LearningPageContext`` row. Module pages are matched dynamically from
``Module.blueprint_type``.
"""

MODULE_CONTEXT_PREFIX = "module:"
MODULE_VIEW_NAME = "module-detail"

# Django URL names of the platform pages that can be linked. The module pages
# are handled separately because their blueprint type has to be looked up.
STATIC_PAGE_CONTEXTS = {
    "organisation": ("organisation",),
    "project": ("project-detail",),
    "project-dashboard": ("a4dashboard:project-list",),
    "project-settings": ("a4dashboard:dashboard-basic-edit",),
    "moderation-dashboard": ("a4dashboard:project-moderation",),
}

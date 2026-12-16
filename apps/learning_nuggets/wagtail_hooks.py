from wagtail import hooks
from wagtail.snippets.bulk_actions.delete import DeleteBulkAction

from .models import LearningPageContext


class ProtectedPageContextDeleteBulkAction(DeleteBulkAction):
    """Block bulk deletion of the seeded page contexts for superusers too.

    ``DeleteBulkAction.check_perm`` checks Django permissions directly, so the
    viewset's permission policy does not cover it. This action is registered
    after Wagtail's default action and wins for ``LearningPageContext``.
    """

    models = [LearningPageContext]

    def check_perm(self, snippet):
        return False

    @classmethod
    def execute_action(cls, objects, user=None, **kwargs):
        return 0, 0


hooks.register("register_bulk_action", ProtectedPageContextDeleteBulkAction, order=100)

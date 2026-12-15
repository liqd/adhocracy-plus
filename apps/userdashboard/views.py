from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.contenttypes.models import ContentType
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404
from django.shortcuts import render
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from django.views import generic
from guest_user.mixins import RegularUserRequiredMixin

from adhocracy4.actions.models import Action
from adhocracy4.comments.models import Comment
from adhocracy4.polls.models import Poll
from adhocracy4.projects.models import Project
from adhocracy4.rules import mixins as rules_mixins
from apps.documents.models import Chapter
from apps.documents.models import Paragraph
from apps.moderatorfeedback.models import ModeratorCommentFeedback
from apps.notifications.utils import get_notifications_for_filter
from apps.notifications.utils import normalize_notification_filter
from apps.organisations.models import Organisation
from apps.users.models import User


class UserDashboardBaseMixin(
    LoginRequiredMixin,
    RegularUserRequiredMixin,
    generic.base.ContextMixin,
    generic.base.TemplateResponseMixin,
    generic.base.View,
):
    """
    Adds followed projects and organisations as properties.

    To be used in the user dashboard views, as they all need this info.
    """

    model = User

    def get(self, request):
        response = self.render_to_response(self.get_context_data())
        return response

    @property
    def organisations(self):
        return Organisation.objects.filter(
            project__follow__creator=self.request.user, project__follow__enabled=True
        ).distinct()

    @property
    def projects(self):
        projects = Project.objects.filter(
            follow__creator=self.request.user, follow__enabled=True
        )
        return projects


# user views
class UserDashboardOverviewView(UserDashboardBaseMixin):
    template_name = "a4_candy_userdashboard/userdashboard_overview.html"
    menu_item = "overview"
    paginate_by = 6

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        # Translated strings
        context["dashboard_description"] = _(
            "All your important updates, all in one place — from reactions to your posts, to results from your saved searches, to the latest news from projects you follow. You can fine-tune what you get in Notification Settings in your account."
        )

        context["all_notifications_title"] = _("Notifications")

        # Interactions section
        context["interactions_title"] = _("Interactions")
        context["interactions_description"] = _(
            "See all the ways you've connected and engaged with other members of the platform."
        )
        context["interactions_empty"] = _(
            "You haven't interacted with anyone yet. Start exploring and connect with other members!"
        )

        # Projects section
        context["projects_title"] = _("Projects")
        context["projects_description"] = _(
            "Stay up to date with everything happening in the projects you follow — all the latest updates, right here."
        )
        context["projects_empty"] = _("No project updates yet")
        context["no_followed_projects"] = _(
            "You're not following any projects yet. Find projects that inspire you and click \"Follow\" on the project's header picture to see updates here."
        )

        # Moderation section
        context["moderation_title"] = _("Moderation & System")
        context["moderation_description"] = _(
            "Important notifications about content moderation, warnings, and system updates."
        )
        context["moderation_empty"] = _(
            "No moderation or system notifications at this time."
        )

        # Get 10 user notifications
        notifications = self.request.user.notifications.all().order_by("-created")[:5]

        context["all_notifications"] = notifications
        context["is_preview_list"] = True
        return context

    def _paginate_queryset(self, queryset, page_param):
        """Helper method to paginate querysets."""
        paginator = Paginator(queryset, self.paginate_by)
        page_number = self.request.GET.get(page_param, 1)
        page_obj = paginator.get_page(page_number)
        return page_obj

    @property
    def projects_carousel(self):
        (
            sorted_active_projects,
            sorted_future_projects,
            sorted_past_projects,
        ) = self.request.user.get_projects_follow_list()
        projects = (
            list(sorted_active_projects)
            + list(sorted_future_projects)
            + list(sorted_past_projects)
        )[:8]

        return projects


class UserDashboardNotificationsBaseView(UserDashboardBaseMixin):
    """Base view with all shared notification logic"""

    paginate_by = 10

    def _get_notifications_context(self, page_number=None, active_filter=None):
        """Shared context logic used by both full and partial views"""
        if active_filter is None:
            active_filter = self.request.GET.get("filter")
        active_filter = normalize_notification_filter(active_filter)

        if page_number in (None, ""):
            page_number = self.request.GET.get("page", 1)

        context = {
            "dashboard_description": _(
                "All your important updates, all in one place — from reactions to your posts, to results from your saved searches, to the latest news from projects you follow. You can fine-tune what you get in Notification Settings in your account."
            ),
            "active_filter": active_filter,
            "active_filter_label": {
                "all": _("All"),
                "interactions": _("Interactions"),
                "projects": _("Projects"),
            }[active_filter],
            "notification_filters": [
                {"id": "all", "label": _("All")},
                {"id": "interactions", "label": _("Interactions")},
                {"id": "projects", "label": _("Projects")},
            ],
            "pagination_params": {"filter": active_filter},
            "section_id": "notifications",
            "param_name": "page",
            "is_preview_list": False,
        }

        notifications = self.request.user.notifications.all().order_by("-created")
        filtered_notifications = get_notifications_for_filter(
            notifications, active_filter
        )

        context["unread_count"] = filtered_notifications.filter(read=False).count()
        context["total_count"] = filtered_notifications.count()

        page_obj = self._paginate_queryset(
            filtered_notifications,
            page_number=page_number,
        )
        context["page_obj"] = page_obj
        context["notifications_list"] = page_obj.object_list
        context["page_number"] = page_obj.number
        context["pagination_required"] = page_obj.has_other_pages()
        context["empty_icon"] = "fa-comments"

        if active_filter == "interactions":
            context["empty_message"] = _(
                "You haven't interacted with anyone yet. Start exploring and connect with other members!"
            )
        elif active_filter == "projects":
            context["empty_message"] = _("No project updates yet")
        else:
            context["empty_message"] = _("You have no notifications.")

        return context

    def _paginate_queryset(self, queryset, page_number=None):
        """Helper method to paginate querysets."""
        paginator = Paginator(queryset, self.paginate_by)
        if page_number in (None, ""):
            page_number = self.request.GET.get("page", 1)
        return paginator.get_page(page_number)


class UserDashboardNotificationsView(UserDashboardNotificationsBaseView):
    """Main notifications page"""

    template_name = "a4_candy_userdashboard/userdashboard_notifications.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(self._get_notifications_context())
        return context


class UserDashboardNotificationsPartialView(UserDashboardNotificationsBaseView):
    """HTMX partial for notifications content"""

    template_name = "a4_candy_notifications/_notifications_partial.html"

    def get(self, request, *args, **kwargs):
        context = self._get_notifications_context()
        return render(request, self.template_name, context)


class UserDashboardActivitiesView(UserDashboardBaseMixin):
    template_name = "a4_candy_userdashboard/userdashboard_activities.html"
    menu_item = "overview"

    @property
    def actions(self):
        """Return comment/feedback actions that are  on content the user created.

        Do not return actions on comments for polls and documents to not spam
        initiators.
        """
        user = self.request.user
        comment_actions = (
            Action.objects.filter(
                obj_content_type=ContentType.objects.get_for_model(Comment),
                verb="add",
                target_creator=user,
            )
            .exclude(
                target_content_type__in=[
                    ContentType.objects.get_for_model(Poll),
                    ContentType.objects.get_for_model(Chapter),
                    ContentType.objects.get_for_model(Paragraph),
                ]
            )
            .exclude(
                actor=user,
            )
            .select_related("actor", "project")
            .prefetch_related("obj", "target__creator")
        )

        filtered_comment_actions = [
            action for action in comment_actions if not action.obj.is_blocked
        ]
        feedback_actions = (
            Action.objects.filter(
                obj_content_type=ContentType.objects.get_for_model(
                    ModeratorCommentFeedback
                ),
                obj_comment_creator=user,
            )
            .exclude(actor=user)
            .select_related("project")
            .prefetch_related("obj__comment__creator")
        )

        return sorted(
            filtered_comment_actions + list(feedback_actions),
            key=lambda action: action.timestamp,
            reverse=True,
        )


class UserDashboardFollowingView(UserDashboardBaseMixin):
    template_name = "a4_candy_userdashboard/userdashboard_following.html"
    menu_item = "overview"


# moderation views
class UserDashboardModerationView(
    UserDashboardBaseMixin, rules_mixins.PermissionRequiredMixin
):
    template_name = "a4_candy_userdashboard/userdashboard_moderation.html"
    permission_required = "a4_candy_userdashboard.view_moderation_dashboard"
    menu_item = "moderation"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["project_api_url"] = reverse("moderationprojects-list")
        return context


class UserDashboardModerationDetailView(
    UserDashboardBaseMixin, rules_mixins.PermissionRequiredMixin
):
    template_name = "a4_candy_userdashboard/userdashboard_moderation_detail.html"
    permission_required = "a4_candy_userdashboard.change_moderation_comment"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["moderation_items_api_url"] = reverse(
            "moderationitems-list", kwargs={"project_pk": self.project.pk}
        )
        context["back_url"] = reverse("userdashboard-moderation")
        return context

    def dispatch(self, request, *args, **kwargs):
        self.slug = kwargs.pop("slug")
        return super().dispatch(request, *args, **kwargs)

    @property
    def project(self):
        return get_object_or_404(Project, slug=self.slug)

    @property
    def project_url(self):
        return self.project.get_absolute_url()

    def get_permission_object(self):
        return self.project

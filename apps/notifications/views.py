from urllib.parse import urlparse

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.mixins import UserPassesTestMixin
from django.http import HttpResponse
from django.http import HttpResponseBadRequest
from django.shortcuts import get_object_or_404
from django.shortcuts import redirect
from django.shortcuts import render
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext
from django.utils.translation import ngettext
from django.views.generic import UpdateView
from django.views.generic import View
from guest_user.functions import is_guest_user
from guest_user.mixins import RegularUserRequiredMixin

from adhocracy4.projects.models import Project
from apps.userdashboard.views import UserDashboardNotificationsBaseView

from .constants import NOTIFICATION_SECTIONS
from .forms import NotificationSettingsForm
from .models import Notification
from .models import NotificationSettings
from .tasks import send_recently_completed_project_notifications
from .tasks import send_recently_started_project_notifications
from .tasks import send_upcoming_event_notifications
from .utils import get_notifications_by_section


def is_safe_url(url):
    parsed = urlparse(url)
    return not parsed.netloc or parsed.netloc in settings.ALLOWED_HOSTS


class NotificationSettingsView(
    LoginRequiredMixin, RegularUserRequiredMixin, UpdateView
):
    model = NotificationSettings
    form_class = NotificationSettingsForm
    template_name = "a4_candy_notifications/settings.html"

    def get_object(self):
        """Get or create notification settings for the current user."""
        return NotificationSettings.get_for_user(self.request.user)

    def get_success_url(self):
        return reverse("account_notification_settings")


class TriggerAllNotificationTasksView(LoginRequiredMixin, UserPassesTestMixin, View):
    """View to trigger all notification tasks (staff only)."""

    raise_exception = True

    def test_func(self):
        return self.request.user.is_staff

    def post(self, request):
        raw_slug = request.POST.get("project_slug", "").strip()
        project = Project.objects.filter(slug=raw_slug).first() if raw_slug else None
        if raw_slug and project is None:
            messages.error(request, f"No project found for slug {raw_slug!r}.")
            return redirect("account_notification_settings")

        project_id = project.pk if project else None

        # Run all tasks, optionally scoped to a single project
        send_recently_started_project_notifications.delay(project_id=project_id)
        send_recently_completed_project_notifications.delay(project_id=project_id)
        send_upcoming_event_notifications.delay(project_id=project_id)

        message = "All notification tasks have been queued"
        if project:
            message += f" for {project.name}"
        messages.success(request, message)
        return redirect("account_notification_settings")


class MarkAllNotificationsAsReadView(UserDashboardNotificationsBaseView):
    """Mark all notifications as read with HTMX support"""

    def post(self, request, *args, **kwargs):
        section = request.POST.get("section", "")
        notifications = Notification.objects.filter(recipient=request.user, read=False)

        if section:
            notifications = get_notifications_by_section(notifications, section)
            notifications.update(read=True, read_at=timezone.now())

        if request.headers.get("HX-Request"):
            context = self._get_notifications_context()
            response = render(
                request, "a4_candy_notifications/_notifications_partial.html", context
            )
            response["HX-Trigger"] = "updateNotificationCount"
            return response
        else:
            return redirect("userdashboard-notifications")


class MarkNotificationAsReadView(LoginRequiredMixin, View):
    def get(self, request, *args, **kwargs):
        notification = get_object_or_404(
            Notification, id=kwargs["pk"], recipient=request.user
        )
        notification.mark_as_read()

        redirect_to = request.GET.get("redirect_to")
        if redirect_to and is_safe_url(redirect_to):
            return redirect(redirect_to)

        messages.success(request, "Notification marked as read")
        return redirect(request.META.get("HTTP_REFERER", "home"))


class NotificationDeleteMixin:
    """Shared response handling for notification deletion endpoints."""

    http_method_names = ["post"]

    def _page_numbers(self, request):
        return {
            "interactions_page": request.POST.get("interactions_page"),
            "projects_page": request.POST.get("projects_page"),
        }

    def _render_notifications_response(self, request, alert_message, undo_url=None):
        context = self._get_notifications_context(self._page_numbers(request))
        total_count = (
            context["interactions_total_count"] + context["projects_total_count"]
        )
        context["alert_message"] = alert_message
        context["alert_undo_url"] = undo_url
        context["alert_empty_message"] = (
            gettext("You have no notifications.") if total_count == 0 else None
        )
        response = render(
            request,
            "a4_candy_notifications/_notifications_response.html",
            context,
        )
        response["HX-Trigger"] = "updateNotificationCount"
        return response


class DeleteNotificationView(
    NotificationDeleteMixin, UserDashboardNotificationsBaseView
):
    """Soft-delete a single notification belonging to the current user."""

    def post(self, request, *args, **kwargs):
        notification = get_object_or_404(
            Notification.objects.for_user(request.user), id=kwargs["pk"]
        )
        notification.soft_delete()

        message = gettext("Notification deleted")
        if request.headers.get("HX-Request"):
            return self._render_notifications_response(
                request,
                message,
                undo_url=reverse("undo_delete_notification", args=[notification.pk]),
            )

        messages.success(request, message)
        return redirect("userdashboard-notifications")


class UndoDeleteNotificationView(
    NotificationDeleteMixin, UserDashboardNotificationsBaseView
):
    """Restore a notification the current user has just deleted."""

    def post(self, request, *args, **kwargs):
        notification = get_object_or_404(
            Notification.all_objects,
            id=kwargs["pk"],
            recipient=request.user,
            deleted_at__isnull=False,
        )
        notification.restore()

        message = gettext("Notification restored")
        if request.headers.get("HX-Request"):
            return self._render_notifications_response(request, message)

        messages.success(request, message)
        return redirect("userdashboard-notifications")


class DeleteAllNotificationsView(
    NotificationDeleteMixin, UserDashboardNotificationsBaseView
):
    """Soft-delete all notifications in one page section."""

    def post(self, request, *args, **kwargs):
        section = request.POST.get("section", "")
        if section not in NOTIFICATION_SECTIONS:
            return HttpResponseBadRequest("Invalid notification section")

        notifications = get_notifications_by_section(
            Notification.objects.for_user(request.user), section
        )
        count = notifications.count()
        notifications.update(deleted_at=timezone.now())

        message = ngettext(
            "%(count)s notification deleted",
            "%(count)s notifications deleted",
            count,
        ) % {"count": count}

        if request.headers.get("HX-Request"):
            return self._render_notifications_response(request, message)

        messages.success(request, message)
        return redirect("userdashboard-notifications")


class NotificationCountPartialView(UserDashboardNotificationsBaseView):
    """HTMX partial for just the notification badge"""

    def dispatch(self, request, *args, **kwargs):
        if request.headers.get("HX-Request"):
            user = request.user
            if not user.is_authenticated or is_guest_user(user):
                return HttpResponse(status=204)
        return super().dispatch(request, *args, **kwargs)

    def get(self, request, *args, **kwargs):
        unread_count = 0
        if request.user.is_authenticated:
            unread_count = Notification.objects.unread_count_for_user(request.user)

        return render(
            request,
            "a4_candy_notifications/_notifications_button_partial.html",
            {"user": request.user, "unread_count": unread_count},
        )

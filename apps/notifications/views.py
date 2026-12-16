import uuid
from urllib.parse import urlparse

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.mixins import UserPassesTestMixin
from django.http import Http404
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

from .constants import NOTIFICATION_FILTERS
from .forms import NotificationSettingsForm
from .models import Notification
from .models import NotificationSettings
from .tasks import send_recently_completed_project_notifications
from .tasks import send_recently_started_project_notifications
from .tasks import send_upcoming_event_notifications
from .utils import get_notifications_for_filter
from .utils import normalize_notification_filter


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
        active_filter = normalize_notification_filter(request.POST.get("filter"))
        notifications = get_notifications_for_filter(
            Notification.objects.for_user(request.user).filter(read=False),
            active_filter,
        )
        notifications.update(read=True, read_at=timezone.now())

        if request.headers.get("HX-Request"):
            context = self._get_notifications_context(
                page_number=request.POST.get("page"),
                active_filter=active_filter,
            )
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

    def _request_state(self, request):
        return {
            "page": request.POST.get("page"),
            "filter": normalize_notification_filter(request.POST.get("filter")),
        }

    def _notification_context(self, state):
        context = self._get_notifications_context(
            page_number=state.get("page"),
            active_filter=state.get("filter"),
        )
        context["alert_empty_message"] = (
            context["empty_message"] if context["total_count"] == 0 else None
        )
        return context

    def _render_full_response(
        self,
        request,
        alert_message=None,
        alert_undo_url=None,
        alert_id=None,
        announcement=None,
        retarget_container=False,
    ):
        context = self._notification_context(self._request_state(request))
        context.update(
            {
                "alert_message": alert_message,
                "alert_undo_url": alert_undo_url,
                "alert_id": alert_id,
                "announcement": announcement,
            }
        )
        response = render(
            request,
            "a4_candy_notifications/_notifications_response.html",
            context,
        )
        response["HX-Trigger"] = "updateNotificationCount"
        if retarget_container:
            response["HX-Retarget"] = "#notifications-container"
            response["HX-Reswap"] = "innerHTML"
        return response

    def _render_single_delete_response(self, request, notification, message):
        state = self._request_state(request)
        context = self._notification_context(state)
        alert_context = {
            "alert_message": message,
            "alert_undo_url": reverse(
                "undo_delete_notification", args=[notification.pk]
            ),
            "alert_id": f"notification-alert-{notification.pk}",
            "announcement": None,
        }

        requested_page = state.get("page")
        requested_page_number = (
            int(requested_page) if str(requested_page or "").isdigit() else 1
        )
        if context["page_obj"].number != requested_page_number:
            return self._render_full_response(
                request,
                retarget_container=True,
                **alert_context,
            )

        context.update(alert_context)
        response = render(
            request,
            "a4_candy_notifications/_notification_delete_response.html",
            context,
        )
        response["HX-Trigger"] = "updateNotificationCount"
        return response

    def _render_undo_response(self, request, notification, message):
        state = self._request_state(request)
        context = self._notification_context(state)
        page_obj = context["page_obj"]
        if not any(item.pk == notification.pk for item in page_obj.object_list):
            return self._render_full_response(
                request,
                announcement=message,
                retarget_container=True,
            )

        context.update(
            {
                "notification": notification,
                "announcement": message,
            }
        )
        response = render(
            request,
            "a4_candy_notifications/_notification_undo_response.html",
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
            return self._render_single_delete_response(request, notification, message)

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
            return self._render_undo_response(request, notification, message)

        messages.success(request, message)
        return redirect("userdashboard-notifications")


class DeleteAllNotificationsView(
    NotificationDeleteMixin, UserDashboardNotificationsBaseView
):
    """Soft-delete all notifications matching the active filter."""

    def post(self, request, *args, **kwargs):
        filter_name = request.POST.get("filter", "")
        if filter_name not in NOTIFICATION_FILTERS:
            return HttpResponseBadRequest("Invalid notification filter")

        notifications = get_notifications_for_filter(
            Notification.objects.for_user(request.user), filter_name
        )
        count = notifications.count()
        batch_id = uuid.uuid4() if count else None
        if batch_id:
            notifications.update(
                deleted_at=timezone.now(),
                deletion_batch=batch_id,
            )

        message = ngettext(
            "%(count)s notification deleted",
            "%(count)s notifications deleted",
            count,
        ) % {"count": count}

        if request.headers.get("HX-Request"):
            alert_undo_url = (
                reverse("undo_delete_all_notifications", args=[batch_id])
                if batch_id
                else None
            )
            return self._render_full_response(
                request,
                alert_message=message,
                alert_undo_url=alert_undo_url,
            )

        messages.success(request, message)
        return redirect("userdashboard-notifications")


class UndoDeleteAllNotificationsView(
    NotificationDeleteMixin, UserDashboardNotificationsBaseView
):
    """Restore notifications removed by a single delete-all action."""

    def post(self, request, *args, **kwargs):
        batch_id = kwargs["batch_id"]
        notification = Notification.all_objects.filter(
            recipient=request.user,
            deletion_batch=batch_id,
            deleted_at__isnull=False,
        ).first()
        if notification is None:
            raise Http404
        notifications = Notification.all_objects.filter(
            recipient=request.user,
            deletion_batch=batch_id,
            deleted_at__isnull=False,
        )
        count = notifications.count()
        notifications.update(deleted_at=None, deletion_batch=None)

        message = ngettext(
            "%(count)s notification restored",
            "%(count)s notifications restored",
            count,
        ) % {"count": count}

        if request.headers.get("HX-Request"):
            return self._render_full_response(
                request,
                alert_message=message,
                retarget_container=True,
            )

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

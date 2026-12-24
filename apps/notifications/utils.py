from django.db.models import Q
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from .constants import NOTIFICATION_FILTERS
from .constants import NOTIFICATION_SECTIONS


def format_event_date(event_date):
    """
    Format event date as DD.MM.YYYY
    """
    if not event_date:
        return _("soon")

    # Convert to local timezone if it has time
    if event_date.time() != timezone.datetime.min.time():
        event_date = timezone.localtime(event_date)

    # Always return DD.MM.YYYY
    return event_date.strftime("%d.%m.%Y")


def get_notification_section(notification):
    """Return the notification section a notification belongs to."""
    for section, notification_types in NOTIFICATION_SECTIONS.items():
        if notification.notification_type in notification_types:
            return section
    return None


def get_notifications_by_section(notifications, section):
    """
    Filter notifications by section

    Args:
        notifications: Notification queryset
        section: Section name from NOTIFICATION_SECTIONS

    Returns:
        Filtered notification queryset
    """
    if section not in NOTIFICATION_SECTIONS:
        return notifications.none()

    section_types = NOTIFICATION_SECTIONS[section]
    q_objects = Q()
    for notification_type in section_types:
        q_objects |= Q(notification_type=notification_type)

    return notifications.filter(q_objects)


def normalize_notification_filter(filter_name):
    """Return a valid notification filter, defaulting to all."""
    if filter_name in NOTIFICATION_FILTERS:
        return filter_name
    return "all"


def get_notifications_for_filter(notifications, filter_name):
    """Filter notifications by the active all/interactions/projects filter."""
    filter_name = normalize_notification_filter(filter_name)
    if filter_name == "all":
        notification_types = [
            notification_type
            for section_types in NOTIFICATION_SECTIONS.values()
            for notification_type in section_types
        ]
        return notifications.filter(notification_type__in=notification_types)
    return get_notifications_by_section(notifications, filter_name)

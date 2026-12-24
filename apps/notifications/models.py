from django.contrib.auth import get_user_model
from django.core.serializers.json import DjangoJSONEncoder
from django.db import models
from django.utils import timezone
from django.utils.functional import Promise
from django.utils.translation import gettext_lazy as _

from .managers import NotificationManager


class LazyEncoder(DjangoJSONEncoder):
    """Custom JSON encoder that handles Django's lazy translation objects"""

    def default(self, obj):
        if isinstance(obj, Promise):  # This catches __proxy__ objects
            return str(obj)  # Convert to string
        return super().default(obj)


User = get_user_model()


class NotificationType(models.TextChoices):
    # Project notifications
    PHASE_STARTED = "phase_started", _("Phase Started")
    PHASE_ENDED = "phase_ended", _("Phase Ended")
    PROJECT_STARTED = "project_started", _("Project Started")
    PROJECT_COMPLETED = "project_completed", _("Project Completed")
    PROJECT_CREATED = "project_created", _("Project Created")
    PROJECT_DELETED = "project_deleted", _("Project Deleted")
    ORGANISATION_NEW_PROJECT = "organisation_new_project", _(
        "New Project from Organisation"
    )

    USER_CONTENT_CREATED = "user_content_created", _("User Content created")
    EVENT_ADDED = "event_added", _("Event Added")
    EVENT_SOON = "event_soon", _("Event Starting Soon")
    EVENT_UPDATE = "event_update", _("Event Update")
    EVENT_CANCELLED = "event_cancelled", _("Event Cancelled")

    # User interactions
    PROJECT_MODERATION_INVITATION = "project_moderation_invitation", _(
        "Project Moderation Invitation"
    )
    PROJECT_INVITATION = "project_invitation", _("Project Invitation")
    COMMENT_REPLY = "comment_reply", _("Comment Reply")
    COMMENT_ON_POST = "comment_on_post", _("Comment on Post")

    # Moderation actions
    MODERATOR_HIGHLIGHT = "moderator_highlight", _("Moderator Highlight")
    MODERATOR_COMMENT_FEEDBACK = "moderator_comment_feedback", _(
        "Moderator Comment Feedback"
    )
    MODERATOR_BLOCKED_COMMENT = "moderator_blocked_comment", _(
        "Moderator Blocked Comment"
    )
    MODERATOR_IDEA_FEEDBACK = "moderator_idea_feedback", _("Moderator Idea Feedback")

    # System
    SYSTEM = "system", _("System Notification")


class NotificationChannel:
    EMAIL = "email"
    IN_APP = "in_app"


class NotificationCategory:
    PROJECT_UPDATES = "project_updates"
    PROJECT_EVENTS = "project_events"
    USER_ENGAGEMENT = "user_engagement"
    MESSAGES = "messages"
    INVITATIONS = "invitations"
    MODERATION = "moderation"
    WARNINGS = "warnings"


NOTIFICATION_TYPE_MAPPING = {
    # Project notifications
    NotificationType.PROJECT_CREATED: NotificationCategory.PROJECT_UPDATES,
    NotificationType.PROJECT_DELETED: NotificationCategory.PROJECT_UPDATES,
    NotificationType.PROJECT_STARTED: NotificationCategory.PROJECT_UPDATES,
    NotificationType.PROJECT_COMPLETED: NotificationCategory.PROJECT_UPDATES,
    NotificationType.ORGANISATION_NEW_PROJECT: NotificationCategory.PROJECT_UPDATES,
    # Project events
    NotificationType.EVENT_ADDED: NotificationCategory.PROJECT_EVENTS,
    NotificationType.EVENT_SOON: NotificationCategory.PROJECT_EVENTS,
    NotificationType.EVENT_UPDATE: NotificationCategory.PROJECT_EVENTS,
    NotificationType.EVENT_CANCELLED: NotificationCategory.PROJECT_EVENTS,
    # User interactions
    NotificationType.COMMENT_REPLY: NotificationCategory.USER_ENGAGEMENT,
    NotificationType.COMMENT_ON_POST: NotificationCategory.USER_ENGAGEMENT,
    NotificationType.USER_CONTENT_CREATED: NotificationCategory.USER_ENGAGEMENT,
    # Messages & Invitations
    NotificationType.PROJECT_MODERATION_INVITATION: NotificationCategory.INVITATIONS,
    NotificationType.PROJECT_INVITATION: NotificationCategory.INVITATIONS,
    # Moderation
    NotificationType.MODERATOR_HIGHLIGHT: NotificationCategory.MODERATION,
    NotificationType.MODERATOR_COMMENT_FEEDBACK: NotificationCategory.MODERATION,
    NotificationType.MODERATOR_BLOCKED_COMMENT: NotificationCategory.MODERATION,
    NotificationType.MODERATOR_IDEA_FEEDBACK: NotificationCategory.MODERATION,
}

# Field mapping
CATEGORY_TO_FIELDS = {
    NotificationCategory.PROJECT_UPDATES: (
        "email_project_updates",
        "notify_project_updates",
    ),
    NotificationCategory.PROJECT_EVENTS: (
        "email_project_events",
        "notify_project_events",
    ),
    NotificationCategory.USER_ENGAGEMENT: (
        "email_user_engagement",
        "notify_user_engagement",
    ),
    NotificationCategory.MESSAGES: ("email_messages", "notify_messages"),
    NotificationCategory.INVITATIONS: ("email_invitations", "notify_invitations"),
    NotificationCategory.MODERATION: ("email_moderation", "notify_moderation"),
    NotificationCategory.WARNINGS: ("email_warnings", "notify_warnings"),
    "system": (None, None),  # Always deliver system notifications
}


class NotificationSettings(models.Model):

    @classmethod
    def get_for_user(cls, user):
        """Safe method to get notification settings for a user"""
        try:
            return user.notification_settings
        except cls.DoesNotExist:
            # Create if missing (safety net)
            return cls.objects.create(user=user)

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="notification_settings",
    )

    # Initiator-only e-mails
    email_initiator_publish_results = models.BooleanField(
        default=True,
        verbose_name=_("Email reminder to publish project results"),
    )

    # Project related - Project updates
    email_project_updates = models.BooleanField(
        default=True, verbose_name=_("Email project updates")
    )
    notify_project_updates = models.BooleanField(
        default=True, verbose_name=_("In-app project updates")
    )

    # Project related - Project events
    email_project_events = models.BooleanField(
        default=True, verbose_name=_("Email project events")
    )
    notify_project_events = models.BooleanField(
        default=True, verbose_name=_("In-app project events")
    )

    # User interactions
    email_user_engagement = models.BooleanField(
        default=True, verbose_name=_("Email user interactions")
    )
    notify_user_engagement = models.BooleanField(
        default=True, verbose_name=_("In-app user interactions")
    )

    email_messages = models.BooleanField(default=True, verbose_name=_("Email messages"))
    notify_messages = models.BooleanField(
        default=True, verbose_name=_("In-app messages")
    )

    email_invitations = models.BooleanField(
        default=True, verbose_name=_("Email invitations")
    )
    notify_invitations = models.BooleanField(
        default=True, verbose_name=_("In-app invitations")
    )

    email_moderation = models.BooleanField(
        default=True, verbose_name=_("Email moderation actions")
    )
    notify_moderation = models.BooleanField(
        default=True, verbose_name=_("In-app moderation actions")
    )

    email_warnings = models.BooleanField(default=True, verbose_name=_("Email warnings"))
    notify_warnings = models.BooleanField(
        default=True, verbose_name=_("In-app warnings")
    )

    # Tracking settings (in-app notifications)
    track_project_updates = models.BooleanField(default=True)
    track_project_events = models.BooleanField(default=True)
    track_user_engagement = models.BooleanField(default=True)

    class Meta:
        verbose_name = _("Notification Settings")
        verbose_name_plural = _("Notification Settings")

    def __str__(self):
        enabled_emails = []
        enabled_notifications = []

        # Check email preferences
        for field in self.get_email_fields():
            if getattr(self, field, False):
                enabled_emails.append(field.replace("email_", ""))

        # Check notification preferences
        for field in self.get_notification_fields():
            if getattr(self, field, False):
                enabled_notifications.append(field.replace("notify_", ""))

        email_status = (
            f"emails:[{', '.join(enabled_emails)}]"
            if enabled_emails
            else "emails:[none]"
        )
        notify_status = (
            f"notifs:[{', '.join(enabled_notifications)}]"
            if enabled_notifications
            else "notifs:[none]"
        )

        return f"NotificationSettings(user={self.user.username}, {email_status}, {notify_status})"

    def get_email_fields(self):
        """Return all email preference fields"""
        return [
            "email_initiator_publish_results",
            "email_project_updates",
            "email_project_events",
            "email_user_engagement",
        ]

    def get_notification_fields(self):
        """Return all notification toggle fields"""
        return [
            "notify_project_updates",
            "notify_project_events",
            "notify_user_engagement",
        ]

    def update_settings(self, **kwargs):
        """Update settings with validation"""
        for field in self.get_email_fields() + self.get_notification_fields():
            if field in kwargs:
                setattr(self, field, kwargs[field])
        self.save()

    def should_receive_notification(self, notification_type, channel):
        category = NOTIFICATION_TYPE_MAPPING.get(notification_type)
        if not category:
            return False

        if category == "system":
            return True

        email_field, notify_field = CATEGORY_TO_FIELDS.get(category, (None, None))
        field = email_field if channel == NotificationChannel.EMAIL else notify_field
        result = getattr(self, field, False) if field else False

        return result


class Notification(models.Model):
    objects = NotificationManager()
    all_objects = models.Manager()

    message_template = models.CharField(max_length=255, default="")
    context = models.JSONField(default=dict, encoder=LazyEncoder)
    recipient = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="notifications"
    )

    notification_type = models.CharField(
        max_length=30,
        choices=NotificationType.choices,
        verbose_name=_("Notification Type"),
    )
    project = models.ForeignKey(
        "a4projects.Project",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="+",
        verbose_name=_("Project"),
    )
    read = models.BooleanField(default=False)
    read_at = models.DateTimeField(null=True, blank=True)
    created = models.DateTimeField(auto_now_add=True)
    deleted_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        verbose_name=_("Deleted at"),
    )
    deletion_batch = models.UUIDField(
        null=True,
        blank=True,
        db_index=True,
        editable=False,
        verbose_name=_("Deletion batch"),
    )

    # Optional links
    target_url = models.URLField(null=True, blank=True, verbose_name=_("Target URL"))

    class Meta:
        ordering = ["-created"]
        verbose_name = _("Notification")
        verbose_name_plural = _("Notifications")

    def __str__(self):
        return f"{self.notification_type} notification for {self.recipient}"

    def mark_as_read(self):
        """Mark notification as read"""
        if not self.read:
            self.read = True
            self.read_at = timezone.now()
            self.save()

    def soft_delete(self):
        """Hide the notification for its recipient without removing the row."""
        self.deleted_at = timezone.now()
        self.save(update_fields=["deleted_at"])

    def restore(self):
        """Restore a previously soft-deleted notification."""
        self.deleted_at = None
        self.deletion_batch = None
        self.save(update_fields=["deleted_at", "deletion_batch"])

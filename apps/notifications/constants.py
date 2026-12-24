from .models import NotificationType

NOTIFICATION_SECTIONS = {
    "projects": [
        NotificationType.PROJECT_STARTED,
        NotificationType.PROJECT_COMPLETED,
        NotificationType.PROJECT_CREATED,
        NotificationType.PROJECT_DELETED,
        NotificationType.ORGANISATION_NEW_PROJECT,
        NotificationType.EVENT_ADDED,
        NotificationType.EVENT_SOON,
        NotificationType.EVENT_UPDATE,
        NotificationType.EVENT_CANCELLED,
        NotificationType.USER_CONTENT_CREATED,
    ],
    "interactions": [
        NotificationType.PROJECT_MODERATION_INVITATION,
        NotificationType.PROJECT_INVITATION,
        NotificationType.COMMENT_REPLY,
        NotificationType.COMMENT_ON_POST,
        NotificationType.MODERATOR_COMMENT_FEEDBACK,
        NotificationType.MODERATOR_HIGHLIGHT,
        NotificationType.MODERATOR_IDEA_FEEDBACK,
        NotificationType.MODERATOR_BLOCKED_COMMENT,
    ],
}

NOTIFICATION_FILTERS = ("all", "interactions", "projects")

NOTIFICATION_TYPE_ICONS = {
    # Project updates
    NotificationType.PROJECT_STARTED: "fas fa-folder",
    NotificationType.PHASE_STARTED: "fas fa-folder",
    NotificationType.PROJECT_COMPLETED: "fas fa-folder",
    NotificationType.PHASE_ENDED: "fas fa-folder",
    NotificationType.PROJECT_CREATED: "fas fa-folder",
    NotificationType.PROJECT_DELETED: "fas fa-folder",
    NotificationType.ORGANISATION_NEW_PROJECT: "fas fa-folder",
    NotificationType.USER_CONTENT_CREATED: "fas fa-lightbulb",
    # Project events
    NotificationType.EVENT_ADDED: "fas fa-folder",
    NotificationType.EVENT_SOON: "fas fa-folder",
    NotificationType.EVENT_UPDATE: "fas fa-folder",
    NotificationType.EVENT_CANCELLED: "fas fa-folder",
    # User interactions and invitations
    NotificationType.PROJECT_MODERATION_INVITATION: "fas fa-folder",
    NotificationType.PROJECT_INVITATION: "fas fa-folder",
    NotificationType.COMMENT_REPLY: "far fa-comment",
    NotificationType.COMMENT_ON_POST: "far fa-comment",
    # Moderation actions
    NotificationType.MODERATOR_HIGHLIGHT: "far fa-comment",
    NotificationType.MODERATOR_COMMENT_FEEDBACK: "far fa-comment",
    NotificationType.MODERATOR_BLOCKED_COMMENT: "fas fa-ban",
    NotificationType.MODERATOR_IDEA_FEEDBACK: "fas fa-lightbulb",
    # System
    NotificationType.SYSTEM: "fas fa-bell",
}

DEFAULT_NOTIFICATION_ICON = "fas fa-bell"

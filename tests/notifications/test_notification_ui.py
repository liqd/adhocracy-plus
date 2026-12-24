import re

import pytest
from django.urls import reverse

from apps.notifications.constants import DEFAULT_NOTIFICATION_ICON
from apps.notifications.constants import NOTIFICATION_TYPE_ICONS
from apps.notifications.models import NotificationType


def _item_tag(html, pk):
    match = re.search(rf'<li\s+id="notification-{pk}"[^>]*>', html, re.S)
    assert match
    return match.group(0)


@pytest.mark.django_db
def test_notifications_heading_hides_counter_without_unread(
    client, user, notification_factory
):
    client.force_login(user)
    response = client.get(
        reverse("userdashboard-notifications-partial"),
        HTTP_HX_REQUEST="true",
    )

    assert response.status_code == 200
    html = response.content.decode()
    assert "Notifications (0 unread)" not in html
    assert "Notifications</h2>" in html


@pytest.mark.django_db
def test_notifications_heading_shows_unread_counter(client, user, notification_factory):
    client.force_login(user)
    notification_factory(recipient=user, read=False)

    response = client.get(
        reverse("userdashboard-notifications-partial"),
        HTTP_HX_REQUEST="true",
    )

    assert response.status_code == 200
    assert "Notifications (1 unread)</h2>" in response.content.decode()

    notification_factory(recipient=user, read=False)

    response = client.get(
        reverse("userdashboard-notifications-partial"),
        HTTP_HX_REQUEST="true",
    )

    assert "Notifications (2 unread)</h2>" in response.content.decode()


@pytest.mark.django_db
def test_overview_section_titles_link_to_their_pages(
    client, user, notification_factory
):
    client.force_login(user)
    notification_factory(recipient=user)

    response = client.get(reverse("userdashboard-overview"))

    assert response.status_code == 200
    html = response.content.decode()
    assert f'<a href="{reverse("userdashboard-following")}">Following</a>' in html
    assert (
        f'<a href="{reverse("userdashboard-notifications")}">Notifications</a>' in html
    )
    assert "View all" in html


@pytest.mark.django_db
def test_notifications_intro_links_to_settings(client, user):
    client.force_login(user)

    response = client.get(
        reverse("userdashboard-notifications-partial"),
        HTTP_HX_REQUEST="true",
    )

    assert response.status_code == 200
    html = response.content.decode()
    assert (
        f'<a href="{reverse("account_notification_settings")}">'
        "Notification Settings</a>" in html
    )


@pytest.mark.django_db
def test_notification_item_state_classes_and_action_buttons(
    client, user, notification_factory
):
    client.force_login(user)
    read_notification = notification_factory(
        recipient=user,
        read=True,
        notification_type=NotificationType.COMMENT_REPLY,
    )
    unread_notification = notification_factory(
        recipient=user,
        read=False,
        notification_type=NotificationType.PROJECT_STARTED,
    )

    response = client.get(
        reverse("userdashboard-notifications-partial"),
        HTTP_HX_REQUEST="true",
    )

    assert response.status_code == 200
    html = response.content.decode()
    assert "read-notification" in _item_tag(html, read_notification.pk)
    assert "read-notification" not in _item_tag(html, unread_notification.pk)
    assert "notification-message" in html
    assert 'class="far fa-comment"' in html
    assert 'class="fas fa-folder"' in html
    assert 'class="btn btn-sm notification-action-btn"' in html
    assert "notification-action-btn--danger" in html
    assert "btn--transparent" not in html
    assert "This cannot be undone" not in html


@pytest.mark.parametrize(
    "notification_type, expected_icon",
    [
        (NotificationType.MODERATOR_IDEA_FEEDBACK, "fas fa-lightbulb"),
        (NotificationType.USER_CONTENT_CREATED, "fas fa-lightbulb"),
        (NotificationType.COMMENT_REPLY, "far fa-comment"),
        (NotificationType.COMMENT_ON_POST, "far fa-comment"),
        (NotificationType.MODERATOR_COMMENT_FEEDBACK, "far fa-comment"),
        (NotificationType.MODERATOR_HIGHLIGHT, "far fa-comment"),
        (NotificationType.PROJECT_STARTED, "fas fa-folder"),
        (NotificationType.EVENT_ADDED, "fas fa-folder"),
        (NotificationType.MODERATOR_BLOCKED_COMMENT, "fas fa-ban"),
        (NotificationType.SYSTEM, "fas fa-bell"),
    ],
)
def test_notification_icon_mapping(notification_type, expected_icon):
    assert NOTIFICATION_TYPE_ICONS[notification_type] == expected_icon


def test_all_notification_types_have_an_icon():
    assert set(NOTIFICATION_TYPE_ICONS) == set(NotificationType.values)
    assert DEFAULT_NOTIFICATION_ICON

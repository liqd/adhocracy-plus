import pytest
from django.urls import reverse

from apps.notifications.models import Notification
from apps.notifications.models import NotificationType


def _notification_url(name, notification):
    return reverse(name, kwargs={"pk": notification.pk})


@pytest.mark.django_db
def test_delete_notification_soft_deletes_for_recipient(
    client, user, notification_factory
):
    client.force_login(user)
    notification = notification_factory(
        recipient=user,
        notification_type=NotificationType.COMMENT_REPLY,
        read=True,
    )

    response = client.post(
        _notification_url("delete_notification", notification),
        HTTP_HX_REQUEST="true",
    )

    assert response.status_code == 200
    notification.refresh_from_db()
    assert notification.deleted_at is not None
    assert not Notification.objects.filter(pk=notification.pk).exists()
    assert Notification.all_objects.filter(pk=notification.pk).exists()
    html = response.content.decode()
    assert "notifications-alert-container" in html
    assert 'hx-swap-oob="innerHTML:#notifications-alert-container"' in html
    assert 'class="alert alert--success"' in html
    assert "alert__content" in html
    assert "alert__close" in html
    assert "Undo" in html
    assert response["HX-Trigger"] == "updateNotificationCount"


@pytest.mark.django_db
def test_delete_notification_only_affects_own_notifications(
    client, user, user2, notification_factory
):
    client.force_login(user)
    notification = notification_factory(recipient=user2)

    response = client.post(
        _notification_url("delete_notification", notification),
        HTTP_HX_REQUEST="true",
    )

    assert response.status_code == 404
    notification.refresh_from_db()
    assert notification.deleted_at is None


@pytest.mark.django_db
def test_unread_notification_count_updates_after_delete(
    client, user, notification_factory
):
    client.force_login(user)
    notification = notification_factory(
        recipient=user,
        notification_type=NotificationType.COMMENT_REPLY,
        read=False,
    )

    response = client.post(
        _notification_url("delete_notification", notification),
        HTTP_HX_REQUEST="true",
    )

    assert response.status_code == 200
    assert response.context["interactions_unread_count"] == 0


@pytest.mark.django_db
def test_undo_restores_deleted_notification(client, user, notification_factory):
    client.force_login(user)
    notification = notification_factory(recipient=user)
    notification.soft_delete()

    response = client.post(
        _notification_url("undo_delete_notification", notification),
        HTTP_HX_REQUEST="true",
    )

    assert response.status_code == 200
    notification.refresh_from_db()
    assert notification.deleted_at is None
    assert Notification.objects.filter(pk=notification.pk).exists()
    assert "Notification restored" in response.content.decode()


@pytest.mark.django_db
def test_undo_rejects_other_users_notification(
    client, user, user2, notification_factory
):
    client.force_login(user)
    notification = notification_factory(recipient=user2)
    notification.soft_delete()

    response = client.post(
        _notification_url("undo_delete_notification", notification),
        HTTP_HX_REQUEST="true",
    )

    assert response.status_code == 404
    notification.refresh_from_db()
    assert notification.deleted_at is not None


@pytest.mark.django_db
def test_delete_all_deletes_only_selected_section(
    client, user, user2, notification_factory
):
    client.force_login(user)
    for _ in range(12):
        notification_factory(
            recipient=user,
            notification_type=NotificationType.COMMENT_REPLY,
        )
    project_notification = notification_factory(
        recipient=user,
        notification_type=NotificationType.PROJECT_STARTED,
    )
    other_user_notification = notification_factory(
        recipient=user2,
        notification_type=NotificationType.COMMENT_REPLY,
    )

    response = client.post(
        reverse("delete_all_notifications"),
        {"section": "interactions"},
        HTTP_HX_REQUEST="true",
    )

    assert response.status_code == 200
    assert not Notification.objects.filter(
        recipient=user, notification_type=NotificationType.COMMENT_REPLY
    ).exists()
    assert Notification.objects.filter(pk=project_notification.pk).exists()
    assert Notification.objects.filter(pk=other_user_notification.pk).exists()
    assert "12 notifications deleted" in response.content.decode()


@pytest.mark.django_db
def test_delete_all_rejects_invalid_section(client, user, notification_factory):
    client.force_login(user)
    notification_factory(recipient=user)

    response = client.post(
        reverse("delete_all_notifications"),
        {"section": "unknown"},
        HTTP_HX_REQUEST="true",
    )

    assert response.status_code == 400
    assert Notification.objects.filter(recipient=user).count() == 1


@pytest.mark.django_db
def test_delete_notification_non_htmx_redirects(client, user, notification_factory):
    client.force_login(user)
    notification = notification_factory(recipient=user)

    response = client.post(_notification_url("delete_notification", notification))

    assert response.status_code == 302
    assert response.url == reverse("userdashboard-notifications")


@pytest.mark.django_db
def test_delete_all_non_htmx_redirects(client, user, notification_factory):
    client.force_login(user)
    notification_factory(
        recipient=user,
        notification_type=NotificationType.COMMENT_REPLY,
    )

    response = client.post(
        reverse("delete_all_notifications"), {"section": "interactions"}
    )

    assert response.status_code == 302
    assert response.url == reverse("userdashboard-notifications")


@pytest.mark.django_db
def test_delete_requires_login(client, notification_factory):
    notification = notification_factory()

    response = client.post(_notification_url("delete_notification", notification))

    assert response.status_code == 302
    assert notification.deleted_at is None


@pytest.mark.django_db
def test_delete_last_item_clamps_to_previous_page(client, user, notification_factory):
    client.force_login(user)
    notifications = [
        notification_factory(
            recipient=user,
            notification_type=NotificationType.COMMENT_REPLY,
        )
        for _ in range(11)
    ]

    response = client.post(
        _notification_url("delete_notification", notifications[-1]),
        {
            "interactions_page": "2",
            "projects_page": "1",
        },
        HTTP_HX_REQUEST="true",
    )

    assert response.status_code == 200
    assert response.context["interactions_page"].number == 1


@pytest.mark.django_db
def test_notification_page_and_partial_render_delete_actions(
    client, user, notification_factory
):
    client.force_login(user)
    notification_factory(
        recipient=user,
        notification_type=NotificationType.COMMENT_REPLY,
    )

    page = client.get(reverse("userdashboard-notifications"))
    page_html = page.content.decode()
    assert page.status_code == 200
    assert "delete-all-notifications-modal" in page_html
    assert "notifications-alert-container" in page_html
    assert "notifications-toast-container" not in page_html

    partial = client.get(
        reverse("userdashboard-notifications-partial"),
        HTTP_HX_REQUEST="true",
    )
    html = partial.content.decode()
    assert partial.status_code == 200
    assert "notification-delete-btn" in html
    assert "Delete notification:" in html
    assert "Delete all" in html


@pytest.mark.django_db
def test_overview_preview_has_no_delete_actions(client, user, notification_factory):
    client.force_login(user)
    notification_factory(
        recipient=user,
        notification_type=NotificationType.COMMENT_REPLY,
    )

    response = client.get(reverse("userdashboard-overview"))

    assert response.status_code == 200
    assert "notification-delete-btn" not in response.content.decode()


@pytest.mark.django_db
def test_delete_notification_rejects_get(client, user, notification_factory):
    client.force_login(user)
    notification = notification_factory(recipient=user)

    response = client.get(_notification_url("delete_notification", notification))

    assert response.status_code == 405
    notification.refresh_from_db()
    assert notification.deleted_at is None


@pytest.mark.django_db
def test_mark_all_as_read_still_works(client, user, notification_factory):
    client.force_login(user)
    notification_factory(
        recipient=user,
        notification_type=NotificationType.COMMENT_REPLY,
        read=False,
    )
    notification_factory(
        recipient=user,
        notification_type=NotificationType.COMMENT_REPLY,
        read=False,
    )

    response = client.post(
        reverse("mark_all_notifications_as_read"),
        {"section": "interactions"},
        HTTP_HX_REQUEST="true",
    )

    assert response.status_code == 200
    assert (
        Notification.objects.filter(
            recipient=user,
            notification_type=NotificationType.COMMENT_REPLY,
            read=False,
        ).count()
        == 0
    )

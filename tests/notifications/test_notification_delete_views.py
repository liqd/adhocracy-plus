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
    assert "notifications-alert-container" not in html
    assert f'id="notification-alert-{notification.pk}"' in html
    assert 'class="alert alert--success notification-inline-alert"' in html
    assert "alert__content" in html
    assert "alert__close" in html
    assert 'hx-target="closest li"' in html
    assert 'hx-swap="outerHTML"' in html
    assert 'id="notifications-heading"' in html
    assert 'id="notification-actions-notifications"' in html
    assert 'id="notification-pagination-notifications"' in html
    assert 'name="filter" value="all"' in html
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
    assert response.context["unread_count"] == 0


@pytest.mark.django_db
def test_undo_restores_deleted_notification(client, user, notification_factory):
    client.force_login(user)
    notification = notification_factory(
        recipient=user,
        notification_type=NotificationType.COMMENT_REPLY,
    )
    notification.soft_delete()

    response = client.post(
        _notification_url("undo_delete_notification", notification),
        HTTP_HX_REQUEST="true",
    )

    assert response.status_code == 200
    notification.refresh_from_db()
    assert notification.deleted_at is None
    assert Notification.objects.filter(pk=notification.pk).exists()
    html = response.content.decode()
    assert "Notification restored" in html
    assert f'id="notification-{notification.pk}"' in html
    assert "notification-inline-alert" not in html
    assert 'id="notifications-heading"' in html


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
def test_delete_all_deletes_only_selected_filter(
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
        {"filter": "interactions"},
        HTTP_HX_REQUEST="true",
    )

    assert response.status_code == 200
    assert not Notification.objects.filter(
        recipient=user, notification_type=NotificationType.COMMENT_REPLY
    ).exists()
    assert Notification.objects.filter(pk=project_notification.pk).exists()
    assert Notification.objects.filter(pk=other_user_notification.pk).exists()
    html = response.content.decode()
    assert "12 notifications deleted" in html
    assert "notification-inline-alert" in html
    assert response.context["active_filter"] == "interactions"


@pytest.mark.django_db
def test_delete_all_filter_all_deletes_both_types(client, user, notification_factory):
    client.force_login(user)
    notification_factory(
        recipient=user,
        notification_type=NotificationType.COMMENT_REPLY,
    )
    notification_factory(
        recipient=user,
        notification_type=NotificationType.PROJECT_STARTED,
    )

    response = client.post(
        reverse("delete_all_notifications"),
        {"filter": "all"},
        HTTP_HX_REQUEST="true",
    )

    assert response.status_code == 200
    assert not Notification.objects.filter(recipient=user).exists()
    assert "2 notifications deleted" in response.content.decode()


@pytest.mark.django_db
def test_delete_all_rejects_invalid_filter(client, user, notification_factory):
    client.force_login(user)
    notification_factory(recipient=user)

    response = client.post(
        reverse("delete_all_notifications"),
        {"filter": "unknown"},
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
        reverse("delete_all_notifications"), {"filter": "interactions"}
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
            "page": "2",
            "filter": "interactions",
        },
        HTTP_HX_REQUEST="true",
    )

    assert response.status_code == 200
    assert response.context["page_obj"].number == 1
    assert response["HX-Retarget"] == "#notifications-container"
    assert response["HX-Reswap"] == "innerHTML"
    html = response.content.decode()
    assert "notification-inline-alert" in html
    assert "filter=interactions" in html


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
    assert "notifications-alert-container" not in page_html
    assert "notifications-live-region" in page_html
    assert "notifications-toast-container" not in page_html
    assert "filter=all" in page_html

    partial = client.get(
        reverse("userdashboard-notifications-partial"),
        HTTP_HX_REQUEST="true",
    )
    html = partial.content.decode()
    assert partial.status_code == 200
    assert 'id="notifications"' in html
    assert 'id="notification-actions-notifications"' in html
    assert "notification-delete-btn" in html
    assert "Delete notification:" in html
    assert "Delete all" in html
    assert "Filter notifications" in html
    assert "?filter=all" in html
    assert "?filter=interactions" in html
    assert "?filter=projects" in html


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
        {"filter": "interactions"},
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


@pytest.mark.django_db
def test_mark_all_as_read_respects_filter(client, user, notification_factory):
    client.force_login(user)
    interaction = notification_factory(
        recipient=user,
        notification_type=NotificationType.COMMENT_REPLY,
        read=False,
    )
    project = notification_factory(
        recipient=user,
        notification_type=NotificationType.PROJECT_STARTED,
        read=False,
    )

    response = client.post(
        reverse("mark_all_notifications_as_read"),
        {"filter": "interactions"},
        HTTP_HX_REQUEST="true",
    )

    assert response.status_code == 200
    interaction.refresh_from_db()
    project.refresh_from_db()
    assert interaction.read is True
    assert project.read is False


@pytest.mark.django_db
@pytest.mark.parametrize(
    "filter_name, expected_type, hidden_type",
    [
        ("all", NotificationType.COMMENT_REPLY, None),
        (
            "interactions",
            NotificationType.COMMENT_REPLY,
            NotificationType.PROJECT_STARTED,
        ),
        ("projects", NotificationType.PROJECT_STARTED, NotificationType.COMMENT_REPLY),
        ("unknown", NotificationType.PROJECT_STARTED, None),
    ],
)
def test_notifications_filter_and_combined_list(
    client,
    user,
    notification_factory,
    filter_name,
    expected_type,
    hidden_type,
):
    client.force_login(user)
    interaction = notification_factory(
        recipient=user,
        notification_type=NotificationType.COMMENT_REPLY,
    )
    project = notification_factory(
        recipient=user,
        notification_type=NotificationType.PROJECT_STARTED,
    )
    response = client.get(
        reverse("userdashboard-notifications-partial"),
        {"filter": filter_name},
        HTTP_HX_REQUEST="true",
    )
    assert response.status_code == 200
    html = response.content.decode()
    assert 'id="notifications"' in html
    if expected_type == NotificationType.COMMENT_REPLY:
        assert f'id="notification-{interaction.pk}"' in html
        if hidden_type:
            assert f'id="notification-{project.pk}"' not in html
    else:
        assert f'id="notification-{project.pk}"' in html
        if hidden_type:
            assert f'id="notification-{interaction.pk}"' not in html
    if filter_name in ("all", "interactions", "projects"):
        assert response.context["active_filter"] == filter_name
    else:
        assert response.context["active_filter"] == "all"


@pytest.mark.django_db
def test_pagination_preserves_filter(client, user, notification_factory):
    client.force_login(user)
    for _ in range(11):
        notification_factory(
            recipient=user,
            notification_type=NotificationType.COMMENT_REPLY,
        )
    response = client.get(
        reverse("userdashboard-notifications-partial"),
        {"filter": "interactions", "page": "2"},
        HTTP_HX_REQUEST="true",
    )
    assert response.status_code == 200
    html = response.content.decode()
    assert response.context["page_obj"].number == 2
    assert "filter=interactions" in html
    assert "page=1" in html


@pytest.mark.django_db
def test_delete_all_returns_undo_link(client, user, notification_factory):
    client.force_login(user)
    for _ in range(2):
        notification_factory(
            recipient=user,
            notification_type=NotificationType.COMMENT_REPLY,
        )

    response = client.post(
        reverse("delete_all_notifications"),
        {"filter": "interactions", "page": "1"},
        HTTP_HX_REQUEST="true",
    )

    assert response.status_code == 200
    notification = Notification.all_objects.filter(recipient=user).first()
    assert notification is not None
    assert notification.deletion_batch is not None
    html = response.content.decode()
    assert "Undo" in html
    assert (
        reverse(
            "undo_delete_all_notifications",
            args=[notification.deletion_batch],
        )
        in html
    )


@pytest.mark.django_db
def test_undo_delete_all_restores_batch_and_preserves_filter(
    client, user, user2, notification_factory
):
    client.force_login(user)
    restored = [
        notification_factory(
            recipient=user,
            notification_type=NotificationType.COMMENT_REPLY,
        )
        for _ in range(2)
    ]
    project_notification = notification_factory(
        recipient=user,
        notification_type=NotificationType.PROJECT_STARTED,
    )
    other_user_notification = notification_factory(
        recipient=user2,
        notification_type=NotificationType.COMMENT_REPLY,
    )

    client.post(
        reverse("delete_all_notifications"),
        {"filter": "interactions", "page": "1"},
        HTTP_HX_REQUEST="true",
    )
    batch_id = Notification.all_objects.get(pk=restored[0].pk).deletion_batch

    response = client.post(
        reverse("undo_delete_all_notifications", args=[batch_id]),
        {"filter": "interactions", "page": "1"},
        HTTP_HX_REQUEST="true",
    )

    assert response.status_code == 200
    for notification in restored:
        notification.refresh_from_db()
        assert notification.deleted_at is None
        assert notification.deletion_batch is None
    assert Notification.objects.filter(pk=project_notification.pk).exists()
    assert Notification.objects.filter(pk=other_user_notification.pk).exists()
    assert response.context["active_filter"] == "interactions"
    assert response["HX-Retarget"] == "#notifications-container"
    assert response["HX-Reswap"] == "innerHTML"
    assert response["HX-Trigger"] == "updateNotificationCount"
    html = response.content.decode()
    assert "2 notifications restored" in html
    for notification in restored:
        assert f'id="notification-{notification.pk}"' in html


@pytest.mark.django_db
def test_undo_delete_all_rejects_other_user_and_replay(
    client, user, user2, notification_factory
):
    client.force_login(user)
    notification = notification_factory(
        recipient=user,
        notification_type=NotificationType.COMMENT_REPLY,
    )
    client.post(
        reverse("delete_all_notifications"),
        {"filter": "all"},
        HTTP_HX_REQUEST="true",
    )
    batch_id = Notification.all_objects.get(pk=notification.pk).deletion_batch

    client.force_login(user2)
    response = client.post(
        reverse("undo_delete_all_notifications", args=[batch_id]),
        HTTP_HX_REQUEST="true",
    )
    assert response.status_code == 404
    assert not Notification.objects.filter(pk=notification.pk).exists()

    client.force_login(user)
    response = client.post(
        reverse("undo_delete_all_notifications", args=[batch_id]),
        HTTP_HX_REQUEST="true",
    )
    assert response.status_code == 200
    assert Notification.objects.filter(pk=notification.pk).exists()

    response = client.post(
        reverse("undo_delete_all_notifications", args=[batch_id]),
        HTTP_HX_REQUEST="true",
    )
    assert response.status_code == 404


@pytest.mark.django_db
def test_undo_delete_all_non_htmx_redirects(client, user, notification_factory):
    client.force_login(user)
    notification = notification_factory(
        recipient=user,
        notification_type=NotificationType.COMMENT_REPLY,
    )
    client.post(
        reverse("delete_all_notifications"),
        {"filter": "all"},
        HTTP_HX_REQUEST="true",
    )
    batch_id = Notification.all_objects.get(pk=notification.pk).deletion_batch

    response = client.post(
        reverse("undo_delete_all_notifications", args=[batch_id]),
    )

    assert response.status_code == 302
    assert response.url == reverse("userdashboard-notifications")
    assert Notification.objects.filter(pk=notification.pk).exists()


@pytest.mark.django_db
def test_delete_all_without_notifications_has_no_undo(
    client, user, notification_factory
):
    client.force_login(user)
    notification_factory(
        recipient=user,
        notification_type=NotificationType.COMMENT_REPLY,
    )

    response = client.post(
        reverse("delete_all_notifications"),
        {"filter": "projects"},
        HTTP_HX_REQUEST="true",
    )

    assert response.status_code == 200
    html = response.content.decode()
    assert "0 notifications deleted" in html
    assert "Undo" not in html


@pytest.mark.django_db
def test_delete_and_undo_preserve_active_filter(client, user, notification_factory):
    client.force_login(user)
    notification = notification_factory(
        recipient=user,
        notification_type=NotificationType.COMMENT_REPLY,
    )
    response = client.post(
        _notification_url("delete_notification", notification),
        {"filter": "interactions", "page": "1"},
        HTTP_HX_REQUEST="true",
    )
    assert response.status_code == 200
    html = response.content.decode()
    assert response.context["active_filter"] == "interactions"
    assert 'name="filter" value="interactions"' in html

    response = client.post(
        _notification_url("undo_delete_notification", notification),
        {"filter": "interactions", "page": "1"},
        HTTP_HX_REQUEST="true",
    )
    assert response.status_code == 200
    assert response.context["active_filter"] == "interactions"
    assert f'id="notification-{notification.pk}"' in response.content.decode()

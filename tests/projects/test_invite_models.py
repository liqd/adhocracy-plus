import pytest

from apps.projects.models import ModeratorInvite
from apps.projects.models import ParticipantInvite


@pytest.mark.django_db
@pytest.mark.parametrize(
    "invite_model,email_class_name",
    [
        (ParticipantInvite, "InviteParticipantEmail"),
        (ModeratorInvite, "InviteModeratorEmail"),
    ],
)
def test_failed_invite_email_removes_invite(
    project_factory, user_factory, mocker, invite_model, email_class_name
):
    project = project_factory()
    creator = user_factory()
    send = mocker.patch(
        f"apps.projects.emails.{email_class_name}.send",
        side_effect=RuntimeError("email enqueue failed"),
    )

    with pytest.raises(RuntimeError, match="email enqueue failed"):
        invite_model.objects.invite(
            creator=creator,
            project=project,
            email="unregistered@example.org",
            site="example.com",
        )

    send.assert_called_once()
    assert not invite_model.objects.filter(email="unregistered@example.org").exists()


@pytest.mark.django_db
@pytest.mark.parametrize(
    "invite_model,email_class_name,strategy_class_name",
    [
        (
            ParticipantInvite,
            "InviteParticipantEmail",
            "ProjectInvitationCreated",
        ),
        (
            ModeratorInvite,
            "InviteModeratorEmail",
            "ProjectModerationInvitationReceived",
        ),
    ],
)
def test_invite_email_sent_when_signal_found_no_recipient(
    project_factory,
    user_factory,
    mocker,
    invite_model,
    email_class_name,
    strategy_class_name,
):
    project = project_factory()
    creator = user_factory()
    user = user_factory(email="new@example.org")
    mocker.patch(
        f"apps.notifications.strategies.{strategy_class_name}.get_recipients",
        return_value=[],
    )
    send = mocker.patch(f"apps.projects.emails.{email_class_name}.send")

    invite_model.objects.invite(
        creator=creator,
        project=project,
        email=user.email,
        site="example.com",
    )

    send.assert_called_once()

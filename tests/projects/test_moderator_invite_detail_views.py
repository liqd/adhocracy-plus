import pytest
from allauth.account.models import EmailAddress
from django.core import mail
from django.test import override_settings
from django.urls import reverse

from adhocracy4.test.helpers import redirect_target
from apps.projects.models import ModeratorInvite
from apps.users.models import User


@pytest.mark.django_db
def test_unregistered_user_visit_stashes_verified_email(client, moderator_invite):
    url = moderator_invite.get_absolute_url()
    response = client.get(url)
    assert response.status_code == 200
    assert client.session.get("account_verified_email") == moderator_invite.email


@pytest.mark.django_db
@override_settings(CAPTCHA=False)
def test_signup_from_moderator_invite_skips_email_verification(
    client, moderator_invite_factory, signup_url
):
    invite = moderator_invite_factory(email="invited@example.org")
    invite_url = invite.get_absolute_url()
    client.get(invite_url)
    mail.outbox.clear()

    response = client.post(
        signup_url,
        {
            "username": "inviteduser",
            "email": invite.email,
            "password1": "password",
            "password2": "password",
            "terms_of_use": "on",
            "next": invite_url,
        },
    )
    assert response.status_code == 302
    assert len(mail.outbox) == 0
    assert EmailAddress.objects.filter(email=invite.email, verified=True).exists()
    assert "_auth_user_id" in client.session


@pytest.mark.django_db
@override_settings(CAPTCHA=False)
def test_signup_from_moderator_invite_with_other_email_keeps_submitted_email(
    client, moderator_invite_factory, signup_url
):
    invite = moderator_invite_factory(email="invited@example.org")
    invite_url = invite.get_absolute_url()
    client.get(invite_url)

    response = client.post(
        signup_url,
        {
            "username": "otheruser",
            "email": "other@example.org",
            "password1": "password",
            "password2": "password",
            "terms_of_use": "on",
            "next": invite_url,
        },
    )

    assert response.status_code == 302
    user = User.objects.get(username="otheruser")
    assert user.email == "other@example.org"
    assert client.session.get("account_verified_email") is None
    assert not EmailAddress.objects.filter(email="invited@example.org").exists()


@pytest.mark.django_db
def test_user_can_accept(client, moderator_invite_factory, user):
    invite = moderator_invite_factory(email=user.email)
    url = invite.get_absolute_url()
    response = client.get(url)
    assert response.status_code == 200
    assert response.template_name[0] == "a4_candy_projects/moderatorinvite_detail.html"

    client.login(username=user.email, password="password")
    response = client.get(url)
    assert response.status_code == 302
    assert redirect_target(response) == "project-moderator-invite-update"
    assert ModeratorInvite.objects.all().count() == 1
    assert str(ModeratorInvite.objects.first()) == (
        "Moderation invite to {} for {}".format(invite.project, invite.email)
    )

    data = {"accept": ""}

    organisation_slug = invite.project.organisation.slug
    url = reverse(
        "project-moderator-invite-update",
        kwargs={
            "organisation_slug": organisation_slug,
            "invite_token": invite.token,
        },
    )

    response = client.post(url, data)
    assert response.status_code == 302
    assert redirect_target(response) == "project-detail"
    assert ModeratorInvite.objects.all().count() == 0


@pytest.mark.django_db
def test_user_with_other_email_cannot_accept_invite(
    client, moderator_invite_factory, user
):
    invite = moderator_invite_factory(email="invited@example.org")
    assert invite.email != user.email
    client.login(username=user.email, password="password")

    response = client.get(invite.get_absolute_url())
    assert response.status_code == 302
    assert redirect_target(response) == "landing_page"

    url = reverse(
        "project-moderator-invite-update",
        kwargs={
            "organisation_slug": invite.project.organisation.slug,
            "invite_token": invite.token,
        },
    )
    response = client.post(url, {"accept": ""})
    assert response.status_code == 302
    assert redirect_target(response) == "landing_page"
    assert ModeratorInvite.objects.filter(pk=invite.pk).exists()
    assert user not in invite.project.moderators.all()


@pytest.mark.django_db
def test_user_can_reject(client, moderator_invite_factory, user):
    invite = moderator_invite_factory(email=user.email)
    mail.outbox.clear()
    client.login(username=user.email, password="password")
    data = {"reject": ""}

    organisation_slug = invite.project.organisation.slug
    url = reverse(
        "project-moderator-invite-update",
        kwargs={
            "organisation_slug": organisation_slug,
            "invite_token": invite.token,
        },
    )

    response = client.post(url, data)
    assert response.status_code == 302
    assert redirect_target(response) == "landing_page"
    assert ModeratorInvite.objects.all().count() == 0

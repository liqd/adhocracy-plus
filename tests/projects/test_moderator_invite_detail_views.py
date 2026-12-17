import pytest
from django.urls import reverse

from adhocracy4.test.helpers import redirect_target
from apps.projects.models import ModeratorInvite


@pytest.mark.django_db
def test_user_can_accept(client, moderator_invite, user):
    user.email = moderator_invite.email
    user.save()
    url = moderator_invite.get_absolute_url()
    response = client.get(url)
    assert response.status_code == 200
    assert response.template_name[0] == "a4_candy_projects/moderatorinvite_detail.html"

    client.login(username=user.email, password="password")
    response = client.get(url)
    assert response.status_code == 302
    assert redirect_target(response) == "project-moderator-invite-update"
    assert ModeratorInvite.objects.all().count() == 1
    assert str(
        ModeratorInvite.objects.first()
    ) == "Moderation invite to {} for {}".format(
        moderator_invite.project, moderator_invite.email
    )

    data = {"accept": ""}

    organisation_slug = moderator_invite.project.organisation.slug
    url = reverse(
        "project-moderator-invite-update",
        kwargs={
            "organisation_slug": organisation_slug,
            "invite_token": moderator_invite.token,
        },
    )

    response = client.post(url, data)
    assert response.status_code == 302
    assert redirect_target(response) == "project-detail"
    assert ModeratorInvite.objects.all().count() == 0


@pytest.mark.django_db
def test_user_can_reject(client, moderator_invite, user):
    user.email = moderator_invite.email
    user.save()
    client.login(username=user.email, password="password")
    data = {"reject": ""}

    organisation_slug = moderator_invite.project.organisation.slug
    url = reverse(
        "project-moderator-invite-update",
        kwargs={
            "organisation_slug": organisation_slug,
            "invite_token": moderator_invite.token,
        },
    )

    response = client.post(url, data)
    assert response.status_code == 302
    assert redirect_target(response) == "landing_page"
    assert ModeratorInvite.objects.all().count() == 0


@pytest.mark.django_db
def test_user_with_other_email_cannot_accept(client, moderator_invite, user):
    client.login(username=user.email, password="password")
    url = reverse(
        "project-moderator-invite-update",
        kwargs={
            "organisation_slug": moderator_invite.project.organisation.slug,
            "invite_token": moderator_invite.token,
        },
    )

    response = client.post(url, {"accept": ""})

    assert response.status_code == 403
    assert ModeratorInvite.objects.all().count() == 1
    assert user not in moderator_invite.project.moderators.all()

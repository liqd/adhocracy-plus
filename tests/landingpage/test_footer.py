import pytest
from django.urls import reverse


@pytest.mark.django_db
def test_footer_contains_netiquette_link(client):
    response = client.get(reverse("landing_page"))

    assert response.status_code == 200
    assert "/info/code-of-conduct/" in response.content.decode()

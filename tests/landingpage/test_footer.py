import pytest
from django.urls import reverse
from wagtail.models import Site

from apps.cms.pages.models import SimplePage
from apps.cms.settings.models import ImportantPages


@pytest.mark.django_db
def test_footer_contains_netiquette_link(client):
    response = client.get(reverse("landing_page"))

    assert response.status_code == 200
    assert "/info/code-of-conduct/" in response.content.decode()


@pytest.mark.django_db
def test_footer_uses_configured_netiquette_page(client):
    site = Site.objects.get(is_default_site=True)
    info_page = SimplePage(title="Info", slug="info")
    site.root_page.add_child(instance=info_page)
    netiquette_page = SimplePage(title="Netiquette", slug="netiquette")
    info_page.add_child(instance=netiquette_page)
    important_pages = ImportantPages.for_site(site)
    important_pages.netiquette = netiquette_page
    important_pages.save()

    response = client.get(reverse("landing_page"))

    assert response.status_code == 200
    content = response.content.decode()
    assert netiquette_page.url == "/info/netiquette/"
    assert f'href="{netiquette_page.url}"' in content

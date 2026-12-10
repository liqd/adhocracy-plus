import pytest
from django.core import signing
from django.core.cache import cache
from django.urls import reverse
from wagtail.embeds.exceptions import EmbedException

from apps.learning_nuggets.templatetags.learning_nuggets_tags import embed_thumbnail_url
from apps.learning_nuggets.views import EMBED_THUMBNAIL_SALT

TAG_MODULE = "apps.learning_nuggets.templatetags.learning_nuggets_tags.get_embed"
THUMBNAIL_URL = "https://i.ytimg.com/vi/abc/hqdefault.jpg"


class _Embed:
    def __init__(self, thumbnail_url):
        self.thumbnail_url = thumbnail_url


def test_tag_builds_same_origin_proxy_url(mocker):
    mocker.patch(TAG_MODULE, return_value=_Embed(THUMBNAIL_URL))

    url = embed_thumbnail_url("https://www.youtube.com/watch?v=abc")

    assert url.startswith("/learning-center/embed-thumbnail/")
    token = signing.loads(url.rstrip("/").rsplit("/", 1)[-1], salt=EMBED_THUMBNAIL_SALT)
    assert token == THUMBNAIL_URL


def test_tag_returns_empty_without_thumbnail(mocker):
    mocker.patch(TAG_MODULE, return_value=_Embed(""))

    assert embed_thumbnail_url("https://www.youtube.com/watch?v=abc") == ""


def test_tag_returns_empty_when_embed_cannot_be_resolved(mocker):
    mocker.patch(TAG_MODULE, side_effect=EmbedException("no embed"))

    assert embed_thumbnail_url("https://example.org/video") == ""


@pytest.fixture(autouse=True)
def clear_cache():
    cache.clear()
    yield
    cache.clear()


def _thumbnail_request(client, url=THUMBNAIL_URL):
    token = signing.dumps(url, salt=EMBED_THUMBNAIL_SALT)
    return client.get(
        reverse("learning_nuggets:embed-thumbnail", kwargs={"token": token})
    )


@pytest.mark.django_db
def test_thumbnail_view_serves_the_proxied_image(client, mocker):
    mocker.patch(
        "apps.learning_nuggets.views._fetch_embed_thumbnail",
        return_value=(b"image-bytes", "image/jpeg"),
    )

    response = _thumbnail_request(client)

    assert response.status_code == 200
    assert response["Content-Type"] == "image/jpeg"
    assert response["Cache-Control"].startswith("public, max-age=")
    assert response.content == b"image-bytes"


@pytest.mark.django_db
def test_thumbnail_view_rejects_an_invalid_token(client):
    response = client.get(
        reverse("learning_nuggets:embed-thumbnail", kwargs={"token": "nope"})
    )

    assert response.status_code == 404


@pytest.mark.django_db
def test_thumbnail_view_returns_404_when_the_fetch_fails(client, mocker):
    mocker.patch(
        "apps.learning_nuggets.views._fetch_embed_thumbnail", return_value=None
    )

    response = _thumbnail_request(client)

    assert response.status_code == 404

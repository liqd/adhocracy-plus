from django.http import Http404

from .models import LearningCenterPage
from .models import LearningNuggetPage


def live_public_nuggets():
    """Only live pages that are not inside a private section.

    The custom Learning Center views bypass ``wagtail.urls``, so the standard
    live / privacy filtering has to be applied explicitly.
    """
    return (
        LearningNuggetPage.objects.live()
        .public()
        .select_related("category", "category__permission_level", "icon")
        .order_by("order")
    )


def live_public_center():
    """Return the live Learning Center page if it is publicly viewable.

    The custom views bypass ``wagtail.urls``, so the page's own view
    restrictions are not enforced by Wagtail. If a center exists but is
    private, the whole Learning Center is hidden (mirroring the ``.public()``
    filtering used for nuggets).
    """
    page = LearningCenterPage.objects.live().public().first()
    if page is None and LearningCenterPage.objects.live().exists():
        raise Http404
    return page

import pytest
from django.core.management import call_command
from django.urls import reverse
from wagtail.models import Locale
from wagtail.models import Page

from apps.learning_nuggets.models import LearningCategory
from apps.learning_nuggets.models import LearningCenterPage
from apps.learning_nuggets.models import LearningNuggetPage
from apps.learning_nuggets.models import PermissionLevel
from apps.learning_nuggets.translation_views import copy_page_for_translation


@pytest.fixture
def homepage():
    root_page = Page.get_first_root_node()
    home = root_page.get_children().first()
    if home is None:
        home = Page(title="Home", slug="home")
        root_page.add_child(instance=home)
    return home


def _demo_pages():
    return LearningNuggetPage.objects.filter(slug__startswith="demo-")


def _locales():
    return (
        Locale.objects.get(language_code="de"),
        Locale.objects.get(language_code="en"),
    )


@pytest.mark.django_db
def test_seed_creates_demo_data(homepage):
    de, _en = _locales()

    call_command("seed_learning_nuggets", verbosity=0)

    center = LearningCenterPage.objects.get()
    assert center.locale_id == de.id
    assert LearningCategory.objects.filter(locale=de).count() == 5
    assert PermissionLevel.objects.filter(locale=de).count() == 3
    assert _demo_pages().filter(locale=de).count() == 8
    assert center.live
    assert LearningCategory.objects.filter(slug__startswith="demo-").count() == 5
    assert PermissionLevel.objects.count() == 3
    assert _demo_pages().count() == 8
    assert _demo_pages().filter(live=True).count() == 7
    assert _demo_pages().filter(slug="demo-entwurf-passwort", live=False).exists()
    assert _demo_pages().filter(icon__isnull=False).count() == 8
    assert (
        _demo_pages().get(slug="demo-profil-einrichten").icon.title.startswith("[demo]")
    )
    assert _demo_pages().get(slug="demo-profil-einrichten").read_length == 4


@pytest.mark.django_db
def test_seed_preserves_existing_permission_level_order(homepage):
    level = PermissionLevel.objects.get(name="Teilnehmer:in")
    level.order = 99
    level.save()

    call_command("seed_learning_nuggets", verbosity=0)

    level.refresh_from_db()
    assert level.order == 99


@pytest.mark.django_db
def test_seed_is_idempotent(homepage):
    call_command("seed_learning_nuggets", verbosity=0)
    first_ids = set(_demo_pages().values_list("pk", flat=True))

    call_command("seed_learning_nuggets", verbosity=0)

    assert set(_demo_pages().values_list("pk", flat=True)) == first_ids
    assert _demo_pages().count() == 8
    assert LearningCategory.objects.filter(slug__startswith="demo-").count() == 5


@pytest.mark.django_db
def test_reset_recreates_demo_data(homepage):
    call_command("seed_learning_nuggets", verbosity=0)
    first_ids = set(_demo_pages().values_list("pk", flat=True))

    call_command("seed_learning_nuggets", reset=True, verbosity=0)
    second_ids = set(_demo_pages().values_list("pk", flat=True))

    assert first_ids.isdisjoint(second_ids)
    assert len(second_ids) == 8


@pytest.mark.django_db
def test_seeded_data_is_searchable(client, homepage):
    call_command("seed_learning_nuggets", verbosity=0)

    response = client.get(
        reverse("learning_nuggets:index"),
        {"q": "passwort"},
        HTTP_HX_REQUEST="true",
    )
    content = response.content.decode()

    assert "Konto verwalten" in content
    assert "Entwurf: Passwort-Reset" not in content


@pytest.mark.django_db
def test_seed_is_idempotent_with_translations(homepage):
    de, en = _locales()
    call_command("seed_learning_nuggets", verbosity=0)
    center = LearningCenterPage.objects.get(locale=de)
    category = LearningCategory.objects.get(locale=de, slug="demo-profil")
    nugget = LearningNuggetPage.objects.get(locale=de, slug="demo-konto-verwalten")
    german_ids = (center.pk, category.pk, nugget.pk)

    en_category = category.copy_for_translation(en)
    en_category.save()
    copy_page_for_translation(center, en)
    en_nugget = copy_page_for_translation(nugget, en)
    en_nugget.save_revision().publish()

    call_command("seed_learning_nuggets", verbosity=0)

    assert (center.pk, category.pk, nugget.pk) == german_ids
    assert (
        LearningCategory.objects.filter(
            locale=en, translation_key=category.translation_key
        ).count()
        == 1
    )
    assert (
        LearningNuggetPage.objects.filter(
            locale=en, translation_key=nugget.translation_key
        ).count()
        == 1
    )
    assert LearningCategory.objects.filter(locale=de).count() == 5
    assert _demo_pages().filter(locale=de).count() == 8


@pytest.mark.django_db
def test_reset_removes_demo_translations(homepage):
    de, en = _locales()
    call_command("seed_learning_nuggets", verbosity=0)
    center = LearningCenterPage.objects.get(locale=de)
    category = LearningCategory.objects.get(locale=de, slug="demo-profil")
    nugget = LearningNuggetPage.objects.get(locale=de, slug="demo-konto-verwalten")

    en_category = category.copy_for_translation(en)
    en_category.slug = "profile"
    en_category.save()
    copy_page_for_translation(center, en)
    en_nugget = copy_page_for_translation(nugget, en)
    en_nugget.slug = "manage-account"
    en_nugget.save()
    en_nugget.save_revision().publish()

    call_command("seed_learning_nuggets", reset=True, verbosity=0)

    assert not LearningCategory.objects.filter(
        translation_key=category.translation_key
    ).exists()
    assert not LearningNuggetPage.objects.filter(
        translation_key=nugget.translation_key
    ).exists()
    assert LearningCategory.objects.filter(locale=de).count() == 5
    assert _demo_pages().filter(locale=de).count() == 8

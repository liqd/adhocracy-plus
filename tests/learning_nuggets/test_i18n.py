import pytest
from django.urls import reverse
from wagtail.models import Locale
from wagtail.models import Page

from apps.cms.pages.models import EmptyPage
from apps.cms.pages.models import HomePage
from apps.learning_nuggets.models import LearningCategory
from apps.learning_nuggets.models import LearningCenterPage
from apps.learning_nuggets.models import LearningNuggetPage
from apps.learning_nuggets.models import LearningNuggetSuggestedPage
from apps.learning_nuggets.models import LearningPageContext
from apps.learning_nuggets.models import PermissionLevel


def _locales():
    return (
        Locale.objects.get(language_code="de"),
        Locale.objects.get(language_code="en"),
    )


def _level(name="Teilnehmer:in", order=10):
    level, _ = PermissionLevel.objects.get_or_create(
        name=name, defaults={"order": order}
    )
    return level


def _setup_center():
    root_page = Page.get_first_root_node()
    center = LearningCenterPage(title="Learning Center", slug="learning-center")
    root_page.add_child(instance=center)
    return center


def _add_nugget(center, category, title, slug, blocks=None):
    nugget = LearningNuggetPage(
        title=title,
        slug=slug,
        category=category,
        content=[("learning_nugget", block) for block in blocks or []],
    )
    center.add_child(instance=nugget)
    return nugget


def _translate_page(page, locale, **changes):
    translated = page.copy_for_translation(locale)
    for field, value in changes.items():
        setattr(translated, field, value)
    translated.save_revision().publish()
    translated.refresh_from_db()
    return translated


def _translate_snippet(snippet, locale, **changes):
    translated = snippet.copy_for_translation(locale)
    for field, value in changes.items():
        setattr(translated, field, value)
    translated.save()
    translated.refresh_from_db()
    return translated


def _cms_page():
    from wagtail.models import Site

    site = Site.objects.filter(is_default_site=True).first()
    parent = EmptyPage(title="Info", slug="info")
    site.root_page.add_child(instance=parent)
    page = EmptyPage(title="CMS Help", slug="cms-help")
    parent.add_child(instance=page)
    return page


@pytest.mark.django_db
def test_existing_content_uses_german_and_english_locale_exists():
    de, en = _locales()

    assert de.language_code == "de"
    assert en.language_code == "en"
    assert Page.get_first_root_node().locale_id == de.id
    assert PermissionLevel.objects.get(name="Teilnehmer:in").locale_id == de.id
    category = LearningCategory.objects.create(name="Teilnehmer:in")
    assert category.locale_id == de.id


@pytest.mark.django_db
def test_untranslated_content_falls_back_to_german(client):
    center = _setup_center()
    category = LearningCategory.objects.create(
        name="Grundlagen", public_name="Grundlagen"
    )
    _add_nugget(center, category, "Profil einrichten", "profil-einrichten")

    content = client.get(reverse("learning_nuggets:index")).content.decode()

    assert "Profil einrichten" in content
    assert '<html lang="en">' in content
    assert 'lang="de">Profil einrichten' in content

    detail = client.get(
        reverse(
            "learning_nuggets:nugget-detail",
            kwargs={
                "category_slug": category.slug,
                "nugget_slug": "profil-einrichten",
            },
        )
    )
    assert detail.status_code == 200
    assert "Profil einrichten" in detail.content.decode()


@pytest.mark.django_db
def test_published_english_translation_is_served_to_english_and_german_to_german(
    client,
):
    de, en = _locales()
    center = _setup_center()
    level = _level()
    category = LearningCategory.objects.create(
        name="Grundlagen",
        public_name="Grundlagen",
        permission_level=level,
    )
    nugget = _add_nugget(
        center,
        category,
        "Profil einrichten",
        "profil-einrichten",
        [{"title": "Erster Schritt", "description": "<p>Beschreibung</p>"}],
    )
    en_level = _translate_snippet(level, en, name="Participant")
    en_category = _translate_snippet(
        category,
        en,
        name="Basics",
        public_name="Basics",
        permission_level=en_level,
    )
    _translate_page(center, en)
    _translate_page(
        nugget,
        en,
        title="Set up profile",
        content=[
            (
                "learning_nugget",
                {"title": "First step", "description": "<p>Description</p>"},
            )
        ],
    )

    english = client.get(reverse("learning_nuggets:index")).content.decode()
    assert "Set up profile" in english
    assert "Profil einrichten" not in english
    assert "Basics" in english
    assert "Participant" in english
    assert 'lang="en">Set up profile' in english

    german = client.get(
        reverse("learning_nuggets:index"), HTTP_ACCEPT_LANGUAGE="de"
    ).content.decode()
    assert "Profil einrichten" in german
    assert "Set up profile" not in german
    assert "Grundlagen" in german
    assert "Teilnehmer:in" in german

    detail = client.get(
        reverse(
            "learning_nuggets:nugget-detail",
            kwargs={
                "category_slug": en_category.slug,
                "nugget_slug": nugget.slug,
            },
        )
    ).content.decode()
    assert "Set up profile" in detail
    assert "First step" in detail
    assert "Description" in detail


@pytest.mark.django_db
def test_draft_english_translation_falls_back_to_german(client):
    de, en = _locales()
    center = _setup_center()
    category = LearningCategory.objects.create(name="Participants")
    nugget = _add_nugget(center, category, "Profil einrichten", "profil-einrichten")
    _translate_page(center, en)
    draft = nugget.copy_for_translation(en)
    draft.title = "Set up profile"
    draft.save()

    content = client.get(reverse("learning_nuggets:index")).content.decode()

    assert "Profil einrichten" in content
    assert "Set up profile" not in content


@pytest.mark.django_db
def test_english_category_without_english_permission_level_falls_back(client):
    de, en = _locales()
    _setup_center()
    level = _level("Teilnehmer:in", 10)
    category = LearningCategory.objects.create(
        name="Grundlagen", permission_level=level
    )
    _translate_snippet(category, en, name="Basics", public_name="Basics")

    content = client.get(reverse("learning_nuggets:index")).content.decode()

    assert "Basics" in content
    assert "Teilnehmer:in" in content


@pytest.mark.django_db
def test_english_search_uses_english_content_without_duplicates(client):
    de, en = _locales()
    center = _setup_center()
    category = LearningCategory.objects.create(name="Participants")
    nugget = _add_nugget(center, category, "Profil einrichten", "profil-einrichten")
    _translate_page(center, en)
    _translate_page(
        nugget,
        en,
        title="Set up profile",
        content=[
            (
                "learning_nugget",
                {"title": "Profile", "description": "<p>Manage your profile</p>"},
            )
        ],
    )

    english = client.get(
        reverse("learning_nuggets:index"),
        {"q": "profiles"},
        HTTP_HX_REQUEST="true",
        HTTP_ACCEPT_LANGUAGE="en",
    ).content.decode()
    assert "Set up profile" in english
    assert "Profil einrichten" not in english
    assert english.count('class="learning-search-result"') == 1

    german = client.get(
        reverse("learning_nuggets:index"),
        {"q": "Profile"},
        HTTP_HX_REQUEST="true",
        HTTP_ACCEPT_LANGUAGE="de",
    ).content.decode()
    assert "Profil einrichten" in german
    assert "Set up profile" not in german
    assert german.count('class="learning-search-result"') == 1


@pytest.mark.django_db
def test_suggestions_use_translated_nugget_once(client, project):
    de, en = _locales()
    center = _setup_center()
    category = LearningCategory.objects.create(name="Participants")
    nugget = _add_nugget(center, category, "Profil einrichten", "profil-einrichten")
    context, _ = LearningPageContext.objects.get_or_create(
        key="project", defaults={"label": "Project page", "order": 10}
    )
    nugget.suggested_contexts.add(context)
    nugget.save()
    _translate_page(center, en)
    _translate_page(nugget, en, title="Set up profile")

    from_path = reverse(
        "project-detail",
        kwargs={
            "organisation_slug": project.organisation.slug,
            "slug": project.slug,
        },
    )
    content = client.get(
        reverse("learning_nuggets:index"),
        {"from": from_path},
        HTTP_HX_REQUEST="true",
        HTTP_ACCEPT_LANGUAGE="en",
    ).content.decode()

    assert "Recommendations for this page" in content
    assert "Set up profile" in content
    assert "Profil einrichten" not in content
    assert content.count("learning-nugget learning-suggestion") == 1


@pytest.mark.django_db
def test_suggested_wagtail_page_matches_translation_family(client):
    de, en = _locales()
    _setup_center()
    category = LearningCategory.objects.create(name="Participants")
    center = LearningCenterPage.objects.first()
    nugget = _add_nugget(center, category, "Profil einrichten", "profil-einrichten")
    page = _cms_page()
    LearningNuggetSuggestedPage.objects.create(nugget=nugget, page=page)
    _translate_page(center, en)
    _translate_page(nugget, en, title="Set up profile")

    content = client.get(
        reverse("learning_nuggets:index"),
        {"from": page.get_url()},
        HTTP_HX_REQUEST="true",
        HTTP_ACCEPT_LANGUAGE="en",
    ).content.decode()

    assert "Recommendations for this page" in content
    assert "Set up profile" in content
    assert content.count("learning-nugget learning-suggestion") == 1


@pytest.mark.django_db
def test_page_translation_copies_suggestion_relations():
    de, en = _locales()
    center = _setup_center()
    category = LearningCategory.objects.create(name="Participants")
    nugget = _add_nugget(center, category, "Profil einrichten", "profil-einrichten")
    context, _ = LearningPageContext.objects.get_or_create(
        key="project", defaults={"label": "Project page", "order": 10}
    )
    nugget.suggested_contexts.add(context)
    nugget.save()
    page = _cms_page()
    LearningNuggetSuggestedPage.objects.create(nugget=nugget, page=page)

    _translate_page(center, en)
    en_nugget = _translate_page(nugget, en, title="Set up profile")

    assert list(en_nugget.suggested_contexts.values_list("key", flat=True)) == [
        "project"
    ]
    assert list(en_nugget.suggested_pages.values_list("page_id", flat=True)) == [
        page.pk
    ]


@pytest.mark.django_db
def test_learning_center_can_be_created_per_translated_parent():
    de, en = _locales()
    root = Page.get_first_root_node()
    home_de = HomePage(title="Home", slug="spike-home-de", locale=de)
    root.add_child(instance=home_de)
    center_de = LearningCenterPage(
        title="Learning Center", slug="learning-center", locale=de
    )
    home_de.add_child(instance=center_de)

    assert LearningCenterPage.can_create_at(home_de) is False

    home_en = home_de.copy_for_translation(en)
    assert home_en.locale_id == en.id
    assert LearningCenterPage.can_create_at(home_en) is True

    center_en = center_de.copy_for_translation(en)
    assert center_en.locale_id == en.id
    home_en.refresh_from_db()
    assert LearningCenterPage.can_create_at(home_en) is False


@pytest.mark.django_db
def test_new_snippets_default_to_german():
    de, _en = _locales()

    assert PermissionLevel(name="Test").get_default_locale() == de
    assert LearningCategory(name="Test").get_default_locale() == de


@pytest.mark.django_db
def test_translated_wagtail_page_matches_suggestion_family(client):
    de, en = _locales()
    from wagtail.models import Site

    site = Site.objects.filter(is_default_site=True).first()
    parent = EmptyPage(title="Info", slug="info", locale=de)
    site.root_page.add_child(instance=parent)
    page = EmptyPage(title="CMS Help", slug="cms-help", locale=de)
    parent.add_child(instance=page)

    center = _setup_center()
    category = LearningCategory.objects.create(name="Participants")
    nugget = _add_nugget(center, category, "Profil einrichten", "profil-einrichten")
    LearningNuggetSuggestedPage.objects.create(nugget=nugget, page=page)
    _translate_page(center, en)
    _translate_page(nugget, en, title="Set up profile")
    _translate_page(site.root_page, en)
    _translate_page(parent, en)
    en_page = _translate_page(page, en)

    content = client.get(
        reverse("learning_nuggets:index"),
        {"from": en_page.get_url()},
        HTTP_HX_REQUEST="true",
        HTTP_ACCEPT_LANGUAGE="en",
    ).content.decode()

    assert "Recommendations for this page" in content
    assert "Set up profile" in content
    assert "Profil einrichten" not in content


@pytest.mark.django_db
def test_translation_permission_is_granted_to_existing_editors():
    import importlib

    from django.apps import apps
    from django.contrib.auth.models import Group
    from wagtail.models import GroupPagePermission

    migration = importlib.import_module(
        "apps.learning_nuggets.migrations.0017_grant_translation_permission"
    )
    group = Group.objects.create(name="Existing editors")
    page = Page.get_first_root_node()
    GroupPagePermission.objects.create(group=group, page=page, permission_type="change")

    migration.grant_submit_translation_permission(apps, None)

    assert group.permissions.filter(
        content_type__app_label="simple_translation",
        codename="submit_translation",
    ).exists()


@pytest.mark.django_db
def test_new_category_created_in_admin_defaults_to_german(client, admin):
    de, _en = _locales()
    client.force_login(admin)

    add_url = reverse("wagtailsnippets_a4_candy_learning_nuggets_learningcategory:add")
    assert client.get(add_url).status_code == 200
    response = client.post(
        add_url,
        {
            "name": "Neue Kategorie",
            "public_name": "",
            "description": "",
            "slug": "",
            "permission_level": "",
            "order": 0,
        },
    )

    assert response.status_code == 302
    category = LearningCategory.objects.get(name="Neue Kategorie")
    assert category.locale_id == de.id
    assert category.slug == "neue-kategorie"


@pytest.mark.django_db
def test_snippet_translate_action_creates_english_translation(client, admin):
    _de, en = _locales()
    category = LearningCategory.objects.create(
        name="Grundlagen", public_name="Grundlagen"
    )
    client.force_login(admin)

    url = reverse(
        "simple_translation:submit_snippet_translation",
        args=["a4_candy_learning_nuggets", "learningcategory", category.pk],
    )
    assert client.get(url).status_code == 200
    response = client.post(url, {"locales": [en.pk]})

    assert response.status_code == 302
    translated = category.get_translation(en)
    assert translated.translation_key == category.translation_key
    assert translated.slug == category.slug
    assert translated.name == "Grundlagen"


@pytest.mark.django_db
def test_page_translate_action_creates_english_translation(client, admin):
    _de, en = _locales()
    center = _setup_center()
    client.force_login(admin)

    url = reverse("simple_translation:submit_page_translation", args=[center.pk])
    assert client.get(url).status_code == 200
    response = client.post(url, {"locales": [en.pk]})

    assert response.status_code == 302
    translated = center.get_translation(en)
    assert translated.translation_key == center.translation_key
    assert translated.live is False

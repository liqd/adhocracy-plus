import pytest
from django.contrib.auth.models import AnonymousUser
from django.template.loader import render_to_string
from django.urls import reverse
from wagtail.models import Page
from wagtail.models import PageViewRestriction
from wagtail.models import Site

from adhocracy4.projects.enums import Access
from apps.cms.pages.models import EmptyPage
from apps.dashboard.blueprints import blueprints
from apps.learning_nuggets.models import LearningCategory
from apps.learning_nuggets.models import LearningCenterPage
from apps.learning_nuggets.models import LearningNuggetPage
from apps.learning_nuggets.models import LearningNuggetSuggestedPage
from apps.learning_nuggets.models import LearningPageContext
from apps.learning_nuggets.models import PermissionLevel
from apps.learning_nuggets.page_contexts import STATIC_PAGE_CONTEXTS
from apps.learning_nuggets.suggestions import clean_from_path
from apps.learning_nuggets.suggestions import request_from_path
from apps.learning_nuggets.suggestions import resolve_page_contexts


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


def _add_nugget(center, category, title, slug, read_length=None, order=None):
    nugget = LearningNuggetPage(
        title=title,
        slug=slug,
        category=category,
        read_length=read_length,
        order=order or 0,
    )
    center.add_child(instance=nugget)
    return nugget


def _cms_page(site):
    parent = EmptyPage(title="Info", slug="info")
    site.root_page.add_child(instance=parent)
    page = EmptyPage(title="CMS Help", slug="cms-help")
    parent.add_child(instance=page)
    return page


def _context(key):
    context, _ = LearningPageContext.objects.get_or_create(
        key=key, defaults={"label": key, "order": 10}
    )
    return context


def _link_context(nugget, key):
    nugget.suggested_contexts.add(_context(key))
    # ``ParentalManyToManyField`` writes its changes on the next page save.
    nugget.save()


def _suggested_section(content):
    start = content.find("Recommendations for this page")
    if start == -1:
        return ""
    end = content.find("</section>", start)
    return content[start:end]


def _project_url(project):
    return reverse(
        "project-detail",
        kwargs={
            "organisation_slug": project.organisation.slug,
            "slug": project.slug,
        },
    )


def _module_url(module):
    return reverse(
        "module-detail",
        kwargs={
            "organisation_slug": module.project.organisation.slug,
            "module_slug": module.slug,
        },
    )


@pytest.mark.parametrize(
    "value,expected",
    [
        ("/org/projects/foo/", "/org/projects/foo/"),
        ("https://example.org/org/", "/org/"),
        ("/liqd-orga/projects/participant-invites/secret-token/", ""),
        ("/liqd-orga/projects/moderator-invites/secret-token/accept/", ""),
        ("/accounts/password/reset/key/abc-secret-token/", ""),
        ("/accounts/confirm-email/secret-token/", ""),
        ("https://example.org//evil/", ""),
        ("/\\evil/", ""),
        ("//evil.example/org/", ""),
        ("http://[/", ""),
        ("/learning-center/", ""),
        ("/learning-center/foo/", ""),
        ("org/projects/foo/", ""),
        ("", ""),
        (None, ""),
    ],
)
def test_clean_from_path(value, expected):
    assert clean_from_path(value) == expected


def test_request_from_path_decodes_current_url_header(rf):
    request = rf.get(
        "/learning-center/",
        HTTP_HX_CURRENT_URL="https://example.org/info/%C3%BCber/",
    )

    assert request_from_path(request) == "/info/über/"


def test_request_from_path_rejects_protocol_relative_header(rf):
    request = rf.get(
        "/learning-center/",
        HTTP_HX_CURRENT_URL="https://example.org//evil/",
    )

    assert request_from_path(request) == ""


@pytest.mark.django_db
@pytest.mark.parametrize(
    "url_builder,expected_key",
    [
        ("organisation", "organisation"),
        ("project", "project"),
        ("project-dashboard", "project-dashboard"),
        ("project-settings", "project-settings"),
        ("moderation-dashboard", "moderation-dashboard"),
        ("module", "module:PO"),
    ],
)
def test_resolve_page_contexts_for_platform_routes(
    rf, project, module, url_builder, expected_key
):
    module.project = project
    module.blueprint_type = "PO"
    module.save()
    module.refresh_from_db()
    assert module.blueprint_type == "PO"

    organisation_slug = project.organisation.slug
    urls = {
        "organisation": reverse(
            "organisation", kwargs={"organisation_slug": organisation_slug}
        ),
        "project": _project_url(project),
        "project-dashboard": reverse(
            "a4dashboard:project-list",
            kwargs={"organisation_slug": organisation_slug},
        ),
        "project-settings": reverse(
            "a4dashboard:dashboard-basic-edit",
            kwargs={
                "organisation_slug": organisation_slug,
                "project_slug": project.slug,
            },
        ),
        "moderation-dashboard": reverse(
            "a4dashboard:project-moderation",
            kwargs={"organisation_slug": organisation_slug},
        ),
        "module": _module_url(module),
    }

    request = rf.get("/")
    request.user = AnonymousUser()
    keys, page_ids = resolve_page_contexts(request, urls[url_builder])

    assert keys == {expected_key}
    assert page_ids == set()


@pytest.mark.django_db
def test_resolve_page_contexts_for_wagtail_page(rf):
    site = Site.objects.filter(is_default_site=True).first()
    assert site is not None

    page = _cms_page(site)

    keys, page_ids = resolve_page_contexts(rf.get("/"), page.get_url())

    assert keys == set()
    assert page_ids == {page.pk}


@pytest.mark.django_db
def test_index_shows_suggested_nuggets(client, project):
    center = _setup_center()
    moderator = _level("Moderator:in", 30)
    participant = _level("Teilnehmer:in", 10)
    participant_category = LearningCategory.objects.create(
        name="Participants", permission_level=participant
    )
    moderator_category = LearningCategory.objects.create(
        name="Moderators", permission_level=moderator
    )
    general_nugget = _add_nugget(
        center,
        participant_category,
        "General nugget",
        "general",
        read_length=5,
        order=10,
    )
    moderator_nugget = _add_nugget(
        center,
        moderator_category,
        "Moderator nugget",
        "moderator",
        read_length=3,
        order=20,
    )
    _link_context(general_nugget, "project")
    _link_context(moderator_nugget, "project")

    from_path = _project_url(project)
    response = client.get(
        reverse("learning_nuggets:index"),
        {"from": from_path},
        HTTP_HX_REQUEST="true",
    )

    assert response.status_code == 200
    content = response.content.decode()
    section = _suggested_section(content)
    assert "Recommendations for this page" in content
    assert f'data-learning-from="{from_path}"' in content
    assert section.index("General nugget") < section.index("Moderator nugget")
    # The recommendations are a flat list, not grouped by permission level.
    assert "Teilnehmer:in" not in section
    assert "Moderator:in" not in section
    assert "learning-suggestions__title" in content
    assert section.count("learning-nugget learning-suggestion") == 2
    # Recommendations use the regular nugget card sizes and show the reading time.
    assert "learning-nugget__icon" in section
    assert "learning-nugget__read-time" in section
    assert "5 min read" in section
    assert "3 min read" in section
    # Suggested links forward the origin page.
    assert f"?from={from_path}" in section


@pytest.mark.django_db
def test_index_without_suggestions_shows_regular_content(client):
    center = _setup_center()
    category = LearningCategory.objects.create(
        name="Participants", permission_level=_level()
    )
    _add_nugget(center, category, "Regular nugget", "regular")

    response = client.get(
        reverse("learning_nuggets:index"),
        {"from": "/info/does-not-exist/"},
        HTTP_HX_REQUEST="true",
    )

    content = response.content.decode()
    assert "Recommendations for this page" not in content
    assert "Regular nugget" in content


@pytest.mark.django_db
def test_draft_nugget_is_not_suggested(client, project):
    center = _setup_center()
    category = LearningCategory.objects.create(
        name="Participants", permission_level=_level()
    )
    nugget = _add_nugget(center, category, "Draft nugget", "draft-nugget")
    _link_context(nugget, "project")
    nugget.live = False
    nugget.save()

    content = client.get(
        reverse("learning_nuggets:index"),
        {"from": _project_url(project)},
        HTTP_HX_REQUEST="true",
    ).content.decode()

    assert "Recommendations for this page" not in content


@pytest.mark.django_db
def test_private_center_does_not_leak_suggestions(client, project):
    center = _setup_center()
    category = LearningCategory.objects.create(
        name="Participants", permission_level=_level()
    )
    nugget = _add_nugget(center, category, "Private nugget", "private-nugget")
    _link_context(nugget, "project")
    PageViewRestriction.objects.create(page=center, restriction_type="login")

    response = client.get(
        reverse("learning_nuggets:index"),
        {"from": _project_url(project)},
        HTTP_HX_REQUEST="true",
    )

    assert response.status_code == 404


@pytest.mark.django_db
def test_suggestions_without_permission_level_are_shown(client, project):
    center = _setup_center()
    category = LearningCategory.objects.create(name="Unassigned")
    nugget = _add_nugget(center, category, "Unassigned nugget", "unassigned-nugget")
    _link_context(nugget, "project")

    content = client.get(
        reverse("learning_nuggets:index"),
        {"from": _project_url(project)},
        HTTP_HX_REQUEST="true",
    ).content.decode()

    section = _suggested_section(content)
    assert "Unassigned nugget" in section
    assert "learning-pill" not in section


@pytest.mark.django_db
def test_suggestion_links_persist_through_publish():
    center = _setup_center()
    category = LearningCategory.objects.create(
        name="Participants", permission_level=_level()
    )
    nugget = _add_nugget(center, category, "Published nugget", "published-nugget")
    context = _context("project")
    nugget.suggested_contexts.add(context)

    site = Site.objects.filter(is_default_site=True).first()
    page = _cms_page(site)
    LearningNuggetSuggestedPage.objects.create(nugget=nugget, page=page)

    nugget.save()
    nugget.save_revision().publish()

    published = LearningNuggetPage.objects.get(pk=nugget.pk)
    assert list(published.suggested_contexts.values_list("key", flat=True)) == [
        "project"
    ]
    assert list(published.suggested_pages.values_list("page_id", flat=True)) == [
        page.pk
    ]


@pytest.mark.django_db
def test_page_contexts_cannot_be_created_or_deleted(client, admin):
    context = LearningPageContext.objects.first()
    client.force_login(admin)
    add_url = reverse(
        "wagtailsnippets_a4_candy_learning_nuggets_learningpagecontext:add"
    )
    delete_url = reverse(
        "wagtailsnippets_a4_candy_learning_nuggets_learningpagecontext:delete",
        args=[context.pk],
    )
    edit_url = reverse(
        "wagtailsnippets_a4_candy_learning_nuggets_learningpagecontext:edit",
        args=[context.pk],
    )

    assert client.get(edit_url).status_code == 200
    assert client.get(add_url).status_code in {302, 403}
    assert client.get(delete_url).status_code in {302, 403}
    count = LearningPageContext.objects.count()
    assert client.post(add_url, {"label": "New", "order": 1}).status_code in {302, 403}
    assert client.post(delete_url).status_code in {302, 403}
    assert LearningPageContext.objects.count() == count


@pytest.mark.django_db
def test_page_contexts_cannot_be_bulk_deleted(client, admin):
    context = LearningPageContext.objects.first()
    client.force_login(admin)
    bulk_url = reverse(
        "wagtail_bulk_action",
        args=[
            LearningPageContext._meta.app_label,
            LearningPageContext._meta.model_name,
            "delete",
        ],
    )

    response = client.post(f"{bulk_url}?id={context.pk}")

    assert response.status_code == 302
    assert LearningPageContext.objects.filter(pk=context.pk).exists()


@pytest.mark.django_db
def test_search_hides_suggestions(client, project):
    center = _setup_center()
    category = LearningCategory.objects.create(
        name="Participants", permission_level=_level()
    )
    nugget = _add_nugget(center, category, "Registration", "registration")
    _link_context(nugget, "project")

    response = client.get(
        reverse("learning_nuggets:index"),
        {"q": "registration", "from": _project_url(project)},
        HTTP_HX_REQUEST="true",
    )

    content = response.content.decode()
    assert "Recommendations for this page" not in content


@pytest.mark.django_db
def test_module_suggestions_match_individual_blueprint(client, project, module):
    module.project = project
    module.blueprint_type = "BS"
    module.save()

    center = _setup_center()
    category = LearningCategory.objects.create(
        name="Participants", permission_level=_level()
    )
    brainstorm_nugget = _add_nugget(
        center, category, "Brainstorming help", "brainstorming-help"
    )
    poll_nugget = _add_nugget(center, category, "Poll help", "poll-help")
    _link_context(brainstorm_nugget, "module:BS")
    _link_context(poll_nugget, "module:PO")

    content = client.get(
        reverse("learning_nuggets:index"),
        {"from": _module_url(module)},
        HTTP_HX_REQUEST="true",
    ).content.decode()

    section = _suggested_section(content)
    assert "Brainstorming help" in section
    assert "Poll help" not in section


@pytest.mark.django_db
def test_suggestions_for_wagtail_page(client):
    site = Site.objects.filter(is_default_site=True).first()
    assert site is not None
    page = _cms_page(site)

    center = _setup_center()
    category = LearningCategory.objects.create(
        name="Participants", permission_level=_level()
    )
    nugget = _add_nugget(center, category, "CMS nugget", "cms-nugget")
    LearningNuggetSuggestedPage.objects.create(nugget=nugget, page=page)

    content = client.get(
        reverse("learning_nuggets:index"),
        {"from": page.get_url()},
        HTTP_HX_REQUEST="true",
    ).content.decode()

    section = _suggested_section(content)
    assert "Recommendations for this page" in content
    assert "CMS nugget" in section


@pytest.mark.django_db
def test_private_wagtail_page_does_not_leak_suggestions(client, user):
    site = Site.objects.filter(is_default_site=True).first()
    page = _cms_page(site)
    PageViewRestriction.objects.create(page=page, restriction_type="login")

    center = _setup_center()
    category = LearningCategory.objects.create(
        name="Participants", permission_level=_level()
    )
    nugget = _add_nugget(center, category, "CMS nugget", "cms-nugget")
    LearningNuggetSuggestedPage.objects.create(nugget=nugget, page=page)
    url = reverse("learning_nuggets:index")
    params = {"from": page.get_url()}

    anonymous = client.get(url, params, HTTP_HX_REQUEST="true").content.decode()
    assert "Recommendations for this page" not in anonymous

    client.force_login(user)
    authenticated = client.get(url, params, HTTP_HX_REQUEST="true").content.decode()
    assert "Recommendations for this page" in authenticated


@pytest.mark.django_db
def test_category_and_detail_links_forward_from(client, project):
    center = _setup_center()
    category = LearningCategory.objects.create(
        name="Participants", permission_level=_level()
    )
    slug = "registration"
    _add_nugget(center, category, "Registration", slug)
    from_path = _project_url(project)
    category_url = reverse(
        "learning_nuggets:category", kwargs={"category_slug": category.slug}
    )
    detail_url = reverse(
        "learning_nuggets:nugget-detail",
        kwargs={"category_slug": category.slug, "nugget_slug": slug},
    )

    category_content = client.get(
        category_url, {"from": from_path}, HTTP_HX_REQUEST="true"
    ).content.decode()
    index_url = reverse("learning_nuggets:index")
    assert f'data-learning-from="{from_path}"' in category_content
    assert f'hx-get="{index_url}?from={from_path}"' in category_content
    assert f'hx-get="{detail_url}?from={from_path}"' in category_content

    detail_content = client.get(
        detail_url, {"from": from_path}, HTTP_HX_REQUEST="true"
    ).content.decode()
    assert f'data-learning-from="{from_path}"' in detail_content
    assert f'hx-get="{index_url}?from={from_path}"' in detail_content


@pytest.mark.django_db
def test_search_result_links_forward_from(client, project):
    center = _setup_center()
    category = LearningCategory.objects.create(
        name="Participants", permission_level=_level()
    )
    nugget = _add_nugget(center, category, "Registration", "registration")
    from_path = _project_url(project)
    nugget_url = reverse(
        "learning_nuggets:nugget-detail",
        kwargs={"category_slug": category.slug, "nugget_slug": nugget.slug},
    )

    content = client.get(
        reverse("learning_nuggets:index"),
        {"q": "registration", "from": from_path},
        HTTP_HX_REQUEST="true",
    ).content.decode()

    assert f'hx-get="{nugget_url}?from={from_path}"' in content


@pytest.mark.django_db
def test_index_uses_current_url_header_as_fallback(client, project):
    center = _setup_center()
    category = LearningCategory.objects.create(
        name="Participants", permission_level=_level()
    )
    nugget = _add_nugget(center, category, "Registration", "registration")
    _link_context(nugget, "project")

    response = client.get(
        reverse("learning_nuggets:index"),
        HTTP_HX_REQUEST="true",
        HTTP_HX_CURRENT_URL=f"http://testserver{_project_url(project)}",
    )

    content = response.content.decode()
    assert "Recommendations for this page" in content
    assert f'data-learning-from="{_project_url(project)}"' in content


@pytest.mark.django_db
def test_empty_from_falls_back_to_current_url_header(client, project):
    center = _setup_center()
    category = LearningCategory.objects.create(
        name="Participants", permission_level=_level()
    )
    nugget = _add_nugget(center, category, "Registration", "registration")
    _link_context(nugget, "project")
    from_path = _project_url(project)

    response = client.get(
        reverse("learning_nuggets:index"),
        {"from": ""},
        HTTP_HX_REQUEST="true",
        HTTP_HX_CURRENT_URL=f"http://testserver{from_path}",
    )

    content = response.content.decode()
    assert "Recommendations for this page" in content
    assert f'data-learning-from="{from_path}"' in content


@pytest.mark.django_db
def test_malformed_from_falls_back_to_current_url_header(client, project):
    center = _setup_center()
    category = LearningCategory.objects.create(
        name="Participants", permission_level=_level()
    )
    nugget = _add_nugget(center, category, "Registration", "registration")
    _link_context(nugget, "project")

    response = client.get(
        reverse("learning_nuggets:index"),
        {"from": "http://[/"},
        HTTP_HX_REQUEST="true",
        HTTP_HX_CURRENT_URL=f"http://testserver{_project_url(project)}",
    )

    assert response.status_code == 200
    assert "Recommendations for this page" in response.content.decode()


@pytest.mark.django_db
def test_full_learning_center_page_uses_from_in_sidebar_controls(client, project):
    center = _setup_center()
    category = LearningCategory.objects.create(
        name="Participants", permission_level=_level()
    )
    nugget = _add_nugget(center, category, "Registration", "registration")
    _link_context(nugget, "project")
    from_path = _project_url(project)
    index_url = reverse("learning_nuggets:index")

    content = client.get(index_url, {"from": from_path}).content.decode()

    assert f'<input type="hidden" name="from" value="{from_path}">' in content
    assert f'hx-get="{index_url}?from={from_path}"' in content


@pytest.mark.django_db
def test_full_learning_center_page_drops_unsupported_request_path(client):
    _setup_center()
    index_url = reverse("learning_nuggets:index")

    content = client.get(index_url).content.decode()

    assert '<input type="hidden" name="from" value="">' in content
    assert f'hx-get="{index_url}?from="' in content


def test_toggle_falls_back_to_request_path(rf):
    request = rf.get("/liqd-orga/projects/suggestion-demo/")

    html = render_to_string(
        "a4_candy_learning_nuggets/includes/learning_toggle.html",
        {"request": request},
    )

    assert "?from=/liqd-orga/projects/suggestion-demo/" in html


def test_toggle_drops_invitation_path(rf):
    request = rf.get("/liqd-orga/projects/participant-invites/secret-token/")

    html = render_to_string(
        "a4_candy_learning_nuggets/includes/learning_toggle.html",
        {"request": request},
    )

    assert "secret-token" not in html
    assert "?from=" in html


@pytest.mark.django_db
def test_invitation_path_is_not_emitted_in_learning_center(client):
    center = _setup_center()
    category = LearningCategory.objects.create(
        name="Participants", permission_level=_level()
    )
    _add_nugget(center, category, "Registration", "registration")
    token_path = "/liqd-orga/projects/participant-invites/secret-token/"

    content = client.get(
        reverse("learning_nuggets:index"),
        {"from": token_path},
        HTTP_HX_REQUEST="true",
    ).content.decode()

    assert "secret-token" not in content
    assert 'data-learning-from=""' in content


@pytest.mark.django_db
def test_private_module_does_not_leak_suggestions(client, project, module, admin):
    project.access = Access.PRIVATE
    project.save()
    module.project = project
    module.blueprint_type = "BS"
    module.save()

    center = _setup_center()
    category = LearningCategory.objects.create(
        name="Participants", permission_level=_level()
    )
    nugget = _add_nugget(center, category, "Brainstorming help", "brainstorming-help")
    _link_context(nugget, "module:BS")
    url = reverse("learning_nuggets:index")
    params = {"from": _module_url(module)}

    anonymous = client.get(url, params, HTTP_HX_REQUEST="true").content.decode()
    assert "Recommendations for this page" not in anonymous

    client.force_login(admin)
    authenticated = client.get(url, params, HTTP_HX_REQUEST="true").content.decode()
    assert "Recommendations for this page" in authenticated


@pytest.mark.django_db
def test_seeded_page_contexts_cover_static_contexts_and_blueprints():
    seeded = set(LearningPageContext.objects.values_list("key", flat=True))
    blueprint_keys = {f"module:{blueprint.type}" for _, blueprint in blueprints}

    assert seeded == set(STATIC_PAGE_CONTEXTS) | blueprint_keys


@pytest.mark.django_db
def test_nugget_edit_form_renders_suggestion_panels(client, admin):
    center = _setup_center()
    category = LearningCategory.objects.create(
        name="Participants", permission_level=_level()
    )
    nugget = _add_nugget(center, category, "Registration", "registration")
    client.force_login(admin)

    response = client.get(reverse("wagtailadmin_pages:edit", args=[nugget.pk]))

    assert response.status_code == 200
    content = response.content.decode()
    assert "Suggested for pages" in content
    assert "suggested_contexts" in content
    assert "suggested_pages" in content


@pytest.mark.django_db
def test_nugget_links_use_clean_push_url(client, project):
    center = _setup_center()
    category = LearningCategory.objects.create(
        name="Participants", permission_level=_level()
    )
    nugget = _add_nugget(center, category, "Registration", "registration")
    _link_context(nugget, "project")

    content = client.get(
        reverse("learning_nuggets:index"),
        {"from": _project_url(project)},
        HTTP_HX_REQUEST="true",
    ).content.decode()

    assert 'hx-push-url="/learning-center/participants/registration/"' in content

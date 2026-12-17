from urllib.parse import urlsplit

from django.apps import apps
from django.contrib import messages
from django.contrib.messages.views import SuccessMessageMixin
from django.http import HttpResponseRedirect
from django.urls import Resolver404
from django.urls import resolve
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.translation import gettext_lazy as _
from django.views import generic
from django.views.generic.detail import SingleObjectMixin

from adhocracy4.dashboard import get_project_dashboard
from adhocracy4.dashboard import mixins
from adhocracy4.dashboard import signals
from adhocracy4.dashboard.blueprints import get_blueprints
from adhocracy4.modules import models as module_models
from adhocracy4.phases import models as phase_models
from adhocracy4.projects import models as project_models
from adhocracy4.projects.mixins import ProjectMixin
from adhocracy4.rules import mixins as rules_mixins
from apps.projects.mixins import ProjectDetailDisplayMixin

from .forms import DashboardProjectCreateForm


def _safe_referrer(request):
    referrer = request.POST.get("referrer") or request.headers.get("Referer")
    if referrer and url_has_allowed_host_and_scheme(
        referrer,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return referrer
    return None


class ModuleBlueprintListView(
    ProjectMixin,
    mixins.DashboardBaseMixin,
    mixins.DashboardComponentMixin,
    generic.DetailView,
):
    template_name = "a4_candy_dashboard/module_blueprint_list.html"
    permission_required = "a4projects.change_project"
    model = project_models.Project
    slug_url_kwarg = "project_slug"
    menu_item = "project"

    @property
    def blueprints(self):
        return [(key, data) for key, data in get_blueprints()]

    def get_permission_object(self):
        return self.project


class ModuleCreateView(
    ProjectMixin,
    mixins.DashboardBaseMixin,
    mixins.BlueprintMixin,
    SingleObjectMixin,
    generic.View,
):
    permission_required = "a4projects.change_project"
    model = project_models.Project
    slug_url_kwarg = "project_slug"
    success_message = _("The module was created")

    def post(self, request, *args, **kwargs):
        project = self.get_object()
        weight = 1
        if project.modules:
            weight = max(project.modules.values_list("weight", flat=True)) + 1
        module = module_models.Module(
            name=self.blueprint.title,
            weight=weight,
            project=project,
            is_draft=True,
            blueprint_type=self.blueprint.type,
        )
        module.save()
        signals.module_created.send(sender=None, module=module, user=self.request.user)

        self._create_module_settings(module)
        self._create_phases(module, self.blueprint.content)
        messages.success(self.request, self.success_message)

        return HttpResponseRedirect(f"{self.get_next(module)}?added_module={module.pk}")

    def _create_module_settings(self, module):
        if self.blueprint.settings_model:
            settings_model = apps.get_model(*self.blueprint.settings_model)
            module_settings = settings_model(module=module)
            module_settings.save()

    def _create_phases(self, module, blueprint_phases):
        for index, phase_content in enumerate(blueprint_phases):
            phase = phase_models.Phase(
                type=phase_content.identifier,
                name=phase_content.name,
                description=phase_content.description,
                weight=index,
                module=module,
            )
            phase.save()

    def get_next(self, module):
        return reverse(
            "a4dashboard:dashboard-module_basic-edit",
            kwargs={
                "organisation_slug": module.project.organisation.slug,
                "module_slug": module.slug,
            },
        )

    def get_permission_object(self):
        return self.project


class ModulePublishView(SingleObjectMixin, mixins.DashboardBaseMixin, generic.View):
    permission_required = "a4projects.change_project"
    model = module_models.Module
    slug_url_kwarg = "module_slug"

    def get_permission_object(self):
        return self.get_object().project

    def post(self, request, *args, **kwargs):
        action = request.POST.get("action", None)
        if action == "publish":
            self.publish_module()
        elif action == "unpublish":
            self.unpublish_module()
        else:
            messages.warning(self.request, _("Invalid action"))

        return HttpResponseRedirect(self.get_next())

    def get_next(self):
        referrer = _safe_referrer(self.request)
        if referrer:
            return referrer

        return reverse(
            "a4dashboard:project-edit",
            kwargs={
                "project_slug": self.get_object().project.slug,
                "organisation_slug": self.get_object().project.organisation.slug,
            },
        )

    def publish_module(self):
        module = self.get_object()
        if not module.is_draft:
            messages.info(self.request, _("Module is already added"))
            return

        dashboard = get_project_dashboard(module.project)
        num_valid, num_required = dashboard.get_module_progress(module)
        is_complete = num_valid == num_required

        if not is_complete:
            messages.error(
                self.request,
                _("Module cannot be added. " "Required fields are missing."),
            )
            return

        module.is_draft = False
        module.save()

        signals.module_published.send(
            sender=None, module=module, user=self.request.user
        )

        messages.success(self.request, _("The module is displayed in the project."))

    def unpublish_module(self):
        module = self.get_object()
        if module.is_draft:
            messages.info(self.request, _("Module is already removed"))
            return
        if not module.project.is_draft:
            messages.error(
                self.request, _("Module cannot be removed " "from a published project.")
            )
            return

        module.is_draft = True
        module.save()

        signals.module_unpublished.send(
            sender=None, module=module, user=self.request.user
        )

        messages.success(
            self.request, _("The module is no longer displayed in the project.")
        )


class ModuleDeleteView(mixins.DashboardBaseMixin, generic.DeleteView):
    permission_required = "a4projects.change_project"
    model = module_models.Module
    success_message = _("The module has been deleted")

    def form_valid(self, request, *args, **kwargs):
        if not self.get_object().is_draft:
            messages.error(
                self.request,
                _(
                    "Module cannot be deleted. "
                    "It has to be removed from the project first."
                ),
            )
            failure_url = self.get_failure_url()
            return HttpResponseRedirect(failure_url)
        messages.success(self.request, self.success_message)
        return super().form_valid(request, *args, **kwargs)

    def get_permission_object(self):
        return self.get_object().project

    def get_success_url(self):
        fallback = reverse(
            "a4dashboard:project-edit",
            kwargs={
                "project_slug": self.get_object().project.slug,
                "organisation_slug": self.get_object().project.organisation.slug,
            },
        )
        referrer = _safe_referrer(self.request)
        if referrer:
            try:
                kwargs = resolve(urlsplit(referrer).path).kwargs
            except Resolver404:
                return fallback
            if (
                "module_slug" not in kwargs
                or not kwargs["module_slug"] == self.get_object().slug
            ):
                return referrer
        return fallback

    def get_failure_url(self):
        referrer = _safe_referrer(self.request)
        if referrer:
            return referrer

        return reverse(
            "a4dashboard:project-edit",
            kwargs={
                "project_slug": self.get_object().project.slug,
                "organisation_slug": self.get_object().project.organisation.slug,
            },
        )


class DashboardProjectPreviewModalView(
    ProjectMixin, mixins.DashboardBaseMixin, generic.DetailView
):
    """Load the project preview modal shell via HTMX."""

    permission_required = "a4projects.change_project"
    model = project_models.Project
    slug_url_kwarg = "project_slug"
    template_name = "a4_candy_projects/partials/project_preview_modal_htmx.html"

    def get_permission_object(self):
        return self.get_object()

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["content_url"] = reverse(
            "a4dashboard:project-preview-content",
            kwargs={
                "organisation_slug": self.organisation.slug,
                "project_slug": self.project.slug,
            },
        )
        return context


class DashboardProjectPreviewContentView(
    ProjectDetailDisplayMixin,
    ProjectMixin,
    mixins.DashboardBaseMixin,
    generic.DetailView,
):
    """Load project detail content for the dashboard preview modal."""

    permission_required = "a4projects.change_project"
    model = project_models.Project
    slug_url_kwarg = "project_slug"

    def get_permission_object(self):
        return self.get_object()

    def dispatch(self, request, *args, **kwargs):
        response = super().dispatch(request, *args, **kwargs)
        response.xframe_options_exempt = True
        return response

    def get_template_names(self):
        return ["a4_candy_projects/partials/project_preview_iframe.html"]

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["preview_partial"] = (
            "a4_candy_projects/partials/project_detail_preview.html"
        )
        return context


class ProjectCreateView(
    mixins.DashboardBaseMixin, SuccessMessageMixin, generic.CreateView
):
    model = project_models.Project
    slug_url_kwarg = "project_slug"
    form_class = DashboardProjectCreateForm
    template_name = "a4dashboard/project_create_form.html"
    permission_required = "a4projects.add_project"
    menu_item = "project"
    success_message = _("Project was created.")

    def get_permission_object(self):
        return self.organisation

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["organisation"] = self.organisation
        kwargs["creator"] = self.request.user
        return kwargs

    def get_success_url(self):
        return reverse(
            "a4dashboard:project-edit",
            kwargs={
                "project_slug": self.object.slug,
                "organisation_slug": self.organisation.slug,
            },
        )

    def form_valid(self, form):
        response = super().form_valid(form)
        signals.project_created.send(
            sender=None, project=self.object, user=self.request.user
        )

        return response


class DashboardModerationView(
    mixins.DashboardBaseMixin,
    rules_mixins.PermissionRequiredMixin,
    generic.TemplateView,
):
    template_name = "a4_candy_dashboard/moderation_dashboard.html"
    permission_required = (
        "a4_candy_userdashboard.view_moderation_dashboard_organisation"
    )
    menu_item = "project"

    def get_permission_object(self):
        return self.organisation

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["project_api_url"] = (
            reverse("moderationprojects-list")
            + f"?organisation={self.organisation.slug}"
        )
        return context

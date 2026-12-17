from email.mime.image import MIMEImage
from email.utils import formataddr
from email.utils import parseaddr

import magic
from django.conf import settings
from django.template.loader import get_template
from django.urls import reverse
from django.utils import translation
from django.utils.html import escape
from django.utils.safestring import mark_safe
from django.utils.translation import gettext_lazy as _
from sentry_sdk import capture_message

from adhocracy4.emails import Email

from .models import User

ACCOUNT_LINK_TEXT = _(
    "If you no longer want to receive any notifications, "
    "change the settings for your {}account{}."
)
PROJECT_LINK_TEXT = _(
    "If you no longer want to receive notifications about "
    "this project, unsubscribe from the {}project{}."
)

# Fallback when no platform or site name is configured (see get_platform_name()).
DEFAULT_PLATFORM_SENDER_NAME = "adhocracy.plus"


class EmailAplus(Email):
    def get_sender_display_name(self):
        platform_name = self.get_platform_name() or DEFAULT_PLATFORM_SENDER_NAME
        organisation = self.get_organisation()
        if organisation is not None:
            return f"{organisation.name} | {platform_name}"
        return platform_name

    # Uses a4 EmailBase.get_from_email() hook; address from DEFAULT_FROM_EMAIL.
    def get_from_email(self):
        _, address = parseaddr(settings.DEFAULT_FROM_EMAIL)
        if not address:
            address = settings.DEFAULT_FROM_EMAIL
        return formataddr((self.get_sender_display_name(), address))

    def get_languages(self, receiver):
        languages = super().get_languages(receiver)
        organisation = self.get_organisation()

        # Handle User object
        if isinstance(receiver, User):
            user_lang = receiver.language
        # Handle email string
        elif isinstance(receiver, str) and User.objects.filter(email=receiver).exists():
            user_lang = User.objects.get(email=receiver).language
        else:
            user_lang = None

        if user_lang:
            languages.insert(0, user_lang)
        elif organisation is not None:
            languages.insert(0, organisation.language)
        elif hasattr(settings, "DEFAULT_USER_LANGUAGE_CODE"):
            languages.insert(0, settings.DEFAULT_USER_LANGUAGE_CODE)

        return languages

    def get_receiver_language(self, receiver):
        return self.get_languages(receiver)[0]

    def get_platform_name(self):
        from wagtail.models import Site as WagtailSite

        from apps.cms.settings.models import OrganisationSettings

        wagtail_site = WagtailSite.objects.filter(is_default_site=True).first()
        if wagtail_site is not None:
            org_settings = OrganisationSettings.for_site(wagtail_site)
            if org_settings.platform_name:
                return org_settings.platform_name

        site = self.get_site()
        if site is not None:
            return str(site)
        return ""

    def get_context(self):
        context = super().get_context()
        context["organisation"] = self.get_organisation()
        context["current_site"] = self.get_platform_name()
        return context

    def get_attachments(self):
        attachments = super().get_attachments()

        organisation = self.get_organisation()
        if organisation and organisation.logo:
            # Replace the default inline logo with the organisation-specific logo,
            # but keep the Content-ID consistent with the base template (cid:logo).
            logo = None
            with open(organisation.logo.path, "rb") as f:
                data = f.read()
                try:
                    logo = MIMEImage(data)
                except TypeError:
                    capture_message(
                        "warning: MIMEImage failed to detect mime type:\n"
                        "organisation:"
                        + organisation.name
                        + "\nfile:"
                        + organisation.logo.path
                    )
                    mime_type = magic.from_buffer(data, mime=True)
                    logo = MIMEImage(data, _subtype=mime_type)
            if logo:
                # remove any existing logo attachment first to avoid duplicates
                attachments = [
                    a for a in attachments if a.get("Content-Id") != "<logo>"
                ]
                # attach organisation logo using the standard Content-ID expected
                # by the email templates (cid:logo)
                logo.add_header("Content-ID", "<logo>")
                attachments += [logo]

        return attachments

    def render(self, template_name, context):
        template = get_template(template_name + ".en.email")
        language = self.get_receiver_language(context["receiver"])
        with translation.override(language):
            context["account_link"] = self.get_html_link(
                ACCOUNT_LINK_TEXT, reverse("account")
            )
            if "action" in context:
                project = context["action"].project
                if project:
                    context["project_link"] = self.get_html_link(
                        PROJECT_LINK_TEXT, project.get_absolute_url()
                    )

            subject = context.get("subject")

            parts = []
            for part_type in ("subject", "txt", "html"):
                if subject is not None:
                    # Keep the subject verbatim in the plain-text parts, but
                    # escape it when it is rendered inside the HTML email.
                    context["subject"] = (
                        escape(subject) if part_type == "html" else mark_safe(subject)
                    )
                context["part_type"] = part_type
                parts.append(template.render(context))
                context.pop("part_type")
            if subject is not None:
                context["subject"] = subject
        return tuple(parts)

    def get_html_link(self, link_text, url):

        link = link_text.format(
            '<a href="' + self.get_host() + url + '" target="_blank">', "</a>"
        )
        return link

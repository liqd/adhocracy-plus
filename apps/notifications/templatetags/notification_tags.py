from urllib.parse import urlencode

from django import template
from django.urls import reverse
from django.utils.html import escape
from django.utils.html import format_html
from django.utils.safestring import mark_safe
from django.utils.translation import gettext as _

from apps.notifications.models import Notification

register = template.Library()


@register.simple_tag(takes_context=True)
def unread_notifications_count(context):
    request = context["request"]
    if request.user.is_authenticated:
        return Notification.objects.unread_count_for_user(request.user)
    return 0


@register.filter
def render_notification_with_links(notification):
    translated_template = _(notification.message_template)  # Translate at render time
    context = notification.context
    template_parts = translated_template.split("{")

    result = []
    for part in template_parts:
        if "}" in part:
            key, rest = part.split("}", 1)
            if key in context:
                # Translate stored raw string and escape before inserting it.
                value = _(context[key])
                if f"{key}_url" in context:
                    mark_read_url = reverse(
                        "mark_notification_as_read", args=[notification.id]
                    )
                    redirect_url = context[f"{key}_url"]
                    href = "{}?{}".format(
                        mark_read_url,
                        urlencode({"redirect_to": redirect_url}),
                    )
                    result.append(format_html('<a href="{}">{}</a>', href, value))
                else:
                    result.append(format_html("{}", value))
            result.append(escape(rest))
        else:
            result.append(escape(part))

    # Every dynamic and template value above is escaped, so joining is safe.
    return mark_safe("".join(result))

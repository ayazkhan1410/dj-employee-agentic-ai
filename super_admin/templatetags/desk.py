from django import template
from django.contrib import admin
from django.templatetags.static import static
from django.utils.html import format_html

from super_admin.dashboard import get_overview
from super_admin.display import badge, identity, money

register = template.Library()
register.filter("person", identity)
register.filter("dollars", money)
register.simple_tag(badge, name="badge")

SECTIONS = {
    "Commerce": ("order", "orderitem", "refundrequest", "product", "category"),
    "Support": ("conversation", "message", "agentlog"),
    "Administration": ("user", "group"),
    "Login security": ("accessattempt", "accesslog", "accessfailurelog"),
}


@register.simple_tag
def icon(name):
    if name in SECTIONS["Login security"]:
        name = "group"
    return format_html(
        '<svg class="ico" aria-hidden="true"><use href="{}#{}"></use></svg>',
        static("super_admin/icons.svg"),
        name,
    )


@register.simple_tag
def navigation(apps):
    models = {
        entry["object_name"].lower(): {
            **entry,
            "searchable": bool(admin.site.get_model_admin(entry["model"]).search_fields),
        }
        for app in apps
        for entry in app["models"]
        if entry["admin_url"] or entry["add_url"]
    }
    sections = {}
    for section, names in SECTIONS.items():
        items = [models.pop(name) for name in names if name in models]
        if items:
            sections[section] = items
    if models:
        sections["Other"] = list(models.values())
    return sections


@register.simple_tag(takes_context=True)
def overview(context):
    return get_overview(context["request"], context["app_list"])


@register.simple_tag
def reset_url(cl):
    return cl.get_query_string(
        new_params={}, remove=["q", "start", "end", *cl.get_filters_params()]
    )

from django import template

register = template.Library()


@register.filter
def status_name(value):
    return str(value).replace("_", " ").capitalize()

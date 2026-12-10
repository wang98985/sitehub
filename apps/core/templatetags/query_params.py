from django import template
from django.utils.html import escape, mark_safe

register = template.Library()


@register.simple_tag(takes_context=True)
def url_replace(context, **kwargs):
    query = context["request"].GET.copy()
    for key, value in kwargs.items():
        query[key] = value
    return f"?{query.urlencode()}"


@register.filter
def highlight(text, keyword):
    import re

    text = escape(text or "")
    keyword = escape(keyword or "")
    if not keyword:
        return mark_safe(text)
    pattern = re.compile(re.escape(keyword), re.I)
    return mark_safe(pattern.sub(lambda m: f"<mark>{m.group(0)}</mark>", text))

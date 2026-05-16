from django import template

register = template.Library()

@register.simple_tag(takes_context=True)
def url_replace(context, **kwargs):
    query = context['request'].GET.copy()
    for key, value in kwargs.items():
        query[key] = value
    return query.urlencode()

@register.filter
def is_jefe(user):
    """
    Returns True if the user belongs to 'Jefe de Técnica' or 'Sistemas'.
    """
    if not user or not user.is_authenticated:
        return False
    return user.groups.filter(name__in=['Jefe de Técnica', 'Sistemas']).exists()

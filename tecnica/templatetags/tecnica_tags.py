from django import template
from django.contrib.auth.models import Group

register = template.Library()

@register.filter
def is_jefe(user):
    """
    Returns True if the user belongs to 'Jefe de Técnica' or 'Sistemas'.
    """
    if not user or not user.is_authenticated:
        return False
    if user.is_superuser:
        return True
    return user.groups.filter(name__in=['Jefe de Técnica', 'Sistemas', 'Admin']).exists()

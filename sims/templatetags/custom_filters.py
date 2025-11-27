# sims/templatetags/custom_filters.py
from django import template

register = template.Library()

@register.filter
def get_item(dictionary, key):
    """Obtiene el valor de un diccionario dado su clave (key)."""
    if isinstance(dictionary, dict):
        return dictionary.get(key)
    return None  # Retorna None si no es un diccionario
@register.filter
def get_item(lst, index):
    try:
        return lst[index]
    except (IndexError, TypeError):
        return None
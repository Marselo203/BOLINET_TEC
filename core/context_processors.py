"""
core/context_processors.py
Makes user_token available in all templates automatically.
"""


def token_context(request):
    """Expose user_token to all templates."""
    return {
        'user_token': getattr(request, 'user_token', None),
    }

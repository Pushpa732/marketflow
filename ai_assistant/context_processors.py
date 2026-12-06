from .providers import is_configured


def ai_status(request):
    return {"ai_enabled": is_configured()}
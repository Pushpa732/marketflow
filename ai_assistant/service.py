import logging
import re

from django.conf import settings
from django.utils import timezone

from .models import AIUsage
from .providers import AIUnavailable, get_provider, is_configured

logger = logging.getLogger(__name__)

CONTROL_CHARACTERS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


class AIQuotaExceeded(AIUnavailable):
    """The user or the whole site has used the daily AI limit."""


def ai_enabled():
    return is_configured()


def clean_text(value, max_length):
    """Remove control characters, trim spaces, and cut the text to a safe length."""
    return CONTROL_CHARACTERS.sub("", value or "").strip()[:max_length]


def _check_limits(user, feature):
    today = AIUsage.objects.filter(created_at__date=timezone.localdate())
    if today.count() >= settings.AI_DAILY_LIMIT_TOTAL:
        raise AIQuotaExceeded("AI help has reached its limit for today. Please try again tomorrow.")
    if today.filter(user=user, feature=feature).count() >= settings.AI_DAILY_LIMIT_PER_USER:
        raise AIQuotaExceeded("You have used all your AI requests for today.")


def run_ai(user, feature, prompt, system=""):
    """Ask the AI. Returns text, or raises AIUnavailable (never any other error)."""
    if not is_configured():
        raise AIUnavailable("AI help is not available right now.")

    _check_limits(user, feature)
    usage = AIUsage.objects.create(user=user, feature=feature)  # counted before the call

    try:
        text = get_provider().generate(prompt, system)
    except AIUnavailable:
        raise
    except Exception:  # a bug or surprise in the provider must never break a page
        logger.exception("Unexpected AI error")
        raise AIUnavailable("The AI service failed. Please try again later.")

    usage.succeeded = True
    usage.save(update_fields=["succeeded"])
    return text
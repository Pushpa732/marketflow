from django.http import JsonResponse
from django.views.decorators.http import require_POST

from accounts.decorators import seller_required

from .descriptions import (
    MAX_CATEGORY_LENGTH,
    MAX_NAME_LENGTH,
    MAX_NOTES_LENGTH,
    SYSTEM_PROMPT,
    build_prompt,
    clean_description,
)
from .models import AIUsage
from .providers import AIUnavailable
from .service import AIQuotaExceeded, clean_text, run_ai

NOT_AVAILABLE = "AI help is not available right now. You can write the description yourself."


def _error(message, status):
    return JsonResponse({"error": message}, status=status)


@seller_required
@require_POST
def draft_description(request):
    name = clean_text(request.POST.get("name"), 1000)
    category = clean_text(request.POST.get("category"), 1000)
    notes = clean_text(request.POST.get("notes"), 1000)

    if not name:
        return _error("Enter the product name first.", 400)
    if len(name) > MAX_NAME_LENGTH:
        return _error(f"The product name can have at most {MAX_NAME_LENGTH} characters.", 400)
    if len(notes) > MAX_NOTES_LENGTH:
        return _error(f"Please keep the notes under {MAX_NOTES_LENGTH} characters.", 400)
    category = category[:MAX_CATEGORY_LENGTH]

    try:
        reply = run_ai(
            request.user,
            AIUsage.Feature.DESCRIPTION,
            build_prompt(name, category, notes),
            SYSTEM_PROMPT,
        )
    except AIQuotaExceeded as error:
        return _error(str(error), 429)
    except AIUnavailable:
        return _error(NOT_AVAILABLE, 503)

    description = clean_description(reply)
    if not description:
        return _error(NOT_AVAILABLE, 503)
    return JsonResponse({"description": description})
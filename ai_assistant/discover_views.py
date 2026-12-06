from django.shortcuts import render

from .discovery import DISCOVERY_SYSTEM, extract_keywords, find_products, parse_ai_keywords
from .models import AIUsage
from .providers import AIUnavailable
from .service import ai_enabled, clean_text, run_ai

MAX_QUERY_LENGTH = 200


def discover(request):
    query = clean_text(request.GET.get("q", ""), MAX_QUERY_LENGTH)
    context = {"query": query, "searched": bool(query), "ai_enabled": ai_enabled()}

    if query:
        user_words = extract_keywords(query)
        ai_words, notice = [], ""

        if ai_enabled():
            if request.user.is_authenticated:
                try:
                    reply = run_ai(
                        request.user,
                        AIUsage.Feature.DISCOVERY,
                        f"Customer request: {query}",
                        DISCOVERY_SYSTEM,
                    )
                    ai_words = parse_ai_keywords(reply)
                except AIUnavailable as error:
                    notice = f"{error} Showing keyword matches only."
            else:
                notice = "Log in to let AI help understand your request. Showing keyword matches only."

        products, shops = find_products(user_words, ai_words)
        context.update(
            {
                "user_words": user_words,
                "ai_words": [word for word in ai_words if word not in user_words],
                "notice": notice,
                "products": products,
                "shops": shops,
            }
        )

    return render(request, "ai_assistant/discover.html", context)
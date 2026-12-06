import json
import re
import urllib.error
import urllib.request

from django.conf import settings

MODEL_NAME_PATTERN = re.compile(r"^[A-Za-z0-9._:-]{1,80}$")


class AIUnavailable(Exception):
    """The AI cannot be used right now. The message is safe to show to users."""


def _post_json(url, payload, headers, timeout):
    """Send a JSON request. Every failure becomes a safe AIUnavailable message."""
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", **headers},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        if error.code == 429:
            raise AIUnavailable("The AI service is busy. Please try again later.")
        if error.code in (401, 403):
            raise AIUnavailable("The AI service is not set up correctly.")
        raise AIUnavailable("The AI service returned an error.")
    except (urllib.error.URLError, OSError):
        raise AIUnavailable("The AI service could not be reached.")
    except ValueError:
        raise AIUnavailable("The AI service returned an unreadable answer.")


def _text_or_error(text):
    if not isinstance(text, str) or not text.strip():
        raise AIUnavailable("The AI service returned an empty answer.")
    return text


class NoProvider:
    name = "none"

    def generate(self, prompt, system=""):
        raise AIUnavailable("AI help is turned off.")


class OllamaProvider:
    """An AI model running on your own computer (https://ollama.com)."""

    name = "ollama"

    def generate(self, prompt, system=""):
        base = (settings.AI_BASE_URL or "http://localhost:11434").rstrip("/")
        payload = {
            "model": settings.AI_MODEL,
            "prompt": prompt,
            "system": system,
            "stream": False,
            "options": {"temperature": 0.4, "num_predict": 500},
        }
        data = _post_json(f"{base}/api/generate", payload, {}, settings.AI_TIMEOUT_SECONDS)
        return _text_or_error(data.get("response") if isinstance(data, dict) else None)


class GeminiProvider:
    """The Google Gemini API (free tier available from Google AI Studio)."""

    name = "gemini"

    def generate(self, prompt, system=""):
        base = (settings.AI_BASE_URL or "https://generativelanguage.googleapis.com").rstrip("/")
        url = f"{base}/v1beta/models/{settings.AI_MODEL}:generateContent"
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.4, "maxOutputTokens": 500},
        }
        if system:
            payload["system_instruction"] = {"parts": [{"text": system}]}

        data = _post_json(
            url, payload, {"x-goog-api-key": settings.AI_API_KEY}, settings.AI_TIMEOUT_SECONDS
        )
        try:
            text = data["candidates"][0]["content"]["parts"][0]["text"]
        except (KeyError, IndexError, TypeError):
            text = None
        return _text_or_error(text)


class FakeProvider:
    """For automated tests only. It never contacts any service."""

    name = "fake"
    reply = "A fake answer."
    error = None
    calls = []

    def generate(self, prompt, system=""):
        FakeProvider.calls.append({"prompt": prompt, "system": system})
        if FakeProvider.error:
            raise AIUnavailable(FakeProvider.error)
        return FakeProvider.reply


PROVIDERS = {
    "none": NoProvider,
    "ollama": OllamaProvider,
    "gemini": GeminiProvider,
    "fake": FakeProvider,
}


def is_configured():
    """True only when the provider is chosen and has everything it needs."""
    provider = getattr(settings, "AI_PROVIDER", "none")
    model = getattr(settings, "AI_MODEL", "")
    if provider == "fake":
        return True
    if provider == "ollama":
        return bool(MODEL_NAME_PATTERN.match(model))
    if provider == "gemini":
        return bool(MODEL_NAME_PATTERN.match(model)) and bool(getattr(settings, "AI_API_KEY", ""))
    return False


def get_provider():
    return PROVIDERS.get(getattr(settings, "AI_PROVIDER", "none"), NoProvider)()
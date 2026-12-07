import io
import json
import urllib.error
from datetime import timedelta
from unittest.mock import patch

from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone

from accounts.models import User

from .models import AIUsage
from .providers import (
    AIUnavailable,
    FakeProvider,
    GeminiProvider,
    NoProvider,
    OllamaProvider,
    get_provider,
    is_configured,
)
from .service import AIQuotaExceeded, ai_enabled, clean_text, run_ai

FEATURE = AIUsage.Feature.DESCRIPTION


class FakeResponse:
    """Stands in for the answer of urlopen."""

    def __init__(self, body):
        self.body = body if isinstance(body, bytes) else json.dumps(body).encode("utf-8")

    def read(self):
        return self.body

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class ConfigurationTests(TestCase):
    def check(self, **settings_values):
        with override_settings(**settings_values):
            return is_configured()

    def test_ai_is_off_by_default_and_for_unknown_providers(self):
        self.assertFalse(self.check(AI_PROVIDER="none"))
        self.assertFalse(self.check(AI_PROVIDER="something-else"))

    def test_ollama_needs_a_model(self):
        self.assertFalse(self.check(AI_PROVIDER="ollama", AI_MODEL=""))
        self.assertTrue(self.check(AI_PROVIDER="ollama", AI_MODEL="llama3.2"))

    def test_gemini_needs_a_model_and_a_key(self):
        self.assertFalse(self.check(AI_PROVIDER="gemini", AI_MODEL="m1", AI_API_KEY=""))
        self.assertFalse(self.check(AI_PROVIDER="gemini", AI_MODEL="", AI_API_KEY="k"))
        self.assertTrue(self.check(AI_PROVIDER="gemini", AI_MODEL="m1", AI_API_KEY="k"))

    def test_a_model_name_with_strange_characters_is_refused(self):
        for model in ["../etc", "a b", "m1?key=x", "x" * 81]:
            with self.subTest(model=model):
                self.assertFalse(self.check(AI_PROVIDER="ollama", AI_MODEL=model))

    def test_the_right_provider_is_chosen(self):
        with override_settings(AI_PROVIDER="ollama"):
            self.assertIsInstance(get_provider(), OllamaProvider)
        with override_settings(AI_PROVIDER="gemini"):
            self.assertIsInstance(get_provider(), GeminiProvider)
        with override_settings(AI_PROVIDER="none"):
            self.assertIsInstance(get_provider(), NoProvider)

    def test_the_no_provider_refuses(self):
        with self.assertRaises(AIUnavailable):
            NoProvider().generate("hello")


@override_settings(AI_PROVIDER="gemini", AI_MODEL="test-model", AI_API_KEY="SECRET-KEY-123", AI_TIMEOUT_SECONDS=5)
class GeminiProviderTests(TestCase):
    def generate(self, response=None, error=None):
        target = "urllib.request.urlopen"
        with patch(target, return_value=response, side_effect=error) as mocked:
            result = GeminiProvider().generate("Write something", "Be short")
        return result, mocked

    def test_a_good_answer_is_returned_and_the_request_is_built_correctly(self):
        reply = {"candidates": [{"content": {"parts": [{"text": "Hello there"}]}}]}
        with patch("urllib.request.urlopen", return_value=FakeResponse(reply)) as mocked:
            text = GeminiProvider().generate("Write something", "Be short")
        self.assertEqual(text, "Hello there")
        request = mocked.call_args[0][0]
        self.assertIn("/v1beta/models/test-model:generateContent", request.full_url)
        self.assertEqual(request.get_header("X-goog-api-key"), "SECRET-KEY-123")
        self.assertNotIn("SECRET-KEY-123", request.full_url)
        body = json.loads(request.data)
        self.assertEqual(body["contents"][0]["parts"][0]["text"], "Write something")
        self.assertEqual(body["system_instruction"]["parts"][0]["text"], "Be short")
        self.assertEqual(mocked.call_args[1]["timeout"], 5)

    def test_every_kind_of_failure_becomes_a_safe_message(self):
        http = lambda code: urllib.error.HTTPError("http://x", code, "err", {}, None)
        cases = [
            (urllib.error.URLError("no network"), "could not be reached"),
            (TimeoutError("slow"), "could not be reached"),
            (http(429), "busy"),
            (http(403), "not set up correctly"),
            (http(401), "not set up correctly"),
            (http(404), "returned an error"),
            (http(500), "returned an error"),
        ]
        for error, text in cases:
            with self.subTest(error=error):
                with patch("urllib.request.urlopen", side_effect=error):
                    with self.assertRaises(AIUnavailable) as caught:
                        GeminiProvider().generate("hello")
                self.assertIn(text, str(caught.exception))
                self.assertNotIn("SECRET-KEY-123", str(caught.exception))

    def test_unreadable_or_empty_answers_are_refused(self):
        for body in [b"not json", {"candidates": []}, {"candidates": [{"content": {"parts": [{"text": "  "}]}}]}, {}]:
            with self.subTest(body=body):
                with patch("urllib.request.urlopen", return_value=FakeResponse(body)):
                    with self.assertRaises(AIUnavailable):
                        GeminiProvider().generate("hello")


@override_settings(AI_PROVIDER="ollama", AI_MODEL="llama3.2", AI_BASE_URL="")
class OllamaProviderTests(TestCase):
    def test_a_good_answer_is_returned(self):
        with patch("urllib.request.urlopen", return_value=FakeResponse({"response": "Hi"})) as mocked:
            self.assertEqual(OllamaProvider().generate("hello", "system text"), "Hi")
        request = mocked.call_args[0][0]
        self.assertEqual(request.full_url, "http://localhost:11434/api/generate")
        body = json.loads(request.data)
        self.assertEqual((body["model"], body["stream"], body["system"]), ("llama3.2", False, "system text"))

    def test_an_unreachable_ollama_is_a_safe_error(self):
        with patch("urllib.request.urlopen", side_effect=urllib.error.URLError("refused")):
            with self.assertRaises(AIUnavailable):
                OllamaProvider().generate("hello")

    def test_an_empty_answer_is_refused(self):
        with patch("urllib.request.urlopen", return_value=FakeResponse({"response": ""})):
            with self.assertRaises(AIUnavailable):
                OllamaProvider().generate("hello")


@override_settings(AI_PROVIDER="fake", AI_DAILY_LIMIT_PER_USER=2, AI_DAILY_LIMIT_TOTAL=3)
class RunAiTests(TestCase):
    def setUp(self):
        FakeProvider.reply = "Answer"
        FakeProvider.error = None
        FakeProvider.calls = []
        self.user = User.objects.create_user(username="u1", password="x", role="seller")
        self.other = User.objects.create_user(username="u2", password="x", role="seller")

    def test_a_successful_request_returns_the_text_and_is_logged(self):
        self.assertEqual(run_ai(self.user, FEATURE, "prompt", "system"), "Answer")
        usage = AIUsage.objects.get()
        self.assertTrue(usage.succeeded)
        self.assertEqual(FakeProvider.calls[0], {"prompt": "prompt", "system": "system"})

    def test_a_failing_provider_raises_a_safe_error_and_is_logged_as_failed(self):
        FakeProvider.error = "The AI service is busy. Please try again later."
        with self.assertRaises(AIUnavailable):
            run_ai(self.user, FEATURE, "prompt")
        self.assertFalse(AIUsage.objects.get().succeeded)

    def test_an_unexpected_error_never_escapes(self):
        with patch.object(FakeProvider, "generate", side_effect=RuntimeError("boom")):
            with self.assertLogs("ai_assistant.service", level="ERROR"):
                with self.assertRaises(AIUnavailable) as caught:
                    run_ai(self.user, FEATURE, "prompt")
        self.assertNotIn("boom", str(caught.exception))
    def test_when_the_ai_is_off_nothing_is_called_or_logged(self):
        with override_settings(AI_PROVIDER="none"):
            with self.assertRaises(AIUnavailable):
                run_ai(self.user, FEATURE, "prompt")
        self.assertEqual(AIUsage.objects.count(), 0)
        self.assertEqual(FakeProvider.calls, [])

    def test_the_daily_limit_per_user(self):
        run_ai(self.user, FEATURE, "1")
        run_ai(self.user, FEATURE, "2")
        with self.assertRaises(AIQuotaExceeded):
            run_ai(self.user, FEATURE, "3")
        run_ai(self.other, FEATURE, "other user is not affected")

    def test_limits_are_kept_per_feature(self):
        run_ai(self.user, FEATURE, "1")
        run_ai(self.user, FEATURE, "2")
        run_ai(self.user, AIUsage.Feature.DISCOVERY, "a different feature")

    def test_the_daily_limit_for_the_whole_site(self):
        run_ai(self.user, FEATURE, "1")
        run_ai(self.other, FEATURE, "2")
        run_ai(self.other, AIUsage.Feature.DISCOVERY, "3")
        with self.assertRaises(AIQuotaExceeded):
            run_ai(self.user, AIUsage.Feature.DISCOVERY, "4")

    def test_yesterdays_requests_do_not_count(self):
        run_ai(self.user, FEATURE, "1")
        run_ai(self.user, FEATURE, "2")
        AIUsage.objects.update(created_at=timezone.now() - timedelta(days=1))
        run_ai(self.user, FEATURE, "today")

    def test_the_text_of_the_request_is_never_stored(self):
        run_ai(self.user, FEATURE, "a very private sentence")
        usage = AIUsage.objects.get()
        self.assertNotIn("private", str(usage.__dict__))


class HelperTests(TestCase):
    def test_clean_text_removes_control_characters_and_cuts_the_length(self):
        self.assertEqual(clean_text("  hello\x00 world\x07  ", 50), "hello world")
        self.assertEqual(clean_text("abcdef", 3), "abc")
        self.assertEqual(clean_text(None, 10), "")

    def test_ai_enabled_follows_the_settings(self):
        with override_settings(AI_PROVIDER="none"):
            self.assertFalse(ai_enabled())
        with override_settings(AI_PROVIDER="fake"):
            self.assertTrue(ai_enabled())

    def test_the_context_processor_tells_templates_whether_ai_is_on(self):
        with override_settings(AI_PROVIDER="fake"):
            response = self.client.get("/")
            self.assertTrue(response.context["ai_enabled"])
        with override_settings(AI_PROVIDER="none"):
            response = self.client.get("/")
            self.assertFalse(response.context["ai_enabled"])


class CheckCommandTests(TestCase):
    def run_command(self):
        out = io.StringIO()
        call_command("ai_check", stdout=out)
        return out.getvalue()

    @override_settings(AI_PROVIDER="none")
    def test_it_explains_that_ai_is_off(self):
        self.assertIn("works normally without it", self.run_command())

    @override_settings(AI_PROVIDER="fake")
    def test_it_reports_a_working_service(self):
        FakeProvider.error = None
        FakeProvider.reply = "OK"
        self.assertIn("answered: OK", self.run_command())

    @override_settings(AI_PROVIDER="fake")
    def test_it_reports_a_failing_service_without_crashing(self):
        FakeProvider.error = "The AI service could not be reached."
        output = self.run_command()
        FakeProvider.error = None
        self.assertIn("could not be reached", output)
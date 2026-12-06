from django.conf import settings
from django.core.management.base import BaseCommand

from ai_assistant.providers import AIUnavailable, get_provider, is_configured


class Command(BaseCommand):
    help = "Check that the AI service is set up correctly."

    def handle(self, *args, **options):
        self.stdout.write(f"AI provider: {settings.AI_PROVIDER}")
        self.stdout.write(f"Model: {settings.AI_MODEL or '(not set)'}")

        if not is_configured():
            self.stdout.write("AI is off or not fully set up. The website works normally without it.")
            return

        try:
            answer = get_provider().generate("Reply with the single word OK.")
        except AIUnavailable as error:
            self.stdout.write(self.style.ERROR(f"The AI service failed: {error}"))
            return
        self.stdout.write(self.style.SUCCESS(f"The AI service answered: {answer.strip()[:80]}"))
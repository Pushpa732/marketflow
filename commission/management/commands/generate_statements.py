from django.core.management.base import BaseCommand

from commission.engine import generate_statements


class Command(BaseCommand):
    help = "Create the missing monthly commission statements. Safe to run again."

    def handle(self, *args, **options):
        result = generate_statements()
        self.stdout.write(f"{len(result.created)} statement(s) created.")
        for problem in result.problems:
            self.stderr.write(problem)
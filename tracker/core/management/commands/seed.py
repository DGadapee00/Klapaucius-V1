from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand

from core.seed import load_seed


class Command(BaseCommand):
    help = "Load the project from a Sheet capture (default: seed/sheet.json)."

    def add_arguments(self, parser):
        parser.add_argument("--file", default=str(Path(settings.BASE_DIR) / "seed" / "sheet.json"))
        parser.add_argument("--force", action="store_true", help="Replace existing data.")

    def handle(self, *args, **opts):
        load_seed(Path(opts["file"]), force=opts["force"])
        self.stdout.write(self.style.SUCCESS(f"Seeded from {opts['file']}"))

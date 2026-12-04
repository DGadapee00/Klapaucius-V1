from pathlib import Path

from django.core.management.base import BaseCommand

from core.snapshot import default_backup_path, restore


class Command(BaseCommand):
    help = "Rebuild the database from the JSON backup written by `snapshot`."

    def add_arguments(self, parser):
        parser.add_argument("--file", default=str(default_backup_path()))
        parser.add_argument("--force", action="store_true", help="Replace existing data.")

    def handle(self, *args, **opts):
        restore(Path(opts["file"]), force=opts["force"])
        self.stdout.write(self.style.SUCCESS(f"Restored from {opts['file']}"))

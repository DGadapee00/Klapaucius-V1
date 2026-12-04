from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand

from core.snapshot import write_snapshot


class Command(BaseCommand):
    help = "Write CSV snapshots and a JSON backup into the repo."

    def add_arguments(self, parser):
        parser.add_argument("--repo", default=str(Path(settings.BASE_DIR).parent))

    def handle(self, *args, **opts):
        for path in write_snapshot(Path(opts["repo"])):
            self.stdout.write(f"wrote {path}")

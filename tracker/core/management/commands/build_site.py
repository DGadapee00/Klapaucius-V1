from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from core.site_builder import SiteBuildError, build_site


class Command(BaseCommand):
    help = "Write a read-only static copy of the tracker (for GitHub Pages)."

    def add_arguments(self, parser):
        parser.add_argument("--out", default="_site", help="Output directory (replaced if it exists)")
        parser.add_argument("--base", default="/", help="URL path the site is served under, e.g. /Klapaucius-V1/")

    def handle(self, *args, out, base, **options):
        try:
            written = build_site(Path(out), base)
        except SiteBuildError as exc:
            raise CommandError(str(exc))
        self.stdout.write(f"Wrote {len(written)} pages to {out}")

from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand

from encyclopedia.models import Entry


class Command(BaseCommand):
    help = "Idempotently seed encyclopedia Entry rows from entries/*.md files."

    def handle(self, *args, **options):
        entries_dir = Path(settings.BASE_DIR) / "entries"
        if not entries_dir.is_dir():
            self.stdout.write(self.style.WARNING(f"Entries directory not found: {entries_dir}"))
            return

        created_count = 0
        for md_path in sorted(entries_dir.glob("*.md"), key=lambda p: p.name.lower()):
            title = md_path.stem
            if Entry.objects.filter(title__iexact=title).exists():
                continue
            content = md_path.read_text(encoding="utf-8")
            _, created = Entry.objects.get_or_create(
                title=title,
                defaults={"content": content},
            )
            if created:
                created_count += 1

        self.stdout.write(self.style.SUCCESS(f"Seeded {created_count} encyclopedia entries."))

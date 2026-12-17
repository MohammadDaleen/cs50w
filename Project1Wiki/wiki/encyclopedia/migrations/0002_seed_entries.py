from pathlib import Path

from django.conf import settings
from django.db import migrations


def seed_entries(apps, schema_editor):
    Entry = apps.get_model("encyclopedia", "Entry")
    entries_dir = Path(settings.BASE_DIR) / "entries"
    if not entries_dir.is_dir():
        return

    for md_path in sorted(entries_dir.glob("*.md"), key=lambda p: p.name.lower()):
        title = md_path.stem
        if Entry.objects.filter(title__iexact=title).exists():
            continue
        content = md_path.read_text(encoding="utf-8")
        Entry.objects.get_or_create(
            title=title,
            defaults={"content": content},
        )


def unseed_entries(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ("encyclopedia", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(seed_entries, reverse_code=unseed_entries),
    ]

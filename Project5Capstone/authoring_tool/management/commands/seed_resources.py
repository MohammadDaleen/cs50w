from django.core.management.base import BaseCommand

from authoring_tool.models import Resource
from authoring_tool.resources_manifest import SYSTEM_RESOURCES


class Command(BaseCommand):
    help = "Idempotently seed the 27 system Resource rows used by FuseDocs viewer."

    def handle(self, *args, **options):
        created_count = 0
        updated_count = 0

        for item in SYSTEM_RESOURCES:
            name = item["name"]
            defaults = {
                "file": f"resources/{name}",
                "type": item["type"],
                "description": item["description"],
                "order": item["order"],
                "is_active": item["is_active"],
            }
            existing = Resource.objects.filter(name=name).order_by("created_at")
            if existing.exists():
                primary = existing.first()
                for key, value in defaults.items():
                    setattr(primary, key, value)
                primary.save()
                if existing.count() > 1:
                    existing.exclude(pk=primary.pk).delete()
                updated_count += 1
            else:
                Resource.objects.create(name=name, **defaults)
                created_count += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded system resources: {created_count} created, {updated_count} updated."
            )
        )

from django.db import migrations

from authoring_tool.resources_manifest import SYSTEM_RESOURCES


def seed_system_resources(apps, schema_editor):
    Resource = apps.get_model("authoring_tool", "Resource")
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
        else:
            Resource.objects.create(name=name, **defaults)


class Migration(migrations.Migration):

    dependencies = [
        ("authoring_tool", "0003_content_html_content"),
    ]

    operations = [
        migrations.RunPython(seed_system_resources, migrations.RunPython.noop),
    ]

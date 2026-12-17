from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("authoring_tool", "0002_alter_attachment_type"),
    ]

    operations = [
        migrations.AddField(
            model_name="content",
            name="html_content",
            field=models.TextField(blank=True, default=""),
        ),
    ]

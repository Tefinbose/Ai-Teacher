from django.db import migrations


def normalize_completed_status(apps, schema_editor):
    TeachingSession = apps.get_model("classroom", "TeachingSession")
    TeachingSession.objects.filter(status__iexact="Completed").exclude(status="Completed").update(
        status="Completed"
    )


class Migration(migrations.Migration):
    dependencies = [
        ("classroom", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(normalize_completed_status, migrations.RunPython.noop),
    ]

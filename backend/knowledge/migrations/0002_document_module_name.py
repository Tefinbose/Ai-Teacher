from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("knowledge", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="document",
            name="module_name",
            field=models.CharField(blank=True, max_length=120),
        ),
    ]

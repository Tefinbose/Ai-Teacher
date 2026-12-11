from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("knowledge", "0003_document_analyzed_at_document_analyzed_by_and_more"),
        ("schools", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="document",
            name="school",
            field=models.ForeignKey(
                blank=True, null=True, on_delete=django.db.models.deletion.CASCADE,
                related_name="knowledge_documents", to="schools.school",
                help_text="Leave blank for shared/global curriculum material; set a school for school-specific material.",
            ),
        ),
    ]

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("knowledge", "0004_document_school"), ("schools", "0002_school_curriculum")]
    operations = [migrations.AddField(
        model_name="document", name="curriculum",
        field=models.CharField(choices=[("SCERT", "Kerala SCERT / State Syllabus"), ("CBSE", "CBSE"), ("NCERT", "NCERT"), ("OTHER", "Other")], default="SCERT", max_length=10),
    )]

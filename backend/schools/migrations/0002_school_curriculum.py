from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("schools", "0001_initial")]
    operations = [migrations.AddField(
        model_name="school", name="curriculum",
        field=models.CharField(choices=[("SCERT", "Kerala SCERT / State Syllabus"), ("CBSE", "CBSE"), ("NCERT", "NCERT"), ("OTHER", "Other")], default="SCERT", max_length=10),
    )]

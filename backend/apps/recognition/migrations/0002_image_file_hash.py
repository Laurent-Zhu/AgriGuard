from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('recognition', '0001_initial'),
    ]

    operations = [
        migrations.AddField(
            model_name='image',
            name='file_hash',
            field=models.CharField(blank=True, max_length=64, null=True),
        ),
    ]

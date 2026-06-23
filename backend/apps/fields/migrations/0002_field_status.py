from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('fields', '0001_initial'),
    ]

    operations = [
        migrations.AddField(
            model_name='field',
            name='status',
            field=models.CharField(
                choices=[('active', '正常'), ('disabled', '已停用')],
                default='active',
                max_length=20,
                verbose_name='状态',
            ),
        ),
    ]

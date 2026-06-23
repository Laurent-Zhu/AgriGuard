from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name='AuditRecord',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('record_type', models.CharField(choices=[('operation', 'Operation'), ('recommendation', 'Recommendation')], max_length=32)),
                ('action_type', models.CharField(choices=[('login', 'Login'), ('logout', 'Logout'), ('task_status_change', 'Task status change'), ('log_export', 'Log export'), ('account_change', 'Account change'), ('worker_recommendation', 'Worker recommendation')], max_length=64)),
                ('target_type', models.CharField(blank=True, default='', max_length=64)),
                ('target_id', models.PositiveIntegerField(blank=True, null=True)),
                ('target_label', models.CharField(blank=True, default='', max_length=255)),
                ('summary', models.CharField(max_length=255)),
                ('detail', models.JSONField(blank=True, default=dict)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('actor_user', models.ForeignKey(blank=True, null=True, on_delete=models.deletion.SET_NULL, related_name='audit_records', to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'db_table': 'ag_audit_record',
                'ordering': ['-created_at', '-id'],
            },
        ),
        migrations.AddIndex(
            model_name='auditrecord',
            index=models.Index(fields=['record_type', 'action_type', 'created_at'], name='ag_audit_r_record__f4d058_idx'),
        ),
        migrations.AddIndex(
            model_name='auditrecord',
            index=models.Index(fields=['actor_user', 'created_at'], name='ag_audit_r_actor_u_1ab593_idx'),
        ),
    ]

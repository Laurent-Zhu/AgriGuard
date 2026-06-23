from django.db import migrations, models
import django.db.models.deletion


def backfill_worker_name(apps, schema_editor):
    Log = apps.get_model('logs', 'Log')
    Worker = apps.get_model('workers', 'Worker')
    worker_names = {
        worker.id: worker.name
        for worker in Worker.objects.all().only('id', 'name')
    }
    for log in Log.objects.all().only('id', 'worker_id', 'worker_name'):
        if log.worker_id and not log.worker_name:
            name = worker_names.get(log.worker_id, '')
            if name:
                Log.objects.filter(id=log.id).update(worker_name=name)


class Migration(migrations.Migration):

    dependencies = [
        ('logs', '0001_initial'),
        ('workers', '0001_initial'),
    ]

    operations = [
        migrations.AddField(
            model_name='log',
            name='worker_name',
            field=models.CharField(
                blank=True,
                default='',
                max_length=100,
                verbose_name='作业工人姓名',
            ),
        ),
        migrations.RunPython(backfill_worker_name, migrations.RunPython.noop),
        migrations.AlterField(
            model_name='log',
            name='worker',
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name='operation_logs',
                to='workers.worker',
                verbose_name='执行工人',
            ),
        ),
    ]

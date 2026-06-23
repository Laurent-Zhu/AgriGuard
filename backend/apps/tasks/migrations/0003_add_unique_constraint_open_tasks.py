# MySQL 函数唯一索引：同一地块+虫害类型+开放状态，最多一条记录
# 利用 MySQL 唯一索引中 NULL 可重复的特性实现条件约束

from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('tasks', '0002_task_version'),
    ]

    operations = [
        migrations.RunSQL(
            sql=(
                "CREATE UNIQUE INDEX uq_open_task_field_pest "
                "ON tasks_task (field_id, pest_type, "
                "(CASE WHEN status IN "
                "('pending','assigned','confirmed','in_progress') "
                "THEN 1 ELSE NULL END))"
            ),
            reverse_sql="DROP INDEX uq_open_task_field_pest ON tasks_task",
        ),
    ]

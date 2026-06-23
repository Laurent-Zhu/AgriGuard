from django.db import models

from apps.fields.models import Field
from apps.workers.models import Worker


class Log(models.Model):
    """作业日志数据模型，对齐 SRS 3.3.7"""

    task = models.OneToOneField(
        'tasks.Task',
        on_delete=models.PROTECT,
        related_name='operation_log',
        verbose_name='关联任务',
    )
    worker = models.ForeignKey(
        Worker,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='operation_logs',
        verbose_name='执行工人',
    )
    worker_name = models.CharField(
        max_length=100,
        blank=True,
        default='',
        verbose_name='作业工人姓名',
    )
    field = models.ForeignKey(
        Field,
        on_delete=models.PROTECT,
        related_name='operation_logs',
        verbose_name='作业地块',
    )
    pest_type = models.CharField(max_length=100, verbose_name='虫害类型')
    operation_time = models.DateTimeField(verbose_name='作业完成时间')
    drug_used = models.CharField(max_length=255, verbose_name='使用药剂')
    dosage_actual = models.CharField(max_length=255, verbose_name='实际用量')
    photos = models.JSONField(default=list, verbose_name='现场照片')
    note = models.CharField(max_length=500, blank=True, default='', verbose_name='作业备注')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        db_table = 'ag_log'
        ordering = ['-operation_time']
        verbose_name = '作业日志'
        verbose_name_plural = verbose_name

    def __str__(self):
        return f'log#{self.pk} task#{self.task_id}'

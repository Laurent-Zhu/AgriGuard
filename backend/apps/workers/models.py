from django.db import models
from django.contrib.auth.models import User


class Worker(models.Model):
    """工人档案数据模型"""
    STATUS_CHOICES = [
        ('idle', '空闲'),
        ('busy', '忙碌'),
        ('offline', '离线'),
    ]

    name = models.CharField(max_length=100, verbose_name='工人姓名')
    skill_tags = models.JSONField(default=list, blank=True, verbose_name='技能标签')
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='idle',
        verbose_name='在线状态',
    )
    area = models.CharField(max_length=255, blank=True, default='', verbose_name='服务区域')
    user = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name='关联账号',
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        db_table = 'ag_worker'
        ordering = ['-created_at']
        verbose_name = '工人'
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.name

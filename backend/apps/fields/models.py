from django.db import models


class Field(models.Model):
    """地块数据模型"""
    STATUS_ACTIVE = 'active'
    STATUS_DISABLED = 'disabled'
    STATUS_CHOICES = [
        (STATUS_ACTIVE, '正常'),
        (STATUS_DISABLED, '已停用'),
    ]

    field_name = models.CharField(max_length=100, verbose_name='地块名称')
    crop_type = models.CharField(max_length=100, blank=True, default='', verbose_name='作物类型')
    location = models.CharField(max_length=255, blank=True, default='', verbose_name='位置')
    area_mu = models.FloatField(null=True, blank=True, verbose_name='面积/亩')
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_ACTIVE,
        verbose_name='状态',
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        db_table = 'ag_field'
        ordering = ['-created_at']
        verbose_name = '地块'
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.field_name

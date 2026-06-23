from django.db import models


class PestType(models.Model):
    """YOLO 模型 102 类虫害的名称映射表（英文→中文）。"""
    yolo_class_id = models.IntegerField(unique=True)
    en_name = models.CharField(max_length=200, unique=True)
    zh_name = models.CharField(max_length=100)

    class Meta:
        db_table = "pest_types"
        ordering = ["yolo_class_id"]

    def __str__(self):
        return f"{self.en_name} ({self.zh_name})"


class Treatment(models.Model):
    treatment_id = models.BigAutoField(primary_key=True)
    pest_type = models.CharField(max_length=200, db_index=True)
    zh_name = models.CharField(max_length=100, blank=True, default='')
    en_name = models.CharField(max_length=200, blank=True, default='', db_index=True)
    recommended_drug = models.CharField(max_length=255, blank=True, default='')
    dosage = models.CharField(max_length=255, blank=True, default='')
    frequency = models.CharField(max_length=255, blank=True, default='')
    safety_tips = models.TextField(blank=True, default='')
    source = models.CharField(max_length=255, blank=True, default='')
    is_active = models.BooleanField(default=True, db_index=True)
    updated_by = models.BigIntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "treatments"
        ordering = ["-updated_at", "-treatment_id"]
        indexes = [
            models.Index(fields=["pest_type", "is_active"]),
            models.Index(fields=["en_name", "is_active"]),
        ]

    def __str__(self):
        display = self.zh_name or self.pest_type
        return f"{display} - {self.recommended_drug}"


class KnowledgeDocument(models.Model):
    """管理员上传的知识文档（PDF / TXT / MD）。"""
    doc_id = models.BigAutoField(primary_key=True)
    title = models.CharField(max_length=255)
    source_label = models.CharField(max_length=255, blank=True, default='')
    file_size = models.IntegerField(default=0)
    chunk_count = models.IntegerField(default=0)
    uploaded_by = models.BigIntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        db_table = 'knowledge_documents'
        ordering = ['-created_at']

    def __str__(self):
        return self.title


class KnowledgeChunk(models.Model):
    """文档分块，每条记录是 FAISS 索引的一个向量单元。"""
    chunk_id = models.BigAutoField(primary_key=True)
    document = models.ForeignKey(
        KnowledgeDocument, on_delete=models.CASCADE, related_name='chunks'
    )
    text = models.TextField()
    page_num = models.IntegerField(default=0)
    chunk_index = models.IntegerField(default=0)

    class Meta:
        db_table = 'knowledge_chunks'
        ordering = ['document', 'page_num', 'chunk_index']

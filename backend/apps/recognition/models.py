from django.db import models


class Image(models.Model):
    """SRS 3.3.3 Images image upload record table."""

    STATUS_PROCESSING = 'processing'
    STATUS_COMPLETED = 'completed'
    STATUS_FAILED = 'failed'

    STATUS_CHOICES = [
        (STATUS_PROCESSING, STATUS_PROCESSING),
        (STATUS_COMPLETED, STATUS_COMPLETED),
        (STATUS_FAILED, STATUS_FAILED),
    ]

    original_filename = models.CharField(max_length=255)
    file_path = models.CharField(max_length=500)
    file_size = models.PositiveIntegerField(help_text='bytes')
    file_hash = models.CharField(max_length=64, null=True, blank=True)
    uploader_id = models.IntegerField(default=0)
    field_id = models.IntegerField(null=True, blank=True)
    status = models.CharField(
        max_length=20,
        default=STATUS_COMPLETED,
        choices=STATUS_CHOICES,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'images'
        ordering = ['-created_at']


class RecognitionResult(models.Model):
    """SRS 3.3.4 RecognitionResults recognition result table."""

    image = models.OneToOneField(Image, on_delete=models.CASCADE, related_name='result')
    pest_type = models.CharField(max_length=100, null=True, blank=True)
    confidence = models.FloatField()
    recommendation_needed = models.BooleanField(default=False)
    manual_review_required = models.BooleanField(default=False)
    model_version = models.CharField(max_length=50)
    recognition_time = models.DateTimeField()
    raw_output = models.JSONField(null=True, blank=True)

    class Meta:
        db_table = 'recognition_results'
        ordering = ['-recognition_time']

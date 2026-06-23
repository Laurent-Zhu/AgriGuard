from django.contrib import admin

from .models import Image, RecognitionResult

admin.site.register(Image)
admin.site.register(RecognitionResult)

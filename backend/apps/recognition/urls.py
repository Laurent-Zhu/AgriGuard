from django.urls import path

from .views import RecognitionView

urlpatterns = [
    path('recognition', RecognitionView.as_view(), name='recognition'),
    path('recognition/<int:image_id>', RecognitionView.as_view(), name='recognition-detail'),
]

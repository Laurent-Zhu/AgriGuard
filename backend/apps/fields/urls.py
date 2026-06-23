from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import FieldDisableView, FieldEnableView, FieldViewSet

router = DefaultRouter()
router.register(r'', FieldViewSet, basename='field')

urlpatterns = [
    path('<int:id>/disable/', FieldDisableView.as_view(), name='field-disable'),
    path('<int:id>/enable/', FieldEnableView.as_view(), name='field-enable'),
    path('', include(router.urls)),
]

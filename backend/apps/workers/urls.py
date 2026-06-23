from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import WorkerAccountCreateView, WorkerViewSet

router = DefaultRouter()
router.register(r'', WorkerViewSet, basename='worker')

urlpatterns = [
    path('<int:id>/account/', WorkerAccountCreateView.as_view(), name='worker-account-create'),
    path('', include(router.urls)),
]

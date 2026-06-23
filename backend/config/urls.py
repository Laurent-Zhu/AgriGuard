"""
URL configuration for config project.
"""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path


def health_check(request):
    return JsonResponse({
        "status": "ok",
        "message": "AgriGuard backend is running",
    })


urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/v1/health/', health_check),
    path('api/v1/fields/', include('apps.fields.urls')),
    path('api/v1/', include('apps.audit.urls')),
    path('api/v1/', include('apps.users.urls')),
    path('api/', include('apps.users.urls')),
    path('api/v1/', include('apps.knowledge.urls')),
    path('api/v1/', include('apps.recognition.urls')),
    path('api/v1/', include('apps.tasks.urls')),
    path('api/v1/', include('apps.logs.urls')),
    path('api/v1/prediction/', include('apps.prediction.urls')),
    path('api/v1/stats/', include('apps.stats.urls')),
    path('api/v1/workers/', include('apps.workers.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

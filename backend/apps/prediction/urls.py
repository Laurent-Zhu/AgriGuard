from django.urls import path

from .views import FieldRiskPredictionView, HighRiskActionView


urlpatterns = [
    path("<int:field_id>/", FieldRiskPredictionView.as_view(), name="field-risk-prediction"),
    path("high-risk-action/", HighRiskActionView.as_view(), name="high-risk-action"),
]

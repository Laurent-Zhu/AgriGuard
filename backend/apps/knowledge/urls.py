from django.urls import path

from . import views


urlpatterns = [
    path("pests", views.pest_type_list, name="pest-type-list"),
    path("knowledge", views.knowledge_collection, name="knowledge-collection"),
    path("knowledge/documents", views.document_collection, name="document-collection"),
    path("knowledge/documents/<int:doc_id>", views.document_detail, name="document-detail"),
    path("knowledge/<int:treatment_id>", views.knowledge_detail, name="knowledge-detail"),
    path("treatment/<str:pest_type>", views.treatment_by_pest_type, name="treatment-by-pest-type"),
]

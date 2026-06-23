from rest_framework import serializers

from .models import KnowledgeDocument, Treatment


class TreatmentSourceSerializer(serializers.Serializer):
    source = serializers.CharField()
    pest_type = serializers.CharField(allow_blank=True)
    score = serializers.FloatField(allow_null=True)
    excerpt = serializers.CharField()


class TreatmentPlanSerializer(serializers.Serializer):
    """GET /treatment/{pest_type} 响应，不含 treatment_id。"""

    pest_type = serializers.CharField()
    zh_name = serializers.CharField(allow_blank=True, default='')
    recommended_drug = serializers.CharField()
    dosage = serializers.CharField()
    frequency = serializers.CharField()
    safety_tips = serializers.CharField()
    source = serializers.CharField()
    sources = TreatmentSourceSerializer(many=True)


class KnowledgeDocumentSerializer(serializers.ModelSerializer):
    class Meta:
        model = KnowledgeDocument
        fields = ['doc_id', 'title', 'source_label', 'file_size', 'chunk_count', 'created_at']
        read_only_fields = ['doc_id', 'file_size', 'chunk_count', 'created_at']


class TreatmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Treatment
        fields = [
            "treatment_id",
            "pest_type",
            "zh_name",
            "en_name",
            "recommended_drug",
            "dosage",
            "frequency",
            "safety_tips",
            "source",
        ]
        read_only_fields = ["treatment_id"]

    def validate(self, attrs):
        required_fields = [
            "pest_type",
            "recommended_drug",
            "dosage",
            "frequency",
            "safety_tips",
            "source",
        ]
        errors = {}

        for field in required_fields:
            value = attrs.get(field, getattr(self.instance, field, None))
            if value is None or (isinstance(value, str) and not value.strip()):
                errors[field] = "该字段不能为空。"
            elif isinstance(value, str):
                attrs[field] = value.strip()

        if errors:
            raise serializers.ValidationError(errors)

        return attrs

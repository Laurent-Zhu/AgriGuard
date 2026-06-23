from rest_framework import serializers


class HighRiskActionRequestSerializer(serializers.Serializer):
    RISK_LEVEL_CHOICES = ("low", "medium", "high", "critical")

    field_id = serializers.IntegerField(
        required=True,
        error_messages={
            "required": "field_id is required",
            "invalid": "field_id must be a number",
        },
    )
    pest_type = serializers.CharField(
        required=True,
        allow_blank=False,
        trim_whitespace=True,
        error_messages={
            "required": "pest_type is required",
            "blank": "pest_type is required",
        },
    )
    risk_level = serializers.ChoiceField(
        required=True,
        choices=RISK_LEVEL_CHOICES,
        error_messages={
            "required": "risk_level is required",
            "invalid_choice": "risk_level must be one of low, medium, high, critical",
        },
    )
    risk_score = serializers.FloatField(
        required=True,
        error_messages={
            "required": "risk_score is required",
            "invalid": "risk_score must be a number",
        },
    )
    date = serializers.DateField(required=False)
    factors = serializers.ListField(
        child=serializers.CharField(allow_blank=False),
        required=False,
        default=list,
    )

    def validate_risk_score(self, value):
        if value < 0 or value > 100:
            raise serializers.ValidationError("risk_score must be between 0 and 100")
        return value


class RiskPredictionQuerySerializer(serializers.Serializer):
    days = serializers.IntegerField(
        required=False,
        default=7,
        error_messages={
            "invalid": "days must be 7",
        },
    )

    def validate_days(self, value):
        if value != 7:
            raise serializers.ValidationError("days must be 7")
        return value

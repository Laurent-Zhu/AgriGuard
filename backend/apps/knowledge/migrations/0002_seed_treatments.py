from django.db import migrations

SEED_DATA = [
    {
        "pest_type": "稻飞虱",
        "recommended_drug": "吡虫啉",
        "dosage": "按标签推荐剂量兑水喷雾",
        "frequency": "7-10天复查一次",
        "safety_tips": "佩戴防护用品，避开高温时段",
        "source": "《水稻病虫害防治》第3章",
    },
    {
        "pest_type": "棉铃虫",
        "recommended_drug": "甲维盐",
        "dosage": "15-20ml/亩兑水30kg",
        "frequency": "每5-7天喷一次",
        "safety_tips": "避免在花期施药",
        "source": "《棉花综合防治手册》",
    },
    {
        "pest_type": "玉米螟",
        "recommended_drug": "氯虫苯甲酰胺",
        "dosage": "10ml/亩",
        "frequency": "幼虫期施药一次",
        "safety_tips": "远离水源施药",
        "source": "《玉米病虫害图谱》第2章",
    },
]


def seed_treatments(apps, schema_editor):
    Treatment = apps.get_model("knowledge", "Treatment")
    for row in SEED_DATA:
        Treatment.objects.update_or_create(
            pest_type=row["pest_type"],
            defaults={**row, "is_active": True},
        )


def unseed_treatments(apps, schema_editor):
    Treatment = apps.get_model("knowledge", "Treatment")
    Treatment.objects.filter(
        pest_type__in=[row["pest_type"] for row in SEED_DATA]
    ).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("knowledge", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(seed_treatments, unseed_treatments),
    ]

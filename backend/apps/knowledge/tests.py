import os
from datetime import datetime
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.recognition.models import Image, RecognitionResult

from .models import Treatment
from .services import RAGServiceUnavailable, reset_treatment_service

SQLITE_DB = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": ":memory:",
    }
}


class FakeRetriever:
    is_available = True

    def retrieve(self, pest_type):
        return [
            {
                "pest_type": pest_type,
                "text": "稻飞虱是水稻主要害虫。推荐药剂吡虫啉，按标签推荐剂量兑水喷雾，7-10天复查一次。",
                "source": "《水稻病虫害防治》第3章",
                "score": 0.92,
            },
            {
                "pest_type": pest_type,
                "text": "重复来源片段不应在 sources 中重复展示。",
                "source": "《水稻病虫害防治》第3章",
                "score": 0.88,
            },
            {
                "pest_type": pest_type,
                "text": "农业技术推广资料强调安全间隔期和个人防护。",
                "source": "《农业技术推广资料》安全用药节选",
                "score": 0.81,
            },
        ]


class FakeLLM:
    is_available = True

    def generate_treatment(self, pest_type, contexts):
        return {
            "pest_type": pest_type,
            "recommended_drug": "吡虫啉",
            "dosage": "按标签推荐剂量兑水喷雾",
            "frequency": "7-10天复查一次",
            "safety_tips": "佩戴防护用品，避开高温时段",
            "source": contexts[0]["source"],
        }


@override_settings(DATABASES=SQLITE_DB)
class KnowledgeApiTests(TestCase):
    def setUp(self):
        os.environ["USE_MOCK_RAG"] = "true"
        reset_treatment_service()
        self.client = APIClient()
        self.user = User.objects.create_user(username='staff', password='test', is_staff=True)
        self.client.force_authenticate(user=self.user)
        Treatment.objects.all().delete()
        self.payload = {
            "pest_type": "稻飞虱",
            "recommended_drug": "吡虫啉",
            "dosage": "按标签推荐剂量兑水喷雾",
            "frequency": "7-10天复查一次",
            "safety_tips": "佩戴防护用品，避开高温时段",
            "source": "《水稻病虫害防治》第3章",
        }

    def tearDown(self):
        os.environ.pop("USE_MOCK_RAG", None)
        reset_treatment_service()

    def test_create_then_list_treatment(self):
        create_res = self.client.post("/api/v1/knowledge", self.payload, format="json")

        self.assertEqual(create_res.status_code, 201)
        self.assertEqual(create_res.data["code"], "OK")

        list_res = self.client.get("/api/v1/knowledge")

        self.assertEqual(list_res.status_code, 200)
        self.assertEqual(list_res.data["code"], "OK")
        self.assertEqual(list_res.data["data"]["total"], 1)
        self.assertEqual(list_res.data["data"]["items"][0]["pest_type"], "稻飞虱")
        self.assertEqual(list_res.data["data"]["items"][0]["source"], self.payload["source"])

    def test_create_requires_non_empty_fields(self):
        invalid_payload = {**self.payload, "source": ""}

        res = self.client.post("/api/v1/knowledge", invalid_payload, format="json")

        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.data["code"], "VALIDATION_ERROR")
        self.assertIn("source", res.data["data"])

    def test_update_treatment(self):
        treatment = Treatment.objects.create(**self.payload)
        update_payload = {**self.payload, "recommended_drug": "噻虫嗪"}

        res = self.client.put(f"/api/v1/knowledge/{treatment.treatment_id}", update_payload, format="json")

        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data["code"], "OK")
        self.assertEqual(res.data["data"]["recommended_drug"], "噻虫嗪")

    def test_treatment_lookup_returns_source(self):
        Treatment.objects.create(**self.payload)

        res = self.client.get("/api/v1/treatment/稻飞虱")

        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data["code"], "OK")
        self.assertEqual(res.data["data"]["pest_type"], "稻飞虱")
        self.assertEqual(res.data["data"]["source"], self.payload["source"])
        self.assertEqual(len(res.data["data"]["sources"]), 1)
        source = res.data["data"]["sources"][0]
        self.assertEqual(source["source"], self.payload["source"])
        self.assertEqual(source["pest_type"], self.payload["pest_type"])
        self.assertIsNone(source["score"])
        self.assertIn(self.payload["recommended_drug"], source["excerpt"])

    def test_treatment_lookup_ignores_empty_source_record(self):
        Treatment.objects.create(**{**self.payload, "source": ""})

        res = self.client.get("/api/v1/treatment/稻飞虱")

        self.assertEqual(res.status_code, 404)
        self.assertEqual(res.data["code"], "TREATMENT_NOT_FOUND")
        self.assertIsNone(res.data["data"])

    def test_missing_treatment_returns_knowledge_not_found(self):
        res = self.client.put("/api/v1/knowledge/999", self.payload, format="json")

        self.assertEqual(res.status_code, 404)
        self.assertEqual(res.data["code"], "KNOWLEDGE_NOT_FOUND")

    def test_deactivate_hides_from_default_list_and_treatment_lookup(self):
        treatment = Treatment.objects.create(**self.payload)

        delete_res = self.client.delete(f"/api/v1/knowledge/{treatment.treatment_id}")
        list_res = self.client.get("/api/v1/knowledge")
        lookup_res = self.client.get("/api/v1/treatment/稻飞虱")

        self.assertEqual(delete_res.status_code, 200)
        self.assertEqual(delete_res.data["code"], "OK")
        self.assertEqual(list_res.data["data"]["total"], 0)
        self.assertEqual(lookup_res.status_code, 404)
        self.assertEqual(lookup_res.data["code"], "TREATMENT_NOT_FOUND")

    def test_include_inactive_lists_deactivated_treatments(self):
        Treatment.objects.create(**self.payload, is_active=False)

        res = self.client.get("/api/v1/knowledge?include_inactive=true")

        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data["data"]["total"], 1)
        self.assertEqual(res.data["data"]["items"][0]["pest_type"], "稻飞虱")


@override_settings(DATABASES=SQLITE_DB)
class TreatmentApiTests(TestCase):
    MOCK_PLAN = {
        "pest_type": "稻飞虱",
        "recommended_drug": "吡虫啉",
        "dosage": "按标签推荐剂量兑水喷雾",
        "frequency": "7-10天复查一次",
        "safety_tips": "佩戴防护用品，避开高温时段",
        "source": "《水稻病虫害防治》第3章",
    }

    def setUp(self):
        os.environ["USE_MOCK_RAG"] = "true"
        reset_treatment_service()
        self.client = APIClient()
        self.user = User.objects.create_user(username='staff', password='test', is_staff=True)
        self.client.force_authenticate(user=self.user)
        Treatment.objects.all().delete()
        Treatment.objects.create(**self.MOCK_PLAN)

    def tearDown(self):
        os.environ.pop("USE_MOCK_RAG", None)
        reset_treatment_service()

    def test_get_treatment_success_matches_mock_fields(self):
        res = self.client.get("/api/v1/treatment/稻飞虱")

        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertEqual(body["code"], "OK")
        self.assertEqual(body["message"], "success")
        data = body["data"]
        self.assertNotIn("treatment_id", data)
        for key, value in self.MOCK_PLAN.items():
            self.assertEqual(data[key], value)
        self.assertEqual(len(data["sources"]), 1)
        self.assertEqual(data["sources"][0]["source"], self.MOCK_PLAN["source"])
        self.assertIsNone(data["sources"][0]["score"])
        self.assertIn(self.MOCK_PLAN["recommended_drug"], data["sources"][0]["excerpt"])

    @patch("apps.knowledge.services.treatment.get_llm_client", return_value=FakeLLM())
    @patch("apps.knowledge.services.treatment.get_faiss_retriever", return_value=FakeRetriever())
    def test_rag_success_returns_structured_sources(self, _mock_retriever, _mock_llm):
        Treatment.objects.all().delete()

        res = self.client.get("/api/v1/treatment/稻飞虱")

        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertEqual(body["code"], "OK")
        data = body["data"]
        self.assertEqual(data["source"], "《水稻病虫害防治》第3章")
        self.assertEqual(len(data["sources"]), 2)
        self.assertEqual(
            [source["source"] for source in data["sources"]],
            ["《水稻病虫害防治》第3章", "《农业技术推广资料》安全用药节选"],
        )
        self.assertEqual(data["sources"][0]["score"], 0.92)
        self.assertEqual(data["sources"][0]["pest_type"], "稻飞虱")
        self.assertIn("稻飞虱是水稻主要害虫", data["sources"][0]["excerpt"])

    def test_missing_pest_type_returns_treatment_not_found(self):
        res = self.client.get("/api/v1/treatment/蚜虫")

        self.assertEqual(res.status_code, 404)
        self.assertEqual(res.json()["code"], "TREATMENT_NOT_FOUND")

    def test_low_confidence_result_returns_409(self):
        image = Image.objects.create(
            original_filename="test.jpg",
            file_path="/tmp/test.jpg",
            file_size=1024,
        )
        result = RecognitionResult.objects.create(
            image=image,
            pest_type="稻飞虱",
            confidence=0.65,
            recommendation_needed=False,
            manual_review_required=True,
            model_version="yolov8n-pest-v1",
            recognition_time=timezone.make_aware(datetime(2026, 6, 10, 10, 0, 0)),
        )

        res = self.client.get(f"/api/v1/treatment/稻飞虱?result_id={result.pk}")

        self.assertEqual(res.status_code, 409)
        self.assertEqual(res.json()["code"], "LOW_CONFIDENCE_RESULT")

    @patch("apps.knowledge.views.get_treatment_plan", side_effect=RAGServiceUnavailable())
    def test_rag_unavailable_returns_503(self, _mock_plan):
        res = self.client.get("/api/v1/treatment/棉铃虫")

        self.assertEqual(res.status_code, 503)
        self.assertEqual(res.json()["code"], "RAG_SERVICE_UNAVAILABLE")

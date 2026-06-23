import os
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from apps.fields.models import Field
from apps.recognition.models import Image, RecognitionResult
from apps.users.models import UserProfile

from .services.features import build_field_features
from .services.predictor import predict_field_risk
from .services.schemas import WARNING_MOCK_WEATHER, WARNING_NO_HISTORY

User = get_user_model()

SQLITE_DB = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': ':memory:',
    }
}


@override_settings(DATABASES=SQLITE_DB)
class HighRiskActionTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.url = "/api/v1/prediction/high-risk-action/"
        self.payload = {
            "field_id": 1,
            "pest_type": "rice_planthopper",
            "risk_level": "high",
            "risk_score": 72,
            "date": "2026-06-16",
            "factors": ["recent pest density increased"],
        }
        self.manager = User.objects.create_user(username="mgr", password="pass")
        UserProfile.objects.create(user=self.manager, name="经理", role=UserProfile.ROLE_MANAGER)
        self.client.force_authenticate(user=self.manager)

    def post(self, **overrides):
        payload = {**self.payload, **overrides}
        return self.client.post(self.url, payload, format="json")

    def test_unauthenticated_request_is_rejected(self):
        unauthenticated = APIClient()
        response = unauthenticated.post(self.url, self.payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(response.data["code"], "UNAUTHORIZED")

    def test_low_risk_does_not_trigger_action(self):
        response = self.post(risk_level="low", risk_score=20)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["code"], "OK")
        data = response.data["data"]
        self.assertFalse(data["triggered"])
        self.assertEqual(data["action_level"], "none")
        self.assertIsNone(data["task_prefill"])

    def test_medium_risk_does_not_trigger_action(self):
        response = self.post(risk_level="medium", risk_score=55)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["code"], "OK")
        data = response.data["data"]
        self.assertFalse(data["triggered"])
        self.assertEqual(data["action_level"], "none")
        self.assertIsNone(data["task_prefill"])

    def test_high_risk_triggers_suggested_task_prefill(self):
        response = self.post(risk_level="high", risk_score=72)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.data["data"]
        self.assertTrue(data["triggered"])
        self.assertEqual(data["risk_level"], "high")
        self.assertEqual(data["risk_score"], 72)
        self.assertEqual(data["action_level"], "suggest_task")
        self.assertTrue(data["suggestion"])
        self.assertIn("recent pest density increased", data["reasons"])
        self.assertEqual(
            data["task_prefill"],
            {
                "field_id": 1,
                "pest_type": "rice_planthopper",
                "priority": "normal",
                "description": data["task_prefill"]["description"],
            },
        )

    def test_high_risk_uses_urgent_priority_when_score_is_high(self):
        response = self.post(risk_level="high", risk_score=85)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.data["data"]
        self.assertEqual(data["action_level"], "suggest_task")
        self.assertEqual(data["task_prefill"]["priority"], "urgent")

    def test_critical_risk_triggers_urgent_task(self):
        response = self.post(risk_level="critical", risk_score=95)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.data["data"]
        self.assertTrue(data["triggered"])
        self.assertEqual(data["action_level"], "urgent_task")
        self.assertEqual(data["task_prefill"]["priority"], "urgent")

    def test_negative_risk_score_returns_400(self):
        response = self.post(risk_score=-1)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data["code"], "VALIDATION_ERROR")
        self.assertEqual(response.data["message"], "risk_score must be between 0 and 100")
        self.assertIsNone(response.data["data"])

    def test_risk_score_above_100_returns_400(self):
        response = self.post(risk_score=101)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data["code"], "VALIDATION_ERROR")
        self.assertEqual(response.data["message"], "risk_score must be between 0 and 100")
        self.assertIsNone(response.data["data"])

    def test_missing_required_field_returns_400(self):
        payload = self.payload.copy()
        payload.pop("field_id")
        response = self.client.post(self.url, payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data["code"], "VALIDATION_ERROR")
        self.assertEqual(response.data["message"], "field_id is required")
        self.assertIsNone(response.data["data"])

    def test_invalid_risk_level_returns_400(self):
        response = self.post(risk_level="severe")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data["code"], "VALIDATION_ERROR")
        self.assertEqual(response.data["message"], "risk_level must be one of low, medium, high, critical")
        self.assertIsNone(response.data["data"])


class FieldRiskPredictionTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.manager = User.objects.create_user(username="manager01", password="123456")
        UserProfile.objects.create(
            user=self.manager,
            name="王经理",
            role=UserProfile.ROLE_MANAGER,
        )
        self.worker = User.objects.create_user(username="worker01", password="123456")
        UserProfile.objects.create(
            user=self.worker,
            name="李工人",
            role=UserProfile.ROLE_WORKER,
        )
        self.client.force_authenticate(user=self.manager)
        self.field = Field.objects.create(
            field_name="一号水稻田",
            crop_type="水稻",
            location="A 区",
            area_mu=10,
        )
        self.url = f"/api/v1/prediction/{self.field.id}/"

    def seed_result(self, pest_type="稻飞虱", confidence=0.9, days_ago=1):
        image = Image.objects.create(
            original_filename=f"{pest_type}.jpg",
            file_path=f"recognition/{pest_type}.jpg",
            file_size=1024,
            file_hash=f"hash-{pest_type}-{days_ago}",
            uploader_id=1,
            field_id=self.field.id,
            status=Image.STATUS_COMPLETED,
        )
        Image.objects.filter(pk=image.pk).update(
            created_at=timezone.now() - timezone.timedelta(days=days_ago)
        )
        image.refresh_from_db()
        RecognitionResult.objects.create(
            image=image,
            pest_type=pest_type,
            confidence=confidence,
            recommendation_needed=True,
            manual_review_required=False,
            model_version="test-model",
            recognition_time=image.created_at,
        )
        return image

    def test_returns_7_day_prediction(self):
        self.seed_result()

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["code"], "OK")
        data = response.data["data"]
        self.assertEqual(data["field_id"], self.field.id)
        self.assertEqual(data["field_name"], "一号水稻田")
        self.assertEqual(data["days"], 7)
        self.assertEqual(len(data["risk_levels"]), 7)
        self.assertIn(data["trend"], ["上升", "下降", "平稳"])
        self.assertGreaterEqual(len(data["key_factors"]), 1)
        self.assertTrue(data["suggestion"])
        self.assertIsNotNone(data.get("today_weather"))
        self.assertGreaterEqual(len(data.get("weather_daily", [])), 7)

    def test_risk_levels_have_required_shape_and_bounds(self):
        self.seed_result()

        response = self.client.get(self.url)

        for item in response.data["data"]["risk_levels"]:
            self.assertEqual(set(item.keys()), {"date", "risk_level", "score"})
            self.assertIn(item["risk_level"], ["low", "medium", "high", "critical"])
            self.assertGreaterEqual(item["score"], 0)
            self.assertLessEqual(item["score"], 100)

    def test_history_records_affect_prediction(self):
        self.seed_result(pest_type="稻飞虱", confidence=0.95, days_ago=1)
        self.seed_result(pest_type="二化螟", confidence=0.85, days_ago=2)

        response = self.client.get(self.url)

        factors = response.data["data"]["key_factors"]
        self.assertTrue(any("2 条虫害识别记录" in factor for factor in factors))
        self.assertTrue(any("稻飞虱" in factor and "二化螟" in factor for factor in factors))

    def test_no_history_returns_degraded_prediction(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.data["data"]
        self.assertEqual(len(data["risk_levels"]), 7)
        self.assertIn("无历史识别记录，已返回降级预测结果。", data["data_warnings"])
        self.assertTrue(any("无历史识别记录" in factor for factor in data["key_factors"]))

    def test_missing_field_returns_404(self):
        response = self.client.get("/api/v1/prediction/99999/")

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(response.data, {
            "code": "FIELD_NOT_FOUND",
            "message": "field not found",
            "data": None,
        })

    def test_invalid_days_returns_400(self):
        response = self.client.get(self.url, {"days": 3})

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data["code"], "INVALID_ARGUMENT")
        self.assertEqual(response.data["message"], "days must be 7")
        self.assertIsNone(response.data["data"])

    def test_non_numeric_days_returns_400(self):
        response = self.client.get(self.url, {"days": "abc"})

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data["code"], "INVALID_ARGUMENT")
        self.assertEqual(response.data["message"], "days must be 7")
        self.assertIsNone(response.data["data"])

    def test_high_and_critical_risk_mapping(self):
        for index in range(4):
            self.seed_result(pest_type=f"虫害{index}", confidence=0.98, days_ago=index)

        response = self.client.get(self.url)

        levels = {item["risk_level"] for item in response.data["data"]["risk_levels"]}
        self.assertTrue(levels & {"high", "critical"})

    def test_request_without_trailing_slash_resolves_via_append_slash(self):
        """前端 getPrediction 走 /prediction/{id}（无尾斜杠），需经 APPEND_SLASH 跳转命中 /{id}/。"""
        self.seed_result()
        url_no_slash = f"/api/v1/prediction/{self.field.id}"

        response = self.client.get(url_no_slash, follow=True)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["code"], "OK")
        data = response.data["data"]
        self.assertEqual(data["field_id"], self.field.id)
        self.assertEqual(len(data["risk_levels"]), 7)
        for key in ("trend", "key_factors", "suggestion", "data_warnings", "today_weather", "weather_daily"):
            self.assertIn(key, data)

    def test_returns_today_weather(self):
        self.seed_result()

        response = self.client.get(self.url)

        today_weather = response.data["data"]["today_weather"]
        self.assertIsNotNone(today_weather)
        self.assertEqual(
            set(today_weather.keys()),
            {"date", "temp_avg", "humidity", "rainfall_mm", "source"},
        )
        self.assertGreaterEqual(len(response.data["data"]["weather_daily"]), 7)

    def test_score_is_self_consistent_with_risk_level(self):
        """契约约束：score(0-100) 与 risk_level 须自洽（<30 low / 30-60 medium / 60-80 high / >80 critical）。"""
        self.seed_result()
        # 允许 ±1 的边界容差，吸收引擎 0-1 分 ×100 取整后的边界舍入误差。
        bands = {
            "low": (0, 31),
            "medium": (29, 61),
            "high": (59, 81),
            "critical": (79, 100),
        }

        response = self.client.get(self.url)

        for item in response.data["data"]["risk_levels"]:
            low_bound, high_bound = bands[item["risk_level"]]
            self.assertGreaterEqual(item["score"], low_bound, item)
            self.assertLessEqual(item["score"], high_bound, item)

    def test_degraded_prediction_never_leaks_none_risk_level(self):
        """无历史降级时，接口层不得把引擎的 'none' 透出给前端（riskLevelMap 仅认四级）。"""
        response = self.client.get(self.url)

        risk_levels = response.data["data"]["risk_levels"]
        self.assertEqual(len(risk_levels), 7)
        for item in risk_levels:
            self.assertIn(item["risk_level"], ["low", "medium", "high", "critical"])
        self.assertTrue(response.data["data"]["data_warnings"])

    def test_unauthenticated_returns_401(self):
        self.client.force_authenticate(user=None)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(response.data["code"], "UNAUTHORIZED")
        self.assertIsNone(response.data["data"])

    def test_worker_returns_403(self):
        self.client.force_authenticate(user=self.worker)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(response.data, {
            "code": "FORBIDDEN",
            "message": "permission denied",
            "data": None,
        })

    @patch("apps.prediction.services.weather.use_mock_weather", return_value=False)
    @patch("apps.prediction.services.weather._fetch_open_meteo", side_effect=RuntimeError("api down"))
    @patch("apps.prediction.services.weather._resolve_coordinates", return_value=(30.5, 114.3))
    def test_weather_missing_still_returns_prediction(self, *_mocks):
        self.seed_result()

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["code"], "OK")
        data = response.data["data"]
        self.assertEqual(len(data["risk_levels"]), 7)
        self.assertTrue(any("气象" in warning for warning in data["data_warnings"]))


class PredictFieldRiskServiceTests(TestCase):
    def setUp(self):
        os.environ["USE_MOCK_WEATHER"] = "true"
        self.field = Field.objects.create(
            field_name="试验田",
            crop_type="水稻",
            location="武汉",
            area_mu=8,
        )

    def tearDown(self):
        os.environ.pop("USE_MOCK_WEATHER", None)

    def seed_result(self, pest_type="蚜虫", confidence=0.88, days_ago=1):
        image = Image.objects.create(
            original_filename=f"{pest_type}.jpg",
            file_path=f"recognition/{pest_type}.jpg",
            file_size=512,
            file_hash=f"svc-{pest_type}-{days_ago}",
            uploader_id=1,
            field_id=self.field.id,
            status=Image.STATUS_COMPLETED,
        )
        Image.objects.filter(pk=image.pk).update(
            created_at=timezone.now() - timezone.timedelta(days=days_ago)
        )
        image.refresh_from_db()
        RecognitionResult.objects.create(
            image=image,
            pest_type=pest_type,
            confidence=confidence,
            recommendation_needed=False,
            manual_review_required=False,
            model_version="test-model",
            recognition_time=image.created_at,
        )

    def test_predict_field_risk_normal_flow(self):
        self.seed_result(pest_type="蚜虫", confidence=0.92, days_ago=1)
        self.seed_result(pest_type="稻飞虱", confidence=0.9, days_ago=3)

        result = predict_field_risk(self.field.id, days=7)

        self.assertEqual(result["field_id"], self.field.id)
        self.assertEqual(result["days"], 7)
        self.assertEqual(len(result["risk_levels"]), 7)
        self.assertIn(result["trend"], ["rising", "stable", "declining"])
        self.assertGreaterEqual(len(result["key_factors"]), 1)
        self.assertTrue(any("_ratio=" in factor for factor in result["key_factors"]))
        self.assertIn(WARNING_MOCK_WEATHER, result["data_warnings"])
        for item in result["risk_levels"]:
            self.assertIn(item["risk_level"], ["low", "medium", "high", "critical"])
            self.assertGreaterEqual(item["score"], 0.0)
            self.assertLessEqual(item["score"], 1.0)

    def test_predict_field_risk_no_history(self):
        result = predict_field_risk(self.field.id, days=7)

        self.assertEqual(len(result["risk_levels"]), 7)
        self.assertTrue(all(item["risk_level"] == "none" for item in result["risk_levels"]))
        self.assertTrue(all(item["score"] == 0.0 for item in result["risk_levels"]))
        self.assertIn(WARNING_NO_HISTORY, result["data_warnings"])
        self.assertIsNone(result["suggestion"])

    @patch("apps.prediction.services.weather.use_mock_weather", return_value=False)
    @patch("apps.prediction.services.weather._fetch_open_meteo", side_effect=RuntimeError("api down"))
    @patch("apps.prediction.services.weather._resolve_coordinates", return_value=(30.5, 114.3))
    def test_weather_degrades_without_crashing(self, *_mocks):
        self.seed_result()

        result = predict_field_risk(self.field.id, days=7)

        self.assertEqual(len(result["risk_levels"]), 7)
        warnings = result["data_warnings"] or []
        self.assertTrue(any("气象" in warning for warning in warnings))

    def test_feature_aggregation_accuracy(self):
        self.seed_result(pest_type="蚜虫", confidence=0.8, days_ago=1)
        self.seed_result(pest_type="蚜虫", confidence=0.9, days_ago=2)
        self.seed_result(pest_type="稻飞虱", confidence=0.7, days_ago=4)

        features = build_field_features(self.field.id)

        self.assertFalse(features["empty"])
        self.assertEqual(features["recognition_count"], 3)
        self.assertEqual(features["pest_freq"]["蚜虫"], 2)
        self.assertEqual(features["pest_freq"]["稻飞虱"], 1)
        self.assertAlmostEqual(features["pest_ratio"]["蚜虫"], 2 / 3, places=3)
        self.assertAlmostEqual(features["avg_confidence"], (0.8 + 0.9 + 0.7) / 3, places=3)
        self.assertEqual(features["active_days"], 3)
        self.assertLessEqual(features["days_since_last"], 1)

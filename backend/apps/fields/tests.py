from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from apps.tasks.models import Task
from apps.users.models import UserProfile

from .models import Field

SQLITE_DB = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": ":memory:",
    }
}

VALID_PAYLOAD = {
    "field_name": "一号水稻田",
    "crop_type": "水稻",
    "location": "东区一块",
    "area_mu": 12.5,
}


@override_settings(DATABASES=SQLITE_DB)
class FieldApiTests(TestCase):
    """地块 CRUD 接口测试（FieldViewSet）"""

    def setUp(self):
        self.client = APIClient()
        self.base_url = "/api/v1/fields/"
        self.user = User.objects.create_user(username='manager', password='test', is_staff=True)
        self.client.force_authenticate(user=self.user)

    # ── helpers ──────────────────────────────────────────────────────────

    def _create(self, payload=None):
        return self.client.post(self.base_url, payload or VALID_PAYLOAD, format="json")

    @staticmethod
    def _ok(response, status=200):
        assert response.status_code == status
        body = response.json()
        assert body["code"] == "OK"
        assert body["message"] == "success"
        return body["data"]

    # ── POST / create ────────────────────────────────────────────────────

    def test_create_field_success(self):
        """POST 必填字段 + 可选字段 → 201 + field_id"""
        data = self._ok(self._create(), status=201)
        self.assertIn("field_id", data)
        self.assertEqual(data["field_name"], VALID_PAYLOAD["field_name"])
        self.assertEqual(data["crop_type"], VALID_PAYLOAD["crop_type"])
        self.assertEqual(data["location"], VALID_PAYLOAD["location"])
        self.assertEqual(data["area_mu"], VALID_PAYLOAD["area_mu"])

    def test_create_field_minimal(self):
        """POST 仅必填字段 field_name → 201"""
        resp = self.client.post(
            self.base_url,
            {"field_name": "最小地块"},
            format="json",
        )
        data = self._ok(resp, status=201)
        self.assertEqual(data["field_name"], "最小地块")
        self.assertEqual(data["crop_type"], "")
        self.assertEqual(data["location"], "")
        self.assertIsNone(data["area_mu"])

    def test_create_field_missing_name(self):
        """POST 缺少 field_name → 400"""
        resp = self.client.post(
            self.base_url,
            {"crop_type": "水稻"},
            format="json",
        )
        self.assertEqual(resp.status_code, 400)
        body = resp.json()
        self.assertEqual(body["code"], "VALIDATION_ERROR")

    def test_create_field_empty_name(self):
        """POST field_name 为空字符串 → 400"""
        resp = self.client.post(
            self.base_url,
            {"field_name": ""},
            format="json",
        )
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json()["code"], "VALIDATION_ERROR")

    # ── GET list ─────────────────────────────────────────────────────────

    def test_list_fields_empty(self):
        """无数据时 GET 列表 → 200 + 空列表"""
        data = self._ok(self.client.get(self.base_url))
        self.assertEqual(data["total"], 0)
        self.assertEqual(data["items"], [])
        self.assertEqual(data["page"], 1)
        self.assertIn("page_size", data)

    def test_list_fields(self):
        """有数据时 GET 列表 → 200 + 分页结构"""
        self._create()
        self._create({"field_name": "二号棉花田"})

        data = self._ok(self.client.get(self.base_url))
        self.assertGreaterEqual(data["total"], 2)
        self.assertGreaterEqual(len(data["items"]), 2)
        item = data["items"][0]
        self.assertIn("field_id", item)
        self.assertIn("field_name", item)
        self.assertIn("crop_type", item)
        self.assertIn("location", item)
        self.assertIn("area_mu", item)

    def test_list_fields_pagination(self):
        """GET 带 page / page_size → 分页正确"""
        for i in range(5):
            self._create({"field_name": f"地块{i}"})

        resp = self.client.get(f"{self.base_url}?page=1&page_size=2")
        data = self._ok(resp)
        self.assertEqual(data["page"], 1)
        self.assertEqual(data["page_size"], 2)
        self.assertEqual(len(data["items"]), 2)
        self.assertEqual(data["total"], 5)

    # ── GET detail ───────────────────────────────────────────────────────

    def test_retrieve_field(self):
        """GET /{id}/ → 200 + 地块详情"""
        created = self._ok(self._create(), status=201)
        field_id = created["field_id"]

        data = self._ok(self.client.get(f"{self.base_url}{field_id}/"))
        self.assertEqual(data["field_id"], field_id)
        self.assertEqual(data["field_name"], VALID_PAYLOAD["field_name"])

    def test_retrieve_field_not_found(self):
        """GET 不存在的 id → 404"""
        resp = self.client.get(f"{self.base_url}99999/")
        self.assertEqual(resp.status_code, 404)
        self.assertEqual(resp.json()["code"], "NOT_FOUND")

    # ── PUT update ───────────────────────────────────────────────────────

    def test_update_field_success(self):
        """PUT /{id}/ 全量更新 → 200"""
        created = self._ok(self._create(), status=201)
        field_id = created["field_id"]

        update = {**VALID_PAYLOAD, "field_name": "更新水稻田", "area_mu": 20.0}
        data = self._ok(
            self.client.put(f"{self.base_url}{field_id}/", update, format="json")
        )
        self.assertEqual(data["field_name"], "更新水稻田")
        self.assertEqual(data["area_mu"], 20.0)
        self.assertEqual(data["field_id"], field_id)

    def test_update_field_not_found(self):
        """PUT 不存在的 id → 404"""
        resp = self.client.put(
            f"{self.base_url}99999/",
            VALID_PAYLOAD,
            format="json",
        )
        self.assertEqual(resp.status_code, 404)
        self.assertEqual(resp.json()["code"], "NOT_FOUND")

    def test_update_field_invalid_data(self):
        """PUT area_mu 为非数字 → 400"""
        created = self._ok(self._create(), status=201)
        field_id = created["field_id"]

        resp = self.client.put(
            f"{self.base_url}{field_id}/",
            {**VALID_PAYLOAD, "area_mu": "abc"},
            format="json",
        )
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json()["code"], "VALIDATION_ERROR")

    # ── DELETE / disable / enable ────────────────────────────────────────

    def test_disable_field_without_tasks(self):
        created = self._ok(self._create(), status=201)
        field_id = created["field_id"]

        resp = self.client.patch(f"{self.base_url}{field_id}/disable/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["code"], "OK")
        self.assertEqual(resp.json()["message"], "地块已停用")

        field = Field.objects.get(id=field_id)
        self.assertEqual(field.status, Field.STATUS_DISABLED)

    def test_enable_disabled_field(self):
        created = self._ok(self._create(), status=201)
        field_id = created["field_id"]
        Field.objects.filter(id=field_id).update(status=Field.STATUS_DISABLED)

        resp = self.client.patch(f"{self.base_url}{field_id}/enable/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["code"], "OK")
        self.assertEqual(resp.json()["message"], "地块已启用")
        self.assertEqual(Field.objects.get(id=field_id).status, Field.STATUS_ACTIVE)

    def test_disable_field_rejects_when_open_tasks_exist(self):
        created = self._ok(self._create(), status=201)
        field_id = created["field_id"]
        field = Field.objects.get(id=field_id)
        Task.objects.create(
            field=field,
            pest_type='稻飞虱',
            priority=Task.PRIORITY_NORMAL,
            status=Task.STATUS_ASSIGNED,
            created_by=self.user,
        )

        resp = self.client.patch(f"{self.base_url}{field_id}/disable/")
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json()["code"], "FIELD_HAS_ACTIVE_TASKS")
        self.assertEqual(Field.objects.get(id=field_id).status, Field.STATUS_ACTIVE)

    def test_disable_field_allows_when_only_completed_tasks_exist(self):
        created = self._ok(self._create(), status=201)
        field_id = created["field_id"]
        field = Field.objects.get(id=field_id)
        Task.objects.create(
            field=field,
            pest_type='稻飞虱',
            priority=Task.PRIORITY_NORMAL,
            status=Task.STATUS_COMPLETED,
            created_by=self.user,
        )

        resp = self.client.patch(f"{self.base_url}{field_id}/disable/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["code"], "OK")
        self.assertEqual(Field.objects.get(id=field_id).status, Field.STATUS_DISABLED)

    def test_list_defaults_to_active_fields_only(self):
        active = self._ok(self._create(), status=201)
        disabled_field = Field.objects.create(
            field_name='停用地块',
            crop_type='玉米',
            status=Field.STATUS_DISABLED,
        )

        data = self._ok(self.client.get(self.base_url))
        field_ids = {item["field_id"] for item in data["items"]}
        self.assertIn(active["field_id"], field_ids)
        self.assertNotIn(disabled_field.id, field_ids)

    def test_list_status_all_includes_disabled_fields(self):
        active = self._ok(self._create(), status=201)
        disabled_field = Field.objects.create(
            field_name='停用地块',
            crop_type='玉米',
            status=Field.STATUS_DISABLED,
        )

        data = self._ok(self.client.get(f"{self.base_url}?status=all"))
        field_ids = {item["field_id"] for item in data["items"]}
        self.assertIn(active["field_id"], field_ids)
        self.assertIn(disabled_field.id, field_ids)

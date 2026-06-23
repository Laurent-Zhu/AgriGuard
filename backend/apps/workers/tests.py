from django.contrib.auth.models import User
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.fields.models import Field
from apps.logs.models import Log
from apps.tasks.models import Task
from apps.users.models import UserProfile

from .models import Worker


VALID_PAYLOAD = {
    "username": "worker_new",
    "password": "123456",
    "name": "李四",
    "skill_tags": ["水稻", "棉花"],
    "status": "idle",
    "area": "东区",
}


class WorkerApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.base_url = "/api/v1/workers/"
        self.manager = self._create_user(
            "manager01",
            role=UserProfile.ROLE_MANAGER,
            name="王经理",
        )
        self.client.force_authenticate(user=self.manager)

    def _create(self, payload=None):
        return self.client.post(self.base_url, payload or VALID_PAYLOAD, format="json")

    def _login_token(self, username="manager01", password="123456"):
        response = self.client.post(
            "/api/auth/login/",
            {"username": username, "password": password},
            format="json",
        )
        return response.data["data"]["token"]

    def _auth_as_manager(self):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {self._login_token()}")

    def _create_user(
        self,
        username,
        role=UserProfile.ROLE_WORKER,
        name="李四",
        profile_status=UserProfile.STATUS_ACTIVE,
        is_active=True,
    ):
        user = User.objects.create_user(
            username=username,
            password="123456",
            is_active=is_active,
        )
        UserProfile.objects.create(
            user=user,
            name=name,
            role=role,
            status=profile_status,
        )
        return user

    @staticmethod
    def _ok(response, status=200):
        assert response.status_code == status
        body = response.json()
        assert body["code"] == "OK"
        assert body["message"] == "success"
        return body["data"]

    def test_create_worker_creates_login_account_profile_and_archive(self):
        data = self._ok(self._create(), status=201)

        self.assertIn("worker_id", data)
        self.assertIn("user_id", data)
        self.assertEqual(data["username"], VALID_PAYLOAD["username"])
        self.assertEqual(data["name"], VALID_PAYLOAD["name"])
        self.assertEqual(data["skill_tags"], VALID_PAYLOAD["skill_tags"])
        self.assertEqual(data["status"], VALID_PAYLOAD["status"])
        self.assertEqual(data["area"], VALID_PAYLOAD["area"])
        self.assertEqual(data["active_tasks"], 0)
        self.assertEqual(data["role"], UserProfile.ROLE_WORKER)
        self.assertEqual(data["profile_status"], UserProfile.STATUS_ACTIVE)

        user = User.objects.get(id=data["user_id"])
        self.assertEqual(user.username, VALID_PAYLOAD["username"])
        self.assertTrue(user.check_password(VALID_PAYLOAD["password"]))
        self.assertEqual(user.profile.name, VALID_PAYLOAD["name"])
        self.assertEqual(user.profile.role, UserProfile.ROLE_WORKER)

        worker = Worker.objects.get(id=data["worker_id"])
        self.assertEqual(worker.user_id, user.id)
        self.assertEqual(worker.name, VALID_PAYLOAD["name"])

    def test_create_worker_requires_account_fields_and_valid_worker_fields(self):
        missing_username = self.client.post(
            self.base_url,
            {k: v for k, v in VALID_PAYLOAD.items() if k != "username"},
            format="json",
        )
        self.assertEqual(missing_username.status_code, 400)
        self.assertEqual(missing_username.json()["code"], "VALIDATION_ERROR")

        missing_password = self.client.post(
            self.base_url,
            {k: v for k, v in VALID_PAYLOAD.items() if k != "password"},
            format="json",
        )
        self.assertEqual(missing_password.status_code, 400)
        self.assertEqual(missing_password.json()["code"], "VALIDATION_ERROR")

        bad_status = self.client.post(
            self.base_url,
            {**VALID_PAYLOAD, "username": "bad_status", "status": "unknown"},
            format="json",
        )
        self.assertEqual(bad_status.status_code, 400)
        self.assertEqual(bad_status.json()["code"], "VALIDATION_ERROR")

        bad_tags = self.client.post(
            self.base_url,
            {**VALID_PAYLOAD, "username": "bad_tags", "skill_tags": "水稻,棉花"},
            format="json",
        )
        self.assertEqual(bad_tags.status_code, 400)
        self.assertEqual(bad_tags.json()["code"], "VALIDATION_ERROR")

    def test_create_worker_rejects_duplicate_username(self):
        self._create_user("worker_new")

        response = self._create()

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["code"], "VALIDATION_ERROR")
        self.assertIn("username", response.json()["message"])

    def test_list_workers_returns_only_assignable_active_workers(self):
        created = self._ok(self._create(), status=201)
        legacy = Worker.objects.create(
            name="历史档案",
            skill_tags=["玉米"],
            status="offline",
            area="西区",
        )

        data = self._ok(self.client.get(self.base_url))
        items = data["items"]

        self.assertEqual(data["total"], 1)
        by_worker_id = {item["worker_id"]: item for item in items}
        self.assertIn(created["worker_id"], by_worker_id)
        self.assertNotIn(legacy.id, by_worker_id)
        self.assertEqual(by_worker_id[created["worker_id"]]["user_id"], created["user_id"])
        self.assertEqual(by_worker_id[created["worker_id"]]["username"], "worker_new")

    def test_list_workers_excludes_disabled_inactive_and_non_worker_users(self):
        active_worker = self._create_user("active_worker")
        disabled_profile_user = self._create_user(
            "disabled_profile_worker",
            profile_status=UserProfile.STATUS_DISABLED,
        )
        inactive_user = self._create_user("inactive_worker", is_active=False)
        farmer_user = self._create_user("farmer_as_worker", role=UserProfile.ROLE_FARMER)

        users = [active_worker, disabled_profile_user, inactive_user, farmer_user]
        workers = []
        for user in users:
            workers.append(Worker.objects.create(
                user=user,
                name=user.profile.name,
                skill_tags=["rice"],
                status="idle",
                area="North",
            ))

        data = self._ok(self.client.get(self.base_url))
        user_ids = {item["user_id"] for item in data["items"]}
        worker_ids = {item["worker_id"] for item in data["items"]}

        self.assertIn(active_worker.id, user_ids)
        self.assertIn(workers[0].id, worker_ids)
        self.assertNotIn(disabled_profile_user.id, user_ids)
        self.assertNotIn(inactive_user.id, user_ids)
        self.assertNotIn(farmer_user.id, user_ids)

    def test_retrieve_update_and_delete_use_worker_id_not_user_id(self):
        self._create_user("preexisting_manager", role=UserProfile.ROLE_MANAGER, name="王经理")
        created = self._ok(self._create(), status=201)
        worker_id = created["worker_id"]
        user_id = created["user_id"]

        detail = self._ok(self.client.get(f"{self.base_url}{worker_id}/"))
        self.assertEqual(detail["worker_id"], worker_id)
        self.assertEqual(detail["user_id"], user_id)

        update = {
            "name": "李四改名",
            "skill_tags": ["玉米"],
            "status": "busy",
            "area": "西区",
        }
        updated = self._ok(self.client.put(f"{self.base_url}{worker_id}/", update, format="json"))
        self.assertEqual(updated["worker_id"], worker_id)
        self.assertEqual(updated["user_id"], user_id)
        self.assertEqual(updated["name"], "李四改名")
        self.assertEqual(updated["status"], "busy")
        self.assertEqual(updated["area"], "西区")

        worker = Worker.objects.get(id=worker_id)
        self.assertEqual(worker.status, "busy")
        self.assertEqual(worker.user.profile.name, "李四改名")

        wrong_id = user_id if user_id != worker_id else user_id + 1000
        if wrong_id != worker_id:
            not_found = self.client.put(f"{self.base_url}{wrong_id}/", update, format="json")
            self.assertEqual(not_found.status_code, 404)
            self.assertEqual(not_found.json()["code"], "NOT_FOUND")

        delete_resp = self.client.delete(f"{self.base_url}{worker_id}/")
        self.assertEqual(delete_resp.status_code, 200)
        self.assertEqual(delete_resp.json()["code"], "OK")
        self.assertFalse(Worker.objects.filter(id=worker_id).exists())

        user = User.objects.get(id=user_id)
        self.assertFalse(user.is_active)
        user.profile.refresh_from_db()
        self.assertEqual(user.profile.status, UserProfile.STATUS_DISABLED)

    def test_delete_worker_rejects_when_active_tasks_exist(self):
        created = self._ok(self._create(), status=201)
        worker_id = created["worker_id"]
        field = Field.objects.create(
            field_name="一号水稻田",
            crop_type="水稻",
            location="东区",
            area_mu=12.5,
        )
        worker_user = User.objects.get(id=created["user_id"])
        Task.objects.create(
            field=field,
            pest_type="稻飞虱",
            priority=Task.PRIORITY_NORMAL,
            status=Task.STATUS_ASSIGNED,
            worker=worker_user,
            created_by=self.manager,
        )

        delete_resp = self.client.delete(f"{self.base_url}{worker_id}/")
        self.assertEqual(delete_resp.status_code, 400)
        self.assertEqual(delete_resp.json()["code"], "WORKER_HAS_ACTIVE_TASKS")
        self.assertIn("进行中的任务", delete_resp.json()["message"])
        self.assertTrue(Worker.objects.filter(id=worker_id).exists())
        worker_user.refresh_from_db()
        self.assertTrue(worker_user.is_active)
        self.assertEqual(worker_user.profile.status, UserProfile.STATUS_ACTIVE)

    def test_delete_worker_rejects_when_not_idle(self):
        created = self._ok(self._create(), status=201)
        worker_id = created["worker_id"]
        self._ok(
            self.client.put(
                f"{self.base_url}{worker_id}/",
                {
                    "name": created["name"],
                    "skill_tags": created["skill_tags"],
                    "status": "busy",
                    "area": created["area"],
                },
                format="json",
            )
        )

        delete_resp = self.client.delete(f"{self.base_url}{worker_id}/")
        self.assertEqual(delete_resp.status_code, 400)
        self.assertEqual(delete_resp.json()["code"], "WORKER_NOT_IDLE")
        self.assertTrue(Worker.objects.filter(id=worker_id).exists())

    def test_delete_idle_worker_succeeds_with_operation_logs(self):
        created = self._ok(self._create(), status=201)
        worker_id = created["worker_id"]
        field = Field.objects.create(
            field_name="一号水稻田",
            crop_type="水稻",
            location="东区",
            area_mu=12.5,
        )
        worker_user = User.objects.get(id=created["user_id"])
        worker = Worker.objects.get(id=worker_id)
        task = Task.objects.create(
            field=field,
            pest_type="稻飞虱",
            priority=Task.PRIORITY_NORMAL,
            status=Task.STATUS_COMPLETED,
            worker=worker_user,
            created_by=self.manager,
        )
        Log.objects.create(
            task=task,
            worker=worker,
            worker_name=worker.name,
            field=field,
            pest_type="稻飞虱",
            operation_time=timezone.now(),
            drug_used="吡虫啉",
            dosage_actual="10ml/亩",
            photos=["https://example.com/photo.jpg"],
        )

        delete_resp = self.client.delete(f"{self.base_url}{worker_id}/")
        self.assertEqual(delete_resp.status_code, 200)
        self.assertEqual(delete_resp.json()["code"], "OK")
        self.assertFalse(Worker.objects.filter(id=worker_id).exists())

        log = Log.objects.get(task=task)
        self.assertIsNone(log.worker_id)
        self.assertEqual(log.worker_name, worker.name)
        worker_user.refresh_from_db()
        self.assertFalse(worker_user.is_active)

    def test_list_reflects_updated_status(self):
        created = self._ok(self._create(), status=201)

        self._ok(
            self.client.put(
                f"{self.base_url}{created['worker_id']}/",
                {
                    "name": created["name"],
                    "skill_tags": created["skill_tags"],
                    "status": "offline",
                    "area": created["area"],
                },
                format="json",
            )
        )

        data = self._ok(self.client.get(self.base_url))
        item = next(i for i in data["items"] if i["worker_id"] == created["worker_id"])
        self.assertEqual(item["status"], "offline")

    def test_active_tasks_counts_open_tasks_for_bound_worker(self):
        created = self._ok(self._create(), status=201)
        field = Field.objects.create(
            field_name="一号水稻田",
            crop_type="水稻",
            location="东区",
            area_mu=12.5,
        )
        worker_user = User.objects.get(id=created["user_id"])
        Task.objects.create(
            field=field,
            pest_type="稻飞虱",
            priority=Task.PRIORITY_NORMAL,
            status=Task.STATUS_ASSIGNED,
            worker=worker_user,
            created_by=self.manager,
        )
        Task.objects.create(
            field=field,
            pest_type="棉铃虫",
            priority=Task.PRIORITY_NORMAL,
            status=Task.STATUS_COMPLETED,
            worker=worker_user,
            created_by=self.manager,
        )

        data = self._ok(self.client.get(self.base_url))
        item = next(i for i in data["items"] if i["worker_id"] == created["worker_id"])
        self.assertEqual(item["active_tasks"], 1)

    def test_retrieve_and_update_worker_not_found(self):
        detail = self.client.get(f"{self.base_url}99999/")
        self.assertEqual(detail.status_code, 404)
        self.assertEqual(detail.json()["code"], "NOT_FOUND")

        update = self.client.put(
            f"{self.base_url}99999/",
            {"name": "不存在", "skill_tags": [], "status": "idle", "area": ""},
            format="json",
        )
        self.assertEqual(update.status_code, 404)
        self.assertEqual(update.json()["code"], "NOT_FOUND")

    def test_manager_can_create_account_for_orphan_worker(self):
        orphan = Worker.objects.create(
            name="演示工人",
            skill_tags=["水稻"],
            status="busy",
            area="东区",
        )
        self._auth_as_manager()

        response = self.client.post(
            f"{self.base_url}{orphan.id}/account/",
            {"username": "worker_demo", "password": "654321"},
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["code"], "OK")
        data = response.json()["data"]
        self.assertEqual(data["username"], "worker_demo")
        self.assertIsNotNone(data["user_id"])

        orphan.refresh_from_db()
        self.assertIsNotNone(orphan.user_id)
        self.assertEqual(orphan.user.username, "worker_demo")
        self.assertTrue(orphan.user.check_password("654321"))
        self.assertEqual(orphan.user.profile.role, UserProfile.ROLE_WORKER)
        self.assertEqual(orphan.user.profile.status, UserProfile.STATUS_ACTIVE)
        self.assertEqual(orphan.user.profile.name, orphan.name)

    def test_manager_cannot_create_account_for_bound_worker(self):
        created = self._ok(self._create(), status=201)
        self._auth_as_manager()

        response = self.client.post(
            f"{self.base_url}{created['worker_id']}/account/",
            {"username": "another_worker", "password": "123456"},
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["code"], 400)
        self.assertIn("worker", response.json()["message"])

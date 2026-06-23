import shutil
import tempfile
from datetime import datetime, timedelta, timezone as dt_timezone
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from apps.fields.models import Field
from apps.logs.models import Log
from apps.users.models import UserProfile
from apps.workers.models import Worker

from .models import Task


SQLITE_DB = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': ':memory:',
    }
}


def make_test_image(name='test.png'):
    png_bytes = (
        b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR'
        b'\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02'
        b'\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDAT'
        b'\x08\xd7c\xf8\xcf\xc0\x00\x00\x03\x01\x01'
        b'\x00\xc9\xfe\x92\xef\x00\x00\x00\x00IEND\xaeB`\x82'
    )
    return SimpleUploadedFile(name, png_bytes, content_type='image/png')


def make_large_test_image(name='large.png'):
    return SimpleUploadedFile(
        name,
        b'\x89PNG\r\n\x1a\n' + (b'0' * (5 * 1024 * 1024 + 1)),
        content_type='image/png',
    )


def make_invalid_test_file(name='test.gif'):
    return SimpleUploadedFile(name, b'GIF89a', content_type='image/gif')


@override_settings(DATABASES=SQLITE_DB)
class TaskCompleteApiTests(TestCase):
    def setUp(self):
        self.media_root = tempfile.mkdtemp()
        self.settings_override = override_settings(MEDIA_ROOT=self.media_root)
        self.settings_override.enable()
        self.user_roles = {}
        self.user_role_patcher = patch(
            'apps.tasks.views.user_role',
            side_effect=self._mock_user_role,
        )
        self.user_role_patcher.start()
        self.disabled_user_patcher = patch(
            'apps.tasks.views.is_disabled_user',
            return_value=False,
        )
        self.disabled_user_patcher.start()

        self.client = APIClient()
        self.field = Field.objects.create(
            field_name='Field One',
            crop_type='Rice',
            location='North',
            area_mu=12.5,
        )
        self.manager = self.create_user('manager01', UserProfile.ROLE_MANAGER)
        self.worker_user = self.create_user('worker01', UserProfile.ROLE_WORKER)
        self.worker2 = self.create_user('worker02', UserProfile.ROLE_WORKER)
        self.worker_profile = Worker.objects.create(
            name='Worker One',
            skill_tags=['rice'],
            area='North',
            user=self.worker_user,
        )

    def tearDown(self):
        self.disabled_user_patcher.stop()
        self.user_role_patcher.stop()
        self.settings_override.disable()
        shutil.rmtree(self.media_root, ignore_errors=True)

    def _mock_user_role(self, user):
        return self.user_roles.get(user.id, '')

    def create_user(self, username, role):
        user = User.objects.create_user(username=username, password='123456')
        self.user_roles[user.id] = role
        return user

    def auth_as(self, user):
        self.client.force_authenticate(user=user)

    def create_in_progress_task(self, **overrides):
        return Task.objects.create(
            field=self.field,
            pest_type='rice_planthopper',
            priority=Task.PRIORITY_NORMAL,
            status=Task.STATUS_IN_PROGRESS,
            worker=overrides.get('worker', self.worker_user),
            created_by=self.manager,
            note='handle soon',
            version=overrides.get('version', 0),
        )

    def complete_url(self, task_id):
        return f'/api/v1/tasks/{task_id}/status'

    def complete_payload(self, photos, **overrides):
        payload = {
            'action': 'complete',
            'drug_used': 'chlorantraniliprole',
            'dosage_actual': '10ml/mu',
            'note': 'done',
            'version': 0,
        }
        payload.update(overrides)
        payload['photos'] = photos
        return payload

    def test_complete_success_with_five_photos(self):
        task = self.create_in_progress_task()
        photos = [make_test_image(f'photo{i}.png') for i in range(5)]
        self.auth_as(self.worker_user)

        response = self.client.put(
            self.complete_url(task.id),
            self.complete_payload(photos),
            format='multipart',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['code'], 'OK')
        self.assertEqual(response.data['data']['task_id'], task.id)
        self.assertEqual(response.data['data']['status'], Task.STATUS_COMPLETED)
        self.assertIsNotNone(response.data['data']['log_id'])
        self.assertIsNotNone(response.data['data']['updated_at'])

        task.refresh_from_db()
        self.assertEqual(task.status, Task.STATUS_COMPLETED)
        self.assertEqual(task.version, 1)
        self.worker_profile.refresh_from_db()
        self.assertEqual(self.worker_profile.status, 'idle')

        log = Log.objects.get(id=response.data['data']['log_id'])
        self.assertEqual(log.task_id, task.id)
        self.assertEqual(log.worker_id, self.worker_profile.id)
        self.assertEqual(len(log.photos), 5)

    def test_complete_success_with_one_photo(self):
        task = self.create_in_progress_task()
        self.auth_as(self.worker_user)

        response = self.client.put(
            self.complete_url(task.id),
            self.complete_payload([make_test_image()]),
            format='multipart',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['data']['status'], Task.STATUS_COMPLETED)
        self.assertEqual(len(Log.objects.get(id=response.data['data']['log_id']).photos), 1)

    def test_complete_requires_photos(self):
        task = self.create_in_progress_task()
        self.auth_as(self.worker_user)

        response = self.client.put(
            self.complete_url(task.id),
            {
                'action': 'complete',
                'drug_used': 'chlorantraniliprole',
                'dosage_actual': '10ml/mu',
                'version': 0,
            },
            format='multipart',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data['code'], 'PHOTO_REQUIRED')

    def test_complete_rejects_more_than_five_photos(self):
        task = self.create_in_progress_task()
        self.auth_as(self.worker_user)

        response = self.client.put(
            self.complete_url(task.id),
            self.complete_payload([make_test_image(f'photo{i}.png') for i in range(6)]),
            format='multipart',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data['code'], 'INVALID_PHOTOS')

    def test_complete_rejects_unsupported_media_type(self):
        task = self.create_in_progress_task()
        self.auth_as(self.worker_user)

        response = self.client.put(
            self.complete_url(task.id),
            self.complete_payload([make_invalid_test_file()]),
            format='multipart',
        )

        self.assertEqual(response.status_code, status.HTTP_415_UNSUPPORTED_MEDIA_TYPE)
        self.assertEqual(response.data['code'], 'UNSUPPORTED_MEDIA_TYPE')

    def test_complete_rejects_file_too_large(self):
        task = self.create_in_progress_task()
        self.auth_as(self.worker_user)

        response = self.client.put(
            self.complete_url(task.id),
            self.complete_payload([make_large_test_image()]),
            format='multipart',
        )

        self.assertEqual(response.status_code, status.HTTP_413_REQUEST_ENTITY_TOO_LARGE)
        self.assertEqual(response.data['code'], 'FILE_TOO_LARGE')

    def test_complete_rejects_unassigned_worker(self):
        task = self.create_in_progress_task()
        self.auth_as(self.worker2)

        response = self.client.put(
            self.complete_url(task.id),
            self.complete_payload([make_test_image()]),
            format='multipart',
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(response.data['code'], 'FORBIDDEN')

    def test_complete_rejects_non_in_progress_status(self):
        task = self.create_in_progress_task()
        task.status = Task.STATUS_ASSIGNED
        task.save(update_fields=['status'])
        self.auth_as(self.worker_user)

        response = self.client.put(
            self.complete_url(task.id),
            self.complete_payload([make_test_image()]),
            format='multipart',
        )

        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)
        self.assertEqual(response.data['code'], 'TASK_STATE_CONFLICT')

    def test_complete_rejects_version_conflict(self):
        task = self.create_in_progress_task(version=1)
        self.auth_as(self.worker_user)

        response = self.client.put(
            self.complete_url(task.id),
            self.complete_payload([make_test_image()], version=0),
            format='multipart',
        )

        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)
        self.assertEqual(response.data['code'], 'VERSION_CONFLICT')

    @patch('apps.tasks.services.complete.Task.objects.filter')
    def test_complete_concurrent_version_conflict(self, mock_filter):
        task = self.create_in_progress_task()
        mock_filter.return_value.update.return_value = 0
        self.auth_as(self.worker_user)

        response = self.client.put(
            self.complete_url(task.id),
            self.complete_payload([make_test_image()]),
            format='multipart',
        )

        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)
        self.assertEqual(response.data['code'], 'VERSION_CONFLICT')

    def test_complete_task_end_to_end_after_confirm_and_start(self):
        task = Task.objects.create(
            field=self.field,
            pest_type='rice_planthopper',
            priority=Task.PRIORITY_NORMAL,
            status=Task.STATUS_ASSIGNED,
            worker=self.worker_user,
            created_by=self.manager,
            note='handle soon',
            version=1,
        )
        self.auth_as(self.worker_user)

        response = self.client.put(
            self.complete_url(task.id),
            {'action': 'confirm', 'note': '', 'version': 1},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['data']['status'], Task.STATUS_CONFIRMED)
        self.assertEqual(response.data['data']['version'], 2)

        response = self.client.put(
            self.complete_url(task.id),
            {'action': 'start', 'note': '', 'version': 2},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['data']['status'], Task.STATUS_IN_PROGRESS)
        self.assertEqual(response.data['data']['version'], 3)

        response = self.client.put(
            self.complete_url(task.id),
            self.complete_payload([make_test_image()], version=3),
            format='multipart',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['data']['status'], Task.STATUS_COMPLETED)
        self.assertIsNotNone(response.data['data']['log_id'])

        log = Log.objects.get(id=response.data['data']['log_id'])
        self.assertEqual(log.task_id, task.id)
        self.assertEqual(log.worker_id, self.worker_profile.id)

    def test_repeat_complete_does_not_create_duplicate_log(self):
        task = self.create_in_progress_task(version=1)
        self.auth_as(self.worker_user)

        response = self.client.put(
            self.complete_url(task.id),
            self.complete_payload([make_test_image()], version=1),
            format='multipart',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        first_log_id = response.data['data']['log_id']
        self.assertEqual(Log.objects.filter(task_id=task.id).count(), 1)

        response = self.client.put(
            self.complete_url(task.id),
            self.complete_payload([make_test_image()], version=2),
            format='multipart',
        )
        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)
        self.assertEqual(response.data['code'], 'TASK_STATE_CONFLICT')
        self.assertEqual(Log.objects.filter(task_id=task.id).count(), 1)
        self.assertEqual(Log.objects.get(task_id=task.id).id, first_log_id)

    def test_complete_log_visible_via_get_logs_api(self):
        """P0-2: 完成任务后日志通过 GET /logs 可见，且关键字段与任务数据一致。"""
        task = self.create_in_progress_task()
        self.auth_as(self.worker_user)

        response = self.client.put(
            self.complete_url(task.id),
            self.complete_payload(
                [make_test_image()],
                drug_used='吡虫啉',
                dosage_actual='10ml/亩',
                note='喷雾作业完成',
            ),
            format='multipart',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        log_id = response.data['data']['log_id']

        self.auth_as(self.manager)
        list_response = self.client.get('/api/v1/logs')
        self.assertEqual(list_response.status_code, 200)
        body = list_response.json()
        self.assertEqual(body['data']['total'], 1)
        item = body['data']['items'][0]
        self.assertEqual(item['log_id'], log_id)
        self.assertEqual(item['task_id'], task.id)
        self.assertEqual(item['field_name'], self.field.field_name)
        self.assertEqual(item['worker_name'], self.worker_profile.name)
        self.assertEqual(item['pest_type'], task.pest_type)
        self.assertEqual(item['drug_used'], '吡虫啉')
        self.assertEqual(item['dosage_actual'], '10ml/亩')
        self.assertEqual(item['note'], '喷雾作业完成')
        self.assertEqual(len(item['photos']), 1)

    def test_complete_without_photos_log_not_created(self):
        """P1-4: 未上传照片时任务完成失败，数据库中不产生日志记录（原子性）。"""
        task = self.create_in_progress_task()
        self.auth_as(self.worker_user)

        response = self.client.put(
            self.complete_url(task.id),
            {
                'action': 'complete',
                'drug_used': 'chlorantraniliprole',
                'dosage_actual': '10ml/mu',
                'version': 0,
            },
            format='multipart',
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data['code'], 'PHOTO_REQUIRED')
        self.assertEqual(Log.objects.filter(task_id=task.id).count(), 0)

    def test_complete_log_operation_time_is_auto_filled(self):
        """P2-5: operation_time 由系统在完成时自动写入，时间在操作前后 5 秒内。"""
        task = self.create_in_progress_task()
        self.auth_as(self.worker_user)

        before = timezone.now()
        response = self.client.put(
            self.complete_url(task.id),
            self.complete_payload([make_test_image()]),
            format='multipart',
        )
        after = timezone.now()

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        log = Log.objects.get(id=response.data['data']['log_id'])
        self.assertGreaterEqual(log.operation_time, before - timedelta(seconds=5))
        self.assertLessEqual(log.operation_time, after + timedelta(seconds=5))

    def test_complete_log_field_matches_task(self):
        """P2-7: 日志的 field_id 与任务绑定的地块一致。"""
        task = self.create_in_progress_task()
        self.auth_as(self.worker_user)

        response = self.client.put(
            self.complete_url(task.id),
            self.complete_payload([make_test_image()]),
            format='multipart',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        log = Log.objects.get(id=response.data['data']['log_id'])
        self.assertEqual(log.field_id, task.field_id)


@override_settings(DATABASES=SQLITE_DB)
class TaskApiTests(TestCase):
    def setUp(self):
        self._ensure_userprofile_columns()
        self.client = APIClient()
        self.field = Field.objects.create(
            field_name='Field One',
            crop_type='Rice',
            location='North',
            area_mu=12.5,
        )
        self.manager = self.create_user('manager01', UserProfile.ROLE_MANAGER, 'Manager One')
        self.admin01 = User.objects.create_user(username='admin01', password='123456', is_staff=True)
        self.worker = self.create_user('worker01', UserProfile.ROLE_WORKER, 'Worker One')
        self.worker2 = self.create_user('worker02', UserProfile.ROLE_WORKER, 'Worker Two')
        self.farmer = self.create_user('farmer01', UserProfile.ROLE_FARMER, 'Farmer One')

    @staticmethod
    def _ensure_userprofile_columns():
        """Workaround for migration 0002 bug on SQLite:
        SeparatedDatabaseAndState with schema_editor.add_field() drops
        previously-added columns.  We add the missing columns via raw SQL.
        """
        from django.db import connection
        if connection.vendor != 'sqlite':
            return
        with connection.cursor() as cursor:
            cursor.execute('PRAGMA table_info(users_userprofile)')
            existing = {row[1] for row in cursor.fetchall()}
            missing_sql = [
                ("phone", "ALTER TABLE users_userprofile ADD COLUMN phone varchar(20) NOT NULL DEFAULT ''"),
                ("status", "ALTER TABLE users_userprofile ADD COLUMN status varchar(16) NOT NULL DEFAULT 'active'"),
                ("created_at", "ALTER TABLE users_userprofile ADD COLUMN created_at datetime NOT NULL DEFAULT (datetime('now'))"),
            ]
            for col_name, sql in missing_sql:
                if col_name not in existing:
                    cursor.execute(sql)

    def create_user(self, username, role, name):
        user = User.objects.create_user(username=username, password='123456')
        UserProfile.objects.create(user=user, name=name, role=role)
        return user

    def auth_as(self, user):
        self.client.force_authenticate(user=user)

    def task_payload(self, **overrides):
        payload = {
            'field_id': self.field.id,
            'result_id': 1,
            'pest_type': 'rice_planthopper',
            'priority': Task.PRIORITY_NORMAL,
            'note': 'please handle soon',
        }
        payload.update(overrides)
        return payload

    def create_task(self, **overrides):
        payload = self.task_payload(**overrides)
        return Task.objects.create(
            field_id=payload['field_id'],
            result_id=payload.get('result_id'),
            pest_type=payload['pest_type'],
            priority=payload['priority'],
            status=overrides.get('status', Task.STATUS_PENDING),
            worker=overrides.get('worker'),
            created_by=self.manager,
            pesticide_name=payload.get('pesticide_name', ''),
            treatment_requirement=payload.get('treatment_requirement', ''),
            deadline=payload.get('deadline'),
            note=payload.get('note', ''),
            version=overrides.get('version', 1),
        )

    def test_manager_can_create_pending_task_without_worker(self):
        self.auth_as(self.manager)

        response = self.client.post('/api/v1/tasks', self.task_payload(), format='json')

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['code'], 'OK')
        self.assertEqual(response.data['data']['status'], Task.STATUS_PENDING)
        self.assertIsNone(response.data['data']['worker'])

        task = Task.objects.get(id=response.data['data']['task_id'])
        self.assertEqual(task.created_by, self.manager)

    def test_manager_can_create_task_with_extra_fields(self):
        self.auth_as(self.manager)
        payload = self.task_payload(
            pesticide_name='imidacloprid',
            treatment_requirement='spray evenly before sunset',
            deadline='2026-06-15T10:30:00Z',
        )

        response = self.client.post('/api/v1/tasks', payload, format='json')

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        data = response.data['data']
        self.assertEqual(data['pesticide_name'], 'imidacloprid')
        self.assertEqual(data['treatment_requirement'], 'spray evenly before sunset')
        self.assertEqual(data['deadline'], '2026-06-15T18:30:00+08:00')

        task = Task.objects.get(id=data['task_id'])
        self.assertEqual(task.pesticide_name, 'imidacloprid')
        self.assertEqual(task.treatment_requirement, 'spray evenly before sunset')
        self.assertEqual(task.deadline, datetime(2026, 6, 15, 10, 30, tzinfo=dt_timezone.utc))

    def test_manager_can_create_task_without_extra_fields_defaults(self):
        self.auth_as(self.manager)

        response = self.client.post('/api/v1/tasks', self.task_payload(), format='json')

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        data = response.data['data']
        self.assertEqual(data['pesticide_name'], '')
        self.assertEqual(data['treatment_requirement'], '')
        self.assertIsNone(data['deadline'])

        task = Task.objects.get(id=data['task_id'])
        self.assertEqual(task.pesticide_name, '')
        self.assertEqual(task.treatment_requirement, '')
        self.assertIsNone(task.deadline)

    def test_create_task_rejects_invalid_deadline(self):
        self.auth_as(self.manager)

        response = self.client.post(
            '/api/v1/tasks',
            self.task_payload(deadline='not-a-date'),
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data['code'], 'VALIDATION_ERROR')
        self.assertIn('deadline', response.data['message'])

    def test_manager_can_create_assigned_task_with_worker(self):
        self.auth_as(self.manager)

        response = self.client.post(
            '/api/v1/tasks',
            self.task_payload(worker_id=self.worker.id),
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['data']['status'], Task.STATUS_ASSIGNED)
        self.assertEqual(
            response.data['data']['worker'],
            {
                'user_id': self.worker.id,
                'name': 'Worker One',
            },
        )
        self.assertFalse(Worker.objects.filter(user_id=self.worker.id).exists())

    def test_create_assigned_task_updates_worker_archive_status_to_busy(self):
        Worker.objects.create(
            name='Worker One',
            skill_tags=['rice'],
            status='idle',
            area='North',
            user=self.worker,
        )
        self.auth_as(self.manager)

        response = self.client.post(
            '/api/v1/tasks',
            self.task_payload(worker_id=self.worker.id),
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Worker.objects.get(user_id=self.worker.id).status, 'busy')

    def test_staff_admin01_is_treated_as_manager_for_create(self):
        self.auth_as(self.admin01)

        response = self.client.post('/api/v1/tasks', self.task_payload(), format='json')

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        task = Task.objects.get(id=response.data['data']['task_id'])
        self.assertEqual(task.created_by, self.admin01)

    def test_farmer_and_worker_cannot_create_task(self):
        for user in [self.farmer, self.worker]:
            self.client.force_authenticate(user=None)
            self.auth_as(user)

            response = self.client.post('/api/v1/tasks', self.task_payload(), format='json')

            self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
            self.assertEqual(response.data['code'], 'FORBIDDEN')

    def test_anonymous_user_gets_401_when_creating_task(self):
        response = self.client.post('/api/v1/tasks', self.task_payload(), format='json')

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(response.data['code'], 'UNAUTHORIZED')

    def test_create_task_requires_field_pest_type_and_priority(self):
        self.auth_as(self.manager)

        for field in ['field_id', 'pest_type', 'priority']:
            payload = self.task_payload()
            payload.pop(field)

            response = self.client.post('/api/v1/tasks', payload, format='json')

            self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
            self.assertEqual(response.data['code'], 'VALIDATION_ERROR')

    def test_create_task_rejects_missing_field(self):
        self.auth_as(self.manager)

        response = self.client.post(
            '/api/v1/tasks',
            self.task_payload(field_id=99999),
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data['code'], 'VALIDATION_ERROR')
        self.assertIn('field_id', response.data['message'])

    def test_create_task_rejects_missing_worker(self):
        self.auth_as(self.manager)

        response = self.client.post(
            '/api/v1/tasks',
            self.task_payload(worker_id=99999),
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data['code'], 'VALIDATION_ERROR')
        self.assertIn('worker_id', response.data['message'])

    def test_create_task_rejects_non_worker_assignee(self):
        self.auth_as(self.manager)

        response = self.client.post(
            '/api/v1/tasks',
            self.task_payload(worker_id=self.farmer.id),
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data['code'], 'VALIDATION_ERROR')

    def test_create_task_rejects_disabled_profile_worker(self):
        disabled_worker = self.create_user(
            'disabled_profile_worker',
            UserProfile.ROLE_WORKER,
            'Disabled Profile Worker',
        )
        disabled_worker.profile.status = UserProfile.STATUS_DISABLED
        disabled_worker.profile.save(update_fields=['status'])
        self.auth_as(self.manager)

        response = self.client.post(
            '/api/v1/tasks',
            self.task_payload(worker_id=disabled_worker.id),
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data['code'], 'VALIDATION_ERROR')
        self.assertIn('worker_id', response.data['message'])

    def test_create_task_rejects_inactive_worker(self):
        inactive_worker = self.create_user(
            'inactive_worker',
            UserProfile.ROLE_WORKER,
            'Inactive Worker',
        )
        inactive_worker.is_active = False
        inactive_worker.save(update_fields=['is_active'])
        self.auth_as(self.manager)

        response = self.client.post(
            '/api/v1/tasks',
            self.task_payload(worker_id=inactive_worker.id),
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data['code'], 'VALIDATION_ERROR')
        self.assertIn('worker_id', response.data['message'])

    def test_duplicate_open_task_is_rejected(self):
        self.create_task(status=Task.STATUS_PENDING)
        self.auth_as(self.manager)

        response = self.client.post('/api/v1/tasks', self.task_payload(), format='json')

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data['code'], 'DUPLICATE_TASK')

    def test_closed_tasks_do_not_block_duplicate_creation(self):
        self.auth_as(self.manager)

        for closed_status in [Task.STATUS_COMPLETED, Task.STATUS_REJECTED, Task.STATUS_CANCELLED]:
            Task.objects.all().delete()
            self.create_task(status=closed_status)

            response = self.client.post('/api/v1/tasks', self.task_payload(), format='json')

            self.assertEqual(response.status_code, status.HTTP_201_CREATED)

    def test_manager_can_list_all_tasks(self):
        task_a = self.create_task(
            pest_type='pest_a',
            worker=self.worker,
            status=Task.STATUS_ASSIGNED,
            pesticide_name='abamectin',
            treatment_requirement='avoid windy hours',
            deadline=datetime(2026, 6, 15, 10, 30, tzinfo=dt_timezone.utc),
        )
        self.create_task(pest_type='pest_b', worker=self.worker2, status=Task.STATUS_ASSIGNED)
        self.auth_as(self.manager)

        response = self.client.get('/api/v1/tasks')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['data']['total'], 2)
        self.assertEqual(len(response.data['data']['items']), 2)
        task_item = next(item for item in response.data['data']['items'] if item['task_id'] == task_a.id)
        self.assertEqual(task_item['pesticide_name'], 'abamectin')
        self.assertEqual(task_item['treatment_requirement'], 'avoid windy hours')
        self.assertEqual(task_item['deadline'], '2026-06-15T18:30:00+08:00')

    def test_worker_can_only_list_assigned_tasks(self):
        own_task = self.create_task(pest_type='pest_a', worker=self.worker, status=Task.STATUS_ASSIGNED)
        self.create_task(pest_type='pest_b', worker=self.worker2, status=Task.STATUS_ASSIGNED)
        self.auth_as(self.worker)

        response = self.client.get('/api/v1/tasks')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['data']['total'], 1)
        self.assertEqual(len(response.data['data']['items']), 1)
        self.assertEqual(response.data['data']['items'][0]['task_id'], own_task.id)

    def test_farmer_cannot_list_tasks(self):
        self.auth_as(self.farmer)

        response = self.client.get('/api/v1/tasks')

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(response.data['code'], 'FORBIDDEN')

    def test_manager_can_view_task_detail(self):
        task = self.create_task(
            worker=self.worker,
            status=Task.STATUS_ASSIGNED,
            pesticide_name='abamectin',
            treatment_requirement='wear protection',
            deadline=datetime(2026, 6, 15, 10, 30, tzinfo=dt_timezone.utc),
        )
        self.auth_as(self.manager)

        response = self.client.get(f'/api/v1/tasks/{task.id}')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['data']['task_id'], task.id)
        self.assertEqual(response.data['data']['field']['field_id'], self.field.id)
        self.assertEqual(response.data['data']['pesticide_name'], 'abamectin')
        self.assertEqual(response.data['data']['treatment_requirement'], 'wear protection')
        self.assertEqual(response.data['data']['deadline'], '2026-06-15T18:30:00+08:00')

    def test_assigned_worker_can_view_own_task_detail(self):
        task = self.create_task(
            worker=self.worker,
            status=Task.STATUS_ASSIGNED,
            pesticide_name='abamectin',
            treatment_requirement='finish before rain',
            deadline=datetime(2026, 6, 15, 10, 30, tzinfo=dt_timezone.utc),
        )
        self.auth_as(self.worker)

        response = self.client.get(f'/api/v1/tasks/{task.id}')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['data']['worker']['user_id'], self.worker.id)
        self.assertEqual(response.data['data']['pesticide_name'], 'abamectin')
        self.assertEqual(response.data['data']['treatment_requirement'], 'finish before rain')
        self.assertEqual(response.data['data']['deadline'], '2026-06-15T18:30:00+08:00')

    def test_unassigned_worker_cannot_view_other_task_detail(self):
        task = self.create_task(worker=self.worker, status=Task.STATUS_ASSIGNED)
        self.auth_as(self.worker2)

        response = self.client.get(f'/api/v1/tasks/{task.id}')

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(response.data['code'], 'FORBIDDEN')

    def test_farmer_cannot_view_task_detail(self):
        task = self.create_task()
        self.auth_as(self.farmer)

        response = self.client.get(f'/api/v1/tasks/{task.id}')

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_anonymous_user_gets_401_when_viewing_task_detail(self):
        task = self.create_task()

        response = self.client.get(f'/api/v1/tasks/{task.id}')

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(response.data['code'], 'UNAUTHORIZED')

    def test_worker_can_patch_confirmed_for_assigned_own_task(self):
        task = self.create_task(worker=self.worker, status=Task.STATUS_ASSIGNED)
        self.auth_as(self.worker)

        response = self.client.patch(
            f'/api/v1/tasks/{task.id}/status',
            {'status': Task.STATUS_CONFIRMED},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['code'], 'OK')
        self.assertEqual(response.data['data']['task_id'], task.id)
        self.assertEqual(response.data['data']['status'], Task.STATUS_CONFIRMED)

        task.refresh_from_db()
        self.assertEqual(task.status, Task.STATUS_CONFIRMED)

    def test_worker_can_patch_rejected_for_assigned_own_task(self):
        task = self.create_task(worker=self.worker, status=Task.STATUS_ASSIGNED)
        self.auth_as(self.worker)

        response = self.client.patch(
            f'/api/v1/tasks/{task.id}/status',
            {'status': Task.STATUS_REJECTED, 'note': '人手不足，无法接单'},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['code'], 'OK')
        self.assertEqual(response.data['data']['task_id'], task.id)
        self.assertEqual(response.data['data']['status'], Task.STATUS_REJECTED)

        task.refresh_from_db()
        self.assertEqual(task.status, Task.STATUS_REJECTED)

    def test_other_worker_cannot_patch_task_status(self):
        task = self.create_task(worker=self.worker, status=Task.STATUS_ASSIGNED)
        self.auth_as(self.worker2)

        response = self.client.patch(
            f'/api/v1/tasks/{task.id}/status',
            {'status': Task.STATUS_CONFIRMED},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(response.data['code'], 'FORBIDDEN')

    def test_manager_cannot_patch_worker_task_status(self):
        task = self.create_task(worker=self.worker, status=Task.STATUS_ASSIGNED)
        self.auth_as(self.manager)

        response = self.client.patch(
            f'/api/v1/tasks/{task.id}/status',
            {'status': Task.STATUS_CONFIRMED},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(response.data['code'], 'FORBIDDEN')

    def test_farmer_cannot_patch_worker_task_status(self):
        task = self.create_task(worker=self.worker, status=Task.STATUS_ASSIGNED)
        self.auth_as(self.farmer)

        response = self.client.patch(
            f'/api/v1/tasks/{task.id}/status',
            {'status': Task.STATUS_CONFIRMED},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(response.data['code'], 'FORBIDDEN')

    def test_patch_status_requires_assigned_task(self):
        for current_status in [
            Task.STATUS_PENDING,
            Task.STATUS_CONFIRMED,
            Task.STATUS_REJECTED,
            Task.STATUS_COMPLETED,
        ]:
            task = self.create_task(
                pest_type=f'pest_{current_status}',
                worker=self.worker,
                status=current_status,
            )
            self.auth_as(self.worker)

            response = self.client.patch(
                f'/api/v1/tasks/{task.id}/status',
                {'status': Task.STATUS_CONFIRMED},
                format='json',
            )

            self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
            self.assertEqual(response.data['code'], 'VALIDATION_ERROR')

            task.refresh_from_db()
            self.assertEqual(task.status, current_status)

    def test_patch_status_rejects_invalid_status_value(self):
        task = self.create_task(worker=self.worker, status=Task.STATUS_ASSIGNED)
        self.auth_as(self.worker)

        response = self.client.patch(
            f'/api/v1/tasks/{task.id}/status',
            {'status': Task.STATUS_IN_PROGRESS},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data['code'], 'VALIDATION_ERROR')
        self.assertIn('status', response.data['message'])

        task.refresh_from_db()
        self.assertEqual(task.status, Task.STATUS_ASSIGNED)

    def test_patch_status_returns_404_for_missing_task(self):
        self.auth_as(self.worker)

        response = self.client.patch(
            '/api/v1/tasks/999999/status',
            {'status': Task.STATUS_CONFIRMED},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(response.data['code'], 'NOT_FOUND')

    def test_anonymous_user_gets_401_when_patching_task_status(self):
        task = self.create_task(worker=self.worker, status=Task.STATUS_ASSIGNED)

        response = self.client.patch(
            f'/api/v1/tasks/{task.id}/status',
            {'status': Task.STATUS_CONFIRMED},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(response.data['code'], 'UNAUTHORIZED')

    def test_worker_can_confirm_assigned_own_task(self):
        task = self.create_task(worker=self.worker, status=Task.STATUS_ASSIGNED)
        self.auth_as(self.worker)

        response = self.client.put(
            f'/api/v1/tasks/{task.id}/status',
            {'action': 'confirm', 'note': '', 'version': 1},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['code'], 'OK')
        self.assertEqual(response.data['data']['task_id'], task.id)
        self.assertEqual(response.data['data']['status'], Task.STATUS_CONFIRMED)
        self.assertEqual(response.data['data']['version'], 2)
        self.assertIn('updated_at', response.data['data'])

        task.refresh_from_db()
        self.assertEqual(task.status, Task.STATUS_CONFIRMED)
        self.assertEqual(task.version, 2)

    def test_worker_can_reject_assigned_own_task_with_reason(self):
        task = self.create_task(worker=self.worker, status=Task.STATUS_ASSIGNED, note='')
        self.auth_as(self.worker)

        response = self.client.put(
            f'/api/v1/tasks/{task.id}/status',
            {'action': 'reject', 'note': 'already overloaded', 'version': 1},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['data']['status'], Task.STATUS_REJECTED)
        self.assertEqual(response.data['data']['version'], 2)

        task.refresh_from_db()
        self.assertEqual(task.status, Task.STATUS_REJECTED)
        self.assertEqual(task.note, 'already overloaded')
        self.assertEqual(task.version, 2)

    def test_worker_can_reject_confirmed_own_task_with_reason(self):
        task = self.create_task(worker=self.worker, status=Task.STATUS_CONFIRMED, note='')
        self.auth_as(self.worker)

        response = self.client.put(
            f'/api/v1/tasks/{task.id}/status',
            {'action': 'reject', 'note': 'cannot arrive today', 'version': 1},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['data']['status'], Task.STATUS_REJECTED)
        self.assertEqual(response.data['data']['version'], 2)

        task.refresh_from_db()
        self.assertEqual(task.status, Task.STATUS_REJECTED)
        self.assertEqual(task.note, 'cannot arrive today')
        self.assertEqual(task.version, 2)

    def test_reject_requires_reason(self):
        task = self.create_task(worker=self.worker, status=Task.STATUS_ASSIGNED)
        self.auth_as(self.worker)

        response = self.client.put(
            f'/api/v1/tasks/{task.id}/status',
            {'action': 'reject', 'note': '   ', 'version': 1},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data['code'], 'VALIDATION_ERROR')
        self.assertIn('note', response.data['message'])

        task.refresh_from_db()
        self.assertEqual(task.status, Task.STATUS_ASSIGNED)

    def test_status_update_requires_version_field(self):
        task = self.create_task(worker=self.worker, status=Task.STATUS_ASSIGNED)
        self.auth_as(self.worker)

        response = self.client.put(
            f'/api/v1/tasks/{task.id}/status',
            {'action': 'confirm', 'note': ''},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data['code'], 'VALIDATION_ERROR')
        self.assertIn('version', response.data['message'])

    def test_status_update_rejects_version_conflict(self):
        task = self.create_task(worker=self.worker, status=Task.STATUS_ASSIGNED, version=2)
        self.auth_as(self.worker)

        response = self.client.put(
            f'/api/v1/tasks/{task.id}/status',
            {'action': 'confirm', 'note': '', 'version': 1},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)
        self.assertEqual(response.data['code'], 'VERSION_CONFLICT')

        task.refresh_from_db()
        self.assertEqual(task.status, Task.STATUS_ASSIGNED)
        self.assertEqual(task.version, 2)

    def test_worker_cannot_update_other_workers_task(self):
        task = self.create_task(worker=self.worker, status=Task.STATUS_ASSIGNED)
        self.auth_as(self.worker2)

        response = self.client.put(
            f'/api/v1/tasks/{task.id}/status',
            {'action': 'confirm', 'note': '', 'version': 1},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(response.data['code'], 'FORBIDDEN')

    def test_manager_cannot_use_worker_only_status_actions(self):
        task = self.create_task(worker=self.worker, status=Task.STATUS_ASSIGNED)
        self.auth_as(self.manager)

        response = self.client.put(
            f'/api/v1/tasks/{task.id}/status',
            {'action': 'confirm', 'note': '', 'version': 1},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data['code'], 'VALIDATION_ERROR')
        self.assertIn('unsupported manager action', response.data['message'])

    def test_manager_can_reassign_rejected_task(self):
        task = self.create_task(worker=self.worker, status=Task.STATUS_REJECTED, version=1)
        self.auth_as(self.manager)

        response = self.client.put(
            f'/api/v1/tasks/{task.id}/status',
            {
                'action': 'reassign',
                'worker_id': self.worker2.id,
                'note': 'assign to backup worker',
                'version': 1,
            },
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['data']['status'], Task.STATUS_ASSIGNED)
        self.assertEqual(response.data['data']['version'], 2)
        self.assertEqual(response.data['data']['worker']['user_id'], self.worker2.id)

        task.refresh_from_db()
        self.assertEqual(task.status, Task.STATUS_ASSIGNED)
        self.assertEqual(task.worker_id, self.worker2.id)
        self.assertEqual(task.note, 'assign to backup worker')
        self.assertEqual(task.version, 2)

    def test_manager_cannot_reassign_rejected_task_to_original_worker(self):
        task = self.create_task(worker=self.worker, status=Task.STATUS_REJECTED, version=1)
        self.auth_as(self.manager)

        response = self.client.put(
            f'/api/v1/tasks/{task.id}/status',
            {
                'action': 'reassign',
                'worker_id': self.worker.id,
                'note': 'try original worker again',
                'version': 1,
            },
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data['code'], 'VALIDATION_ERROR')
        self.assertIn('worker_id', response.data['message'])

        task.refresh_from_db()
        self.assertEqual(task.status, Task.STATUS_REJECTED)
        self.assertEqual(task.worker_id, self.worker.id)
        self.assertEqual(task.version, 1)

    def test_manager_reassign_rejects_non_worker_user(self):
        task = self.create_task(worker=None, status=Task.STATUS_PENDING, version=1)
        self.auth_as(self.manager)

        response = self.client.put(
            f'/api/v1/tasks/{task.id}/status',
            {'action': 'reassign', 'worker_id': self.farmer.id, 'version': 1},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data['code'], 'VALIDATION_ERROR')
        self.assertIn('worker_id', response.data['message'])

    def test_manager_reassign_rejects_version_conflict(self):
        task = self.create_task(worker=self.worker, status=Task.STATUS_REJECTED, version=2)
        self.auth_as(self.manager)

        response = self.client.put(
            f'/api/v1/tasks/{task.id}/status',
            {'action': 'reassign', 'worker_id': self.worker2.id, 'version': 1},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)
        self.assertEqual(response.data['code'], 'VERSION_CONFLICT')

        task.refresh_from_db()
        self.assertEqual(task.worker_id, self.worker.id)
        self.assertEqual(task.version, 2)

    def test_manager_can_reassign_pending_task(self):
        task = self.create_task(worker=None, status=Task.STATUS_PENDING, version=1)
        self.auth_as(self.manager)

        response = self.client.put(
            f'/api/v1/tasks/{task.id}/status',
            {
                'action': 'reassign',
                'worker_id': self.worker2.id,
                'note': 'assign pending task',
                'version': 1,
            },
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['data']['status'], Task.STATUS_ASSIGNED)
        self.assertEqual(response.data['data']['version'], 2)
        self.assertEqual(response.data['data']['worker']['user_id'], self.worker2.id)

        task.refresh_from_db()
        self.assertEqual(task.status, Task.STATUS_ASSIGNED)
        self.assertEqual(task.worker_id, self.worker2.id)
        self.assertEqual(task.note, 'assign pending task')
        self.assertEqual(task.version, 2)

    def test_manager_can_reassign_cancelled_task(self):
        task = self.create_task(worker=self.worker, status=Task.STATUS_CANCELLED, version=1)
        self.auth_as(self.manager)

        response = self.client.put(
            f'/api/v1/tasks/{task.id}/status',
            {
                'action': 'reassign',
                'worker_id': self.worker2.id,
                'note': 'reassign cancelled task',
                'version': 1,
            },
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['data']['status'], Task.STATUS_ASSIGNED)
        self.assertEqual(response.data['data']['version'], 2)
        self.assertEqual(response.data['data']['worker']['user_id'], self.worker2.id)

        task.refresh_from_db()
        self.assertEqual(task.status, Task.STATUS_ASSIGNED)
        self.assertEqual(task.worker_id, self.worker2.id)
        self.assertEqual(task.note, 'reassign cancelled task')
        self.assertEqual(task.version, 2)

    def test_manager_reassign_requires_worker_id(self):
        task = self.create_task(worker=None, status=Task.STATUS_PENDING, version=1)
        self.auth_as(self.manager)

        response = self.client.put(
            f'/api/v1/tasks/{task.id}/status',
            {'action': 'reassign', 'version': 1},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data['code'], 'VALIDATION_ERROR')
        self.assertIn('worker_id', response.data['message'])
        self.assertIn('this field is required', response.data['message'])

        task.refresh_from_db()
        self.assertEqual(task.status, Task.STATUS_PENDING)
        self.assertIsNone(task.worker_id)
        self.assertEqual(task.version, 1)

    def test_manager_reassign_rejects_disabled_worker(self):
        disabled_worker = self.create_user(
            'worker_disabled', UserProfile.ROLE_WORKER, 'Disabled Worker'
        )
        disabled_worker.is_active = False
        disabled_worker.save(update_fields=['is_active'])

        task = self.create_task(worker=None, status=Task.STATUS_PENDING, version=1)
        self.auth_as(self.manager)

        response = self.client.put(
            f'/api/v1/tasks/{task.id}/status',
            {'action': 'reassign', 'worker_id': disabled_worker.id, 'version': 1},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data['code'], 'VALIDATION_ERROR')
        self.assertIn('active worker', response.data['message'])

        task.refresh_from_db()
        self.assertEqual(task.status, Task.STATUS_PENDING)
        self.assertIsNone(task.worker_id)

    def test_manager_reassign_rejects_disabled_profile_worker(self):
        disabled_worker = self.create_user(
            'worker_disabled_profile',
            UserProfile.ROLE_WORKER,
            'Disabled Profile Worker',
        )
        disabled_worker.profile.status = UserProfile.STATUS_DISABLED
        disabled_worker.profile.save(update_fields=['status'])
        task = self.create_task(worker=None, status=Task.STATUS_PENDING, version=1)
        self.auth_as(self.manager)

        response = self.client.put(
            f'/api/v1/tasks/{task.id}/status',
            {'action': 'reassign', 'worker_id': disabled_worker.id, 'version': 1},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data['code'], 'VALIDATION_ERROR')
        self.assertIn('active worker', response.data['message'])

        task.refresh_from_db()
        self.assertEqual(task.status, Task.STATUS_PENDING)
        self.assertIsNone(task.worker_id)
        self.assertEqual(task.version, 1)

    def test_manager_cannot_reassign_in_progress_task(self):
        task = self.create_task(worker=self.worker, status=Task.STATUS_IN_PROGRESS, version=1)
        self.auth_as(self.manager)

        response = self.client.put(
            f'/api/v1/tasks/{task.id}/status',
            {'action': 'reassign', 'worker_id': self.worker2.id, 'version': 1},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data['code'], 'VALIDATION_ERROR')

        task.refresh_from_db()
        self.assertEqual(task.status, Task.STATUS_IN_PROGRESS)
        self.assertEqual(task.worker_id, self.worker.id)
        self.assertEqual(task.version, 1)

    def test_manager_reassign_returns_404_for_missing_task(self):
        self.auth_as(self.manager)

        response = self.client.put(
            '/api/v1/tasks/999999/status',
            {'action': 'reassign', 'worker_id': self.worker2.id, 'version': 1},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(response.data['code'], 'TASK_NOT_FOUND')

    def test_farmer_cannot_reassign_task(self):
        task = self.create_task(worker=self.worker, status=Task.STATUS_REJECTED, version=1)
        self.auth_as(self.farmer)

        response = self.client.put(
            f'/api/v1/tasks/{task.id}/status',
            {'action': 'reassign', 'worker_id': self.worker2.id, 'version': 1},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(response.data['code'], 'FORBIDDEN')

        task.refresh_from_db()
        self.assertEqual(task.status, Task.STATUS_REJECTED)
        self.assertEqual(task.worker_id, self.worker.id)
        self.assertEqual(task.version, 1)

    def test_anonymous_user_gets_401_when_updating_task_status(self):
        task = self.create_task(worker=self.worker, status=Task.STATUS_ASSIGNED)

        response = self.client.put(
            f'/api/v1/tasks/{task.id}/status',
            {'action': 'confirm', 'note': '', 'version': 1},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(response.data['code'], 'UNAUTHORIZED')

    def test_status_update_returns_404_for_missing_task(self):
        self.auth_as(self.worker)

        response = self.client.put(
            '/api/v1/tasks/999999/status',
            {'action': 'confirm', 'note': '', 'version': 1},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(response.data['code'], 'TASK_NOT_FOUND')

    def test_invalid_status_transition_is_rejected(self):
        task = self.create_task(worker=self.worker, status=Task.STATUS_PENDING)
        self.auth_as(self.worker)

        response = self.client.put(
            f'/api/v1/tasks/{task.id}/status',
            {'action': 'confirm', 'note': '', 'version': 1},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data['code'], 'VALIDATION_ERROR')
        self.assertIn('cannot confirm', response.data['message'])

        task.refresh_from_db()
        self.assertEqual(task.status, Task.STATUS_PENDING)

    def test_worker_can_start_confirmed_own_task(self):
        task = self.create_task(worker=self.worker, status=Task.STATUS_CONFIRMED, version=1)
        self.auth_as(self.worker)

        response = self.client.put(
            f'/api/v1/tasks/{task.id}/status',
            {'action': 'start', 'note': '', 'version': 1},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['code'], 'OK')
        self.assertEqual(response.data['data']['status'], Task.STATUS_IN_PROGRESS)
        self.assertEqual(response.data['data']['version'], 2)

        task.refresh_from_db()
        self.assertEqual(task.status, Task.STATUS_IN_PROGRESS)
        self.assertEqual(task.version, 2)

    def test_start_requires_confirmed_status(self):
        task = self.create_task(worker=self.worker, status=Task.STATUS_ASSIGNED)
        self.auth_as(self.worker)

        response = self.client.put(
            f'/api/v1/tasks/{task.id}/status',
            {'action': 'start', 'note': '', 'version': 1},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data['code'], 'VALIDATION_ERROR')
        self.assertIn('cannot start', response.data['message'])

        task.refresh_from_db()
        self.assertEqual(task.status, Task.STATUS_ASSIGNED)

    def test_cancel_and_reassign_still_unsupported_for_worker(self):
        self.auth_as(self.worker)

        for action in ['cancel', 'reassign']:
            task = self.create_task(
                worker=self.worker,
                status=Task.STATUS_CONFIRMED,
                pest_type=f'pest_{action}',
            )

            response = self.client.put(
                f'/api/v1/tasks/{task.id}/status',
                {'action': action, 'note': '', 'version': 1},
                format='json',
            )

            self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
            self.assertEqual(response.data['code'], 'VALIDATION_ERROR')
            self.assertIn('unsupported action', response.data['message'])

    def test_anonymous_user_gets_401_when_listing_tasks(self):
        response = self.client.get('/api/v1/tasks')

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(response.data['code'], 'UNAUTHORIZED')

    def test_task_detail_returns_404_for_missing_task(self):
        self.auth_as(self.worker)

        response = self.client.get('/api/v1/tasks/99999')

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(response.data['code'], 'NOT_FOUND')
        self.assertEqual(response.data['message'], 'task not found')
        self.assertIsNone(response.data['data'])

    def test_worker_task_list_response_contains_required_fields(self):
        self.create_task(
            pest_type='rice_planthopper',
            priority=Task.PRIORITY_URGENT,
            worker=self.worker,
            status=Task.STATUS_ASSIGNED,
            note='handle urgently',
        )
        self.auth_as(self.worker)

        response = self.client.get('/api/v1/tasks')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['data']['total'], 1)
        self.assertEqual(len(response.data['data']['items']), 1)
        task = response.data['data']['items'][0]
        self.assertEqual(task['pest_type'], 'rice_planthopper')
        self.assertEqual(task['priority'], Task.PRIORITY_URGENT)
        self.assertEqual(task['status'], Task.STATUS_ASSIGNED)
        self.assertEqual(task['note'], 'handle urgently')
        self.assertIsNotNone(task['create_time'])
        self.assertIsNotNone(task['field'])
        self.assertEqual(task['field']['field_id'], self.field.id)
        self.assertEqual(task['field']['field_name'], 'Field One')
        self.assertIsNotNone(task['worker'])
        self.assertEqual(task['worker']['user_id'], self.worker.id)
        self.assertEqual(task['worker']['name'], 'Worker One')

    def test_worker_task_detail_response_contains_required_fields(self):
        task = self.create_task(
            pest_type='rice_planthopper',
            priority=Task.PRIORITY_URGENT,
            worker=self.worker,
            status=Task.STATUS_ASSIGNED,
            note='please spray pesticide immediately',
        )
        self.auth_as(self.worker)

        response = self.client.get(f'/api/v1/tasks/{task.id}')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.data['data']
        self.assertEqual(data['task_id'], task.id)
        self.assertEqual(data['pest_type'], 'rice_planthopper')
        self.assertEqual(data['priority'], Task.PRIORITY_URGENT)
        self.assertEqual(data['status'], Task.STATUS_ASSIGNED)
        self.assertEqual(data['note'], 'please spray pesticide immediately')
        self.assertIsNotNone(data['create_time'])
        self.assertIsNotNone(data['field'])
        self.assertEqual(data['field']['field_id'], self.field.id)
        self.assertEqual(data['field']['field_name'], 'Field One')
        self.assertIsNotNone(data['worker'])
        self.assertEqual(data['worker']['user_id'], self.worker.id)
        self.assertEqual(data['worker']['name'], 'Worker One')

    # ── 筛选 + 分页测试 ──────────────────────────────────────────────

    def test_filter_by_status(self):
        """按单状态筛选"""
        self.create_task(pest_type='pest_a', status=Task.STATUS_PENDING)
        self.create_task(pest_type='pest_b', status=Task.STATUS_ASSIGNED, worker=self.worker)
        self.auth_as(self.manager)

        response = self.client.get('/api/v1/tasks', {'status': 'pending'})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['data']['total'], 1)
        self.assertEqual(response.data['data']['items'][0]['status'], Task.STATUS_PENDING)

    def test_filter_by_status_multi_value(self):
        """按多状态筛选（逗号分隔）"""
        self.create_task(pest_type='pest_a', status=Task.STATUS_PENDING)
        self.create_task(pest_type='pest_b', status=Task.STATUS_ASSIGNED, worker=self.worker)
        self.create_task(pest_type='pest_c', status=Task.STATUS_COMPLETED, worker=self.worker)
        self.auth_as(self.manager)

        response = self.client.get(
            '/api/v1/tasks',
            {'status': 'pending,assigned'},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['data']['total'], 2)
        statuses = {item['status'] for item in response.data['data']['items']}
        self.assertSetEqual(statuses, {Task.STATUS_PENDING, Task.STATUS_ASSIGNED})

    def test_filter_by_worker_id(self):
        """管理员按工人筛选"""
        self.create_task(pest_type='pest_a', worker=self.worker, status=Task.STATUS_ASSIGNED)
        self.create_task(pest_type='pest_b', worker=self.worker2, status=Task.STATUS_ASSIGNED)
        self.auth_as(self.manager)

        response = self.client.get('/api/v1/tasks', {'worker_id': self.worker.id})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['data']['total'], 1)
        self.assertEqual(
            response.data['data']['items'][0]['worker']['user_id'],
            self.worker.id,
        )

    def test_filter_multi_condition_and(self):
        """多条件 AND 组合筛选"""
        self.create_task(
            pest_type='rice_planthopper',
            priority=Task.PRIORITY_URGENT,
            status=Task.STATUS_ASSIGNED,
            worker=self.worker,
        )
        self.create_task(
            pest_type='rice_stemborer',
            priority=Task.PRIORITY_NORMAL,
            status=Task.STATUS_PENDING,
        )
        self.create_task(
            pest_type='cotton_bollworm',
            priority=Task.PRIORITY_URGENT,
            status=Task.STATUS_ASSIGNED,
            worker=self.worker,
        )
        self.auth_as(self.manager)

        response = self.client.get('/api/v1/tasks', {
            'pest_type': 'rice',
            'priority': 'urgent',
            'status': 'assigned',
            'worker_id': self.worker.id,
        })

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['data']['total'], 1)
        item = response.data['data']['items'][0]
        self.assertEqual(item['pest_type'], 'rice_planthopper')
        self.assertEqual(item['priority'], Task.PRIORITY_URGENT)
        self.assertEqual(item['status'], Task.STATUS_ASSIGNED)

    def test_pagination_default_and_custom(self):
        """分页默认值和自定义分页参数"""
        for i in range(5):
            self.create_task(pest_type=f'pest_{i}', status=Task.STATUS_PENDING)
        self.auth_as(self.manager)

        resp = self.client.get('/api/v1/tasks')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['data']['page'], 1)
        self.assertEqual(resp.data['data']['page_size'], 20)
        self.assertEqual(resp.data['data']['total'], 5)
        self.assertEqual(len(resp.data['data']['items']), 5)

        resp = self.client.get('/api/v1/tasks', {'page': 1, 'page_size': 2})
        self.assertEqual(resp.data['data']['page'], 1)
        self.assertEqual(resp.data['data']['page_size'], 2)
        self.assertEqual(resp.data['data']['total'], 5)
        self.assertEqual(len(resp.data['data']['items']), 2)

        resp = self.client.get('/api/v1/tasks', {'page': 3, 'page_size': 2})
        self.assertEqual(resp.data['data']['page'], 3)
        self.assertEqual(len(resp.data['data']['items']), 1)

    def test_pagination_empty_page(self):
        """超出范围的分页返回空列表"""
        self.create_task(pest_type='pest_a', status=Task.STATUS_PENDING)
        self.auth_as(self.manager)

        response = self.client.get('/api/v1/tasks', {'page': 99, 'page_size': 20})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['data']['total'], 1)
        self.assertEqual(len(response.data['data']['items']), 0)

    def test_worker_ignores_worker_id_param(self):
        """工人传 worker_id 参数被忽略，仍只看自己的任务"""
        own_task = self.create_task(
            pest_type='pest_own', worker=self.worker, status=Task.STATUS_ASSIGNED,
        )
        self.create_task(
            pest_type='pest_other', worker=self.worker2, status=Task.STATUS_ASSIGNED,
        )
        self.auth_as(self.worker)

        response = self.client.get('/api/v1/tasks', {'worker_id': self.worker2.id})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['data']['total'], 1)
        self.assertEqual(response.data['data']['items'][0]['task_id'], own_task.id)

    def test_empty_result_with_filter(self):
        """筛选无匹配时返回空列表、HTTP 200"""
        self.create_task(pest_type='pest_a', status=Task.STATUS_PENDING)
        self.auth_as(self.manager)

        response = self.client.get('/api/v1/tasks', {'status': 'completed'})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['data']['total'], 0)
        self.assertEqual(len(response.data['data']['items']), 0)

    def test_pest_type_icontains_filter(self):
        """pest_type 支持 icontains 模糊搜索"""
        self.create_task(pest_type='rice_planthopper', status=Task.STATUS_PENDING)
        self.create_task(pest_type='cotton_bollworm', status=Task.STATUS_PENDING)
        self.create_task(pest_type='rice_stemborer', status=Task.STATUS_PENDING)
        self.auth_as(self.manager)

        resp = self.client.get('/api/v1/tasks', {'pest_type': 'rice'})
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['data']['total'], 2)

        resp = self.client.get('/api/v1/tasks', {'pest_type': 'planthopper'})
        self.assertEqual(resp.data['data']['total'], 1)
        self.assertEqual(
            resp.data['data']['items'][0]['pest_type'],
            'rice_planthopper',
        )

    def test_date_range_filter(self):
        """日期范围筛选"""
        from datetime import timedelta
        from django.utils import timezone

        now = timezone.now()
        task1 = self.create_task(pest_type='pest_a', status=Task.STATUS_PENDING)
        task2 = self.create_task(pest_type='pest_b', status=Task.STATUS_PENDING)

        Task.objects.filter(id=task1.id).update(created_at=now - timedelta(days=10))
        Task.objects.filter(id=task2.id).update(created_at=now - timedelta(days=1))

        self.auth_as(self.manager)

        start = (now - timedelta(days=3)).isoformat()
        end = now.isoformat()

        resp = self.client.get('/api/v1/tasks', {
            'start_date': start,
            'end_date': end,
        })

        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['data']['total'], 1)
        self.assertEqual(resp.data['data']['items'][0]['task_id'], task2.id)

    def test_invalid_status_returns_validation_error(self):
        """无效 status 值返回 VALIDATION_ERROR"""
        self.auth_as(self.manager)

        response = self.client.get('/api/v1/tasks', {'status': 'invalid_status'})

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data['code'], 'VALIDATION_ERROR')
        self.assertIn('status', response.data['message'])

    def test_invalid_priority_returns_validation_error(self):
        """无效 priority 值返回 VALIDATION_ERROR"""
        self.auth_as(self.manager)

        response = self.client.get('/api/v1/tasks', {'priority': 'invalid'})

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data['code'], 'VALIDATION_ERROR')
        self.assertIn('priority', response.data['message'])

    # ── worker 视角：列表筛选 / 分页 / 排序 / 详情 ─────────────────────

    def test_worker_list_pagination(self):
        """工人视角分页：自定义 page_size 与越界页"""
        for i in range(6):
            self.create_task(
                pest_type=f'pest_{i}',
                worker=self.worker,
                status=Task.STATUS_ASSIGNED,
            )
        self.auth_as(self.worker)

        resp = self.client.get('/api/v1/tasks', {'page': 1, 'page_size': 5})
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['data']['page'], 1)
        self.assertEqual(resp.data['data']['page_size'], 5)
        self.assertEqual(resp.data['data']['total'], 6)
        self.assertEqual(len(resp.data['data']['items']), 5)

        resp = self.client.get('/api/v1/tasks', {'page': 999, 'page_size': 5})
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['data']['total'], 6)
        self.assertEqual(len(resp.data['data']['items']), 0)

    def test_worker_list_filter_by_status_multi(self):
        """工人视角多状态逗号分隔筛选"""
        self.create_task(
            pest_type='pest_a', worker=self.worker, status=Task.STATUS_ASSIGNED,
        )
        self.create_task(
            pest_type='pest_b', worker=self.worker, status=Task.STATUS_CONFIRMED,
        )
        self.create_task(
            pest_type='pest_c', worker=self.worker, status=Task.STATUS_IN_PROGRESS,
        )
        self.create_task(
            pest_type='pest_d', worker=self.worker, status=Task.STATUS_COMPLETED,
        )
        self.create_task(
            pest_type='pest_other', worker=self.worker2, status=Task.STATUS_ASSIGNED,
        )
        self.auth_as(self.worker)

        response = self.client.get(
            '/api/v1/tasks',
            {'status': 'assigned,confirmed,in_progress'},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['data']['total'], 3)
        statuses = {item['status'] for item in response.data['data']['items']}
        self.assertSetEqual(
            statuses,
            {Task.STATUS_ASSIGNED, Task.STATUS_CONFIRMED, Task.STATUS_IN_PROGRESS},
        )
        for item in response.data['data']['items']:
            self.assertEqual(item['worker']['user_id'], self.worker.id)

    def test_worker_list_filter_by_pest_type(self):
        """工人视角 pest_type 模糊搜索"""
        self.create_task(
            pest_type='rice_planthopper', worker=self.worker, status=Task.STATUS_ASSIGNED,
        )
        self.create_task(
            pest_type='rice_stemborer', worker=self.worker, status=Task.STATUS_ASSIGNED,
        )
        self.create_task(
            pest_type='cotton_bollworm', worker=self.worker, status=Task.STATUS_ASSIGNED,
        )
        self.auth_as(self.worker)

        response = self.client.get('/api/v1/tasks', {'pest_type': 'rice'})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['data']['total'], 2)
        for item in response.data['data']['items']:
            self.assertIn('rice', item['pest_type'])

    def test_worker_list_filter_by_priority(self):
        """工人视角优先级筛选"""
        self.create_task(
            pest_type='pest_urgent',
            priority=Task.PRIORITY_URGENT,
            worker=self.worker,
            status=Task.STATUS_ASSIGNED,
        )
        self.create_task(
            pest_type='pest_normal',
            priority=Task.PRIORITY_NORMAL,
            worker=self.worker,
            status=Task.STATUS_ASSIGNED,
        )
        self.auth_as(self.worker)

        response = self.client.get('/api/v1/tasks', {'priority': Task.PRIORITY_URGENT})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['data']['total'], 1)
        self.assertEqual(
            response.data['data']['items'][0]['priority'],
            Task.PRIORITY_URGENT,
        )

    def test_worker_list_filter_by_date_range(self):
        """工人视角日期范围筛选"""
        from datetime import timedelta
        from django.utils import timezone

        now = timezone.now()
        task_old = self.create_task(
            pest_type='pest_old', worker=self.worker, status=Task.STATUS_ASSIGNED,
        )
        task_recent = self.create_task(
            pest_type='pest_recent', worker=self.worker, status=Task.STATUS_ASSIGNED,
        )
        Task.objects.filter(id=task_old.id).update(created_at=now - timedelta(days=10))
        Task.objects.filter(id=task_recent.id).update(created_at=now - timedelta(days=1))

        self.auth_as(self.worker)
        start = (now - timedelta(days=3)).isoformat()
        end = now.isoformat()

        response = self.client.get('/api/v1/tasks', {
            'start_date': start,
            'end_date': end,
        })

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['data']['total'], 1)
        self.assertEqual(
            response.data['data']['items'][0]['task_id'],
            task_recent.id,
        )

    def test_worker_list_empty_filter_result(self):
        """工人视角筛选无匹配返回空列表"""
        self.create_task(
            pest_type='rice_planthopper', worker=self.worker, status=Task.STATUS_ASSIGNED,
        )
        self.auth_as(self.worker)

        response = self.client.get('/api/v1/tasks', {'pest_type': '不存在的虫害'})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['data']['total'], 0)
        self.assertEqual(len(response.data['data']['items']), 0)

    def test_worker_list_empty_no_tasks(self):
        """工人无任务时返回空列表"""
        self.auth_as(self.worker2)

        response = self.client.get('/api/v1/tasks')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['data']['total'], 0)
        self.assertEqual(response.data['data']['items'], [])

    def test_worker_detail_completed_task(self):
        """工人查看自己已完成任务详情"""
        task = self.create_task(
            pest_type='rice_planthopper',
            priority=Task.PRIORITY_NORMAL,
            worker=self.worker,
            status=Task.STATUS_COMPLETED,
            note='done',
        )
        self.auth_as(self.worker)

        response = self.client.get(f'/api/v1/tasks/{task.id}')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.data['data']
        self.assertEqual(data['task_id'], task.id)
        self.assertEqual(data['status'], Task.STATUS_COMPLETED)
        self.assertEqual(data['pest_type'], 'rice_planthopper')
        self.assertEqual(data['priority'], Task.PRIORITY_NORMAL)
        self.assertEqual(data['note'], 'done')
        self.assertIsNotNone(data['create_time'])
        self.assertEqual(data['field']['field_id'], self.field.id)
        self.assertEqual(data['field']['field_name'], 'Field One')
        self.assertEqual(data['worker']['user_id'], self.worker.id)
        self.assertEqual(data['worker']['name'], 'Worker One')
        self.assertIn('version', data)

    def test_worker_detail_rejected_task(self):
        """工人查看自己被拒任务详情"""
        task = self.create_task(
            pest_type='cotton_bollworm',
            priority=Task.PRIORITY_URGENT,
            worker=self.worker,
            status=Task.STATUS_REJECTED,
            note='already overloaded',
        )
        self.auth_as(self.worker)

        response = self.client.get(f'/api/v1/tasks/{task.id}')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.data['data']
        self.assertEqual(data['task_id'], task.id)
        self.assertEqual(data['status'], Task.STATUS_REJECTED)
        self.assertEqual(data['note'], 'already overloaded')
        self.assertEqual(data['worker']['user_id'], self.worker.id)
        self.assertIn('version', data)

    def test_worker_list_sorted_priority_first(self):
        """工人列表：urgent 优先，同优先级按创建时间倒序"""
        from datetime import timedelta
        from django.utils import timezone

        now = timezone.now()
        normal_old = self.create_task(
            pest_type='normal_old',
            priority=Task.PRIORITY_NORMAL,
            worker=self.worker,
            status=Task.STATUS_ASSIGNED,
        )
        normal_new = self.create_task(
            pest_type='normal_new',
            priority=Task.PRIORITY_NORMAL,
            worker=self.worker,
            status=Task.STATUS_ASSIGNED,
        )
        urgent = self.create_task(
            pest_type='urgent_task',
            priority=Task.PRIORITY_URGENT,
            worker=self.worker,
            status=Task.STATUS_ASSIGNED,
        )
        Task.objects.filter(id=normal_old.id).update(created_at=now - timedelta(hours=2))
        Task.objects.filter(id=normal_new.id).update(created_at=now - timedelta(hours=1))
        Task.objects.filter(id=urgent.id).update(created_at=now)

        self.auth_as(self.worker)
        response = self.client.get('/api/v1/tasks')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        items = response.data['data']['items']
        self.assertEqual(len(items), 3)
        self.assertEqual(items[0]['task_id'], urgent.id)
        self.assertEqual(items[0]['priority'], Task.PRIORITY_URGENT)
        self.assertEqual(items[1]['task_id'], normal_new.id)
        self.assertEqual(items[2]['task_id'], normal_old.id)



@override_settings(DATABASES=SQLITE_DB)
class RecommendWorkersApiTests(TestCase):
    def setUp(self):
        self._ensure_userprofile_columns()
        self.client = APIClient()
        self.field = Field.objects.create(
            field_name='Field One',
            crop_type='Rice',
            location='North',
            area_mu=12.5,
        )
        self.manager = self.create_user('manager01', UserProfile.ROLE_MANAGER, 'Manager One')
        self.worker_user = self.create_user('worker01', UserProfile.ROLE_WORKER, 'Worker One')
        self.worker_user2 = self.create_user('worker02', UserProfile.ROLE_WORKER, 'Worker Two')
        self.worker_user3 = self.create_user('worker03', UserProfile.ROLE_WORKER, 'Worker Three')
        self.farmer = self.create_user('farmer01', UserProfile.ROLE_FARMER, 'Farmer One')

        self.worker_low_load = Worker.objects.create(
            name='Worker One',
            skill_tags=['rice'],
            status='idle',
            area='North',
            user=self.worker_user,
        )
        self.worker_high_load = Worker.objects.create(
            name='Worker Two',
            skill_tags=['rice', 'rice_planthopper'],
            status='busy',
            area='North',
            user=self.worker_user2,
        )
        self.worker_offline = Worker.objects.create(
            name='Worker Three',
            skill_tags=['rice'],
            status='offline',
            area='North',
            user=self.worker_user3,
        )

    @staticmethod
    def _ensure_userprofile_columns():
        from django.db import connection
        if connection.vendor != 'sqlite':
            return
        with connection.cursor() as cursor:
            cursor.execute('PRAGMA table_info(users_userprofile)')
            existing = {row[1] for row in cursor.fetchall()}
            missing_sql = [
                ("phone", "ALTER TABLE users_userprofile ADD COLUMN phone varchar(20) NOT NULL DEFAULT ''"),
                ("status", "ALTER TABLE users_userprofile ADD COLUMN status varchar(16) NOT NULL DEFAULT 'active'"),
                ("created_at", "ALTER TABLE users_userprofile ADD COLUMN created_at datetime NOT NULL DEFAULT (datetime('now'))"),
            ]
            for col_name, sql in missing_sql:
                if col_name not in existing:
                    cursor.execute(sql)

    def create_user(self, username, role, name):
        user = User.objects.create_user(username=username, password='123456')
        UserProfile.objects.create(user=user, name=name, role=role)
        return user

    def auth_as(self, user):
        self.client.force_authenticate(user=user)

    def recommend_url(self, **params):
        query = '&'.join(f'{key}={value}' for key, value in params.items())
        return f'/api/v1/tasks/recommend-workers?{query}' if query else '/api/v1/tasks/recommend-workers'

    def create_open_task(self, worker_user, task_status=Task.STATUS_ASSIGNED, pest_type='rice_planthopper'):
        return Task.objects.create(
            field=self.field,
            pest_type=pest_type,
            priority=Task.PRIORITY_NORMAL,
            status=task_status,
            worker=worker_user,
            created_by=self.manager,
            note='',
        )

    def test_recommendations_sorted_by_active_tasks(self):
        self.create_open_task(self.worker_user2, Task.STATUS_ASSIGNED, 'rice_planthopper')
        self.create_open_task(self.worker_user2, Task.STATUS_CONFIRMED, 'rice_stemborer')
        self.auth_as(self.manager)

        response = self.client.get(
            self.recommend_url(field_id=self.field.id, pest_type='rice_planthopper'),
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['code'], 'OK')
        items = response.data['data']['items']
        self.assertEqual(len(items), 2)
        self.assertEqual(items[0]['user_id'], self.worker_user.id)
        self.assertEqual(items[0]['active_tasks'], 0)
        self.assertEqual(items[1]['user_id'], self.worker_user2.id)
        self.assertEqual(items[1]['active_tasks'], 2)
        self.assertEqual(response.data['data']['recommended'], items[0])
        self.assertEqual(response.data['data']['total'], 2)
        self.assertEqual(response.data['data']['workers'], items)

    def test_recommended_is_null_when_no_matches(self):
        unmatched_field = Field.objects.create(
            field_name='Field Cotton',
            crop_type='Cotton',
            location='North',
            area_mu=8.0,
        )
        self.auth_as(self.manager)

        response = self.client.get(
            self.recommend_url(field_id=unmatched_field.id),
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['data']['items'], [])
        self.assertIsNone(response.data['data']['recommended'])
        self.assertEqual(response.data['data']['total'], 0)

    def test_farmer_and_worker_forbidden(self):
        for user in [self.farmer, self.worker_user]:
            self.auth_as(user)
            response = self.client.get(self.recommend_url(field_id=self.field.id))
            self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
            self.assertEqual(response.data['code'], 'FORBIDDEN')

    def test_field_not_found(self):
        self.auth_as(self.manager)

        response = self.client.get(self.recommend_url(field_id=99999))

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(response.data['code'], 'FIELD_NOT_FOUND')

    def test_offline_worker_excluded_busy_included(self):
        self.auth_as(self.manager)

        response = self.client.get(self.recommend_url(field_id=self.field.id))

        user_ids = {item['user_id'] for item in response.data['data']['items']}
        self.assertNotIn(self.worker_user3.id, user_ids)
        self.assertIn(self.worker_user2.id, user_ids)
        busy_item = next(item for item in response.data['data']['items'] if item['user_id'] == self.worker_user2.id)
        self.assertEqual(busy_item['status'], 'busy')

    def test_disabled_inactive_and_non_worker_users_are_not_recommended(self):
        disabled_profile_user = self.create_user(
            'worker_disabled_profile',
            UserProfile.ROLE_WORKER,
            'Disabled Profile Worker',
        )
        disabled_profile_user.profile.status = UserProfile.STATUS_DISABLED
        disabled_profile_user.profile.save(update_fields=['status'])
        inactive_user = self.create_user('worker_inactive', UserProfile.ROLE_WORKER, 'Inactive Worker')
        inactive_user.is_active = False
        inactive_user.save(update_fields=['is_active'])
        farmer_user = self.create_user('farmer_worker_archive', UserProfile.ROLE_FARMER, 'Farmer Archive')
        for user in [disabled_profile_user, inactive_user, farmer_user]:
            Worker.objects.create(
                name=user.profile.name,
                skill_tags=['rice'],
                status='idle',
                area='North',
                user=user,
            )
        self.auth_as(self.manager)

        response = self.client.get(self.recommend_url(field_id=self.field.id))

        user_ids = {item['user_id'] for item in response.data['data']['items']}
        self.assertNotIn(disabled_profile_user.id, user_ids)
        self.assertNotIn(inactive_user.id, user_ids)
        self.assertNotIn(farmer_user.id, user_ids)

    def test_skill_match_requires_crop_or_pest(self):
        mismatch_user = self.create_user('worker04', UserProfile.ROLE_WORKER, 'Worker Four')
        Worker.objects.create(
            name='Worker Four',
            skill_tags=['cotton'],
            status='idle',
            area='North',
            user=mismatch_user,
        )
        self.auth_as(self.manager)

        response = self.client.get(self.recommend_url(field_id=self.field.id))

        user_ids = {item['user_id'] for item in response.data['data']['items']}
        self.assertNotIn(mismatch_user.id, user_ids)

    def test_area_match_required(self):
        mismatch_user = self.create_user('worker05', UserProfile.ROLE_WORKER, 'Worker Five')
        Worker.objects.create(
            name='Worker Five',
            skill_tags=['rice'],
            status='idle',
            area='South',
            user=mismatch_user,
        )
        self.auth_as(self.manager)

        response = self.client.get(self.recommend_url(field_id=self.field.id))

        user_ids = {item['user_id'] for item in response.data['data']['items']}
        self.assertNotIn(mismatch_user.id, user_ids)

    def test_task_id_excludes_worker_who_rejected_task(self):
        rejected_task = Task.objects.create(
            field=self.field,
            pest_type='rice_planthopper',
            priority=Task.PRIORITY_NORMAL,
            status=Task.STATUS_REJECTED,
            worker=self.worker_user,
            created_by=self.manager,
            note='too busy',
        )
        self.auth_as(self.manager)

        response = self.client.get(
            self.recommend_url(field_id=self.field.id, task_id=rejected_task.id),
        )

        user_ids = {item['user_id'] for item in response.data['data']['items']}
        self.assertNotIn(self.worker_user.id, user_ids)
        self.assertIn(self.worker_user2.id, user_ids)

    def test_pest_type_enables_skill_match(self):
        pest_only_user = self.create_user('worker06', UserProfile.ROLE_WORKER, 'Worker Six')
        Worker.objects.create(
            name='Worker Six',
            skill_tags=['rice_planthopper'],
            status='idle',
            area='North',
            user=pest_only_user,
        )
        self.auth_as(self.manager)

        response = self.client.get(
            self.recommend_url(field_id=self.field.id, pest_type='rice_planthopper'),
        )

        user_ids = {item['user_id'] for item in response.data['data']['items']}
        self.assertIn(pest_only_user.id, user_ids)

    def test_missing_field_id_returns_validation_error(self):
        self.auth_as(self.manager)

        response = self.client.get('/api/v1/tasks/recommend-workers')

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data['code'], 'VALIDATION_ERROR')


class TaskCancelAPITests(TestCase):
    """T-TS-005-1: 管理员取消未完成任务接口测试"""

    def setUp(self):
        self._ensure_userprofile_columns()
        self.client = APIClient()
        self.field = Field.objects.create(
            field_name='Test Field',
            crop_type='Rice',
            location='North',
            area_mu=10.0,
        )
        self.manager = self._create_user('mgr01', UserProfile.ROLE_MANAGER, 'Manager')
        self.worker_user = self._create_user('wkr01', UserProfile.ROLE_WORKER, 'Worker')
        self.farmer = self._create_user('fmr01', UserProfile.ROLE_FARMER, 'Farmer')
        self.worker_profile = Worker.objects.create(
            name='Worker',
            skill_tags=['rice'],
            status='busy',
            area='North',
            user=self.worker_user,
        )

    @staticmethod
    def _ensure_userprofile_columns():
        from django.db import connection
        if connection.vendor != 'sqlite':
            return
        with connection.cursor() as cursor:
            cursor.execute('PRAGMA table_info(users_userprofile)')
            existing = {row[1] for row in cursor.fetchall()}
            missing_sql = [
                ("phone", "ALTER TABLE users_userprofile ADD COLUMN phone varchar(20) NOT NULL DEFAULT ''"),
                ("status", "ALTER TABLE users_userprofile ADD COLUMN status varchar(16) NOT NULL DEFAULT 'active'"),
                ("created_at", "ALTER TABLE users_userprofile ADD COLUMN created_at datetime NOT NULL DEFAULT (datetime('now'))"),
            ]
            for col_name, sql in missing_sql:
                if col_name not in existing:
                    cursor.execute(sql)

    def _create_user(self, username, role, name):
        user = User.objects.create_user(username=username, password='123456')
        UserProfile.objects.create(user=user, name=name, role=role)
        return user

    def auth_as(self, user):
        self.client.force_authenticate(user=user)

    def _create_task(self, task_status, version=1, **kwargs):
        return Task.objects.create(
            field=self.field,
            pest_type=kwargs.get('pest_type', 'rice_planthopper'),
            priority=Task.PRIORITY_NORMAL,
            status=task_status,
            worker=kwargs.get('worker'),
            created_by=self.manager,
            note=kwargs.get('note', ''),
            version=version,
        )

    def _cancel_url(self, task_id):
        return f'/api/v1/tasks/{task_id}/status'

    def _cancel_payload(self, version=1, note=''):
        return {'action': 'cancel', 'note': note, 'version': version}

    # ── 成功路径：三种可取消状态 ──────────────────────────────────────

    def test_manager_can_cancel_pending_task(self):
        task = self._create_task(Task.STATUS_PENDING)
        self.auth_as(self.manager)

        response = self.client.put(
            self._cancel_url(task.id), self._cancel_payload(), format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['code'], 'OK')
        self.assertEqual(response.data['data']['task_id'], task.id)
        self.assertEqual(response.data['data']['status'], Task.STATUS_CANCELLED)
        self.assertIsNotNone(response.data['data']['updated_at'])

        task.refresh_from_db()
        self.assertEqual(task.status, Task.STATUS_CANCELLED)
        self.assertEqual(task.version, 2)

    def test_manager_can_cancel_assigned_task(self):
        task = self._create_task(Task.STATUS_ASSIGNED, worker=self.worker_user)
        self.auth_as(self.manager)

        response = self.client.put(
            self._cancel_url(task.id), self._cancel_payload(), format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['data']['status'], Task.STATUS_CANCELLED)

        task.refresh_from_db()
        self.assertEqual(task.status, Task.STATUS_CANCELLED)
        self.assertEqual(Worker.objects.get(user_id=self.worker_user.id).status, 'idle')

    def test_manager_can_cancel_confirmed_task(self):
        task = self._create_task(Task.STATUS_CONFIRMED, worker=self.worker_user)
        self.auth_as(self.manager)

        response = self.client.put(
            self._cancel_url(task.id), self._cancel_payload(), format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['data']['status'], Task.STATUS_CANCELLED)

        task.refresh_from_db()
        self.assertEqual(task.status, Task.STATUS_CANCELLED)
        self.assertEqual(Worker.objects.get(user_id=self.worker_user.id).status, 'idle')

    # ── 状态约束：不可取消终态或进行中 ────────────────────────────────

    def test_manager_can_cancel_in_progress_task(self):
        task = self._create_task(Task.STATUS_IN_PROGRESS, worker=self.worker_user)
        self.auth_as(self.manager)

        response = self.client.put(
            self._cancel_url(task.id), self._cancel_payload(), format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['code'], 'OK')
        self.assertEqual(response.data['data']['status'], Task.STATUS_CANCELLED)
        self.assertEqual(response.data['data']['version'], 2)

        task.refresh_from_db()
        self.assertEqual(task.status, Task.STATUS_CANCELLED)
        self.assertEqual(task.version, 2)

    def test_cannot_cancel_completed_task(self):
        task = self._create_task(Task.STATUS_COMPLETED, worker=self.worker_user)
        self.auth_as(self.manager)

        response = self.client.put(
            self._cancel_url(task.id), self._cancel_payload(), format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data['code'], 'TASK_STATE_CONFLICT')

        task.refresh_from_db()
        self.assertEqual(task.status, Task.STATUS_COMPLETED)

    def test_cannot_cancel_rejected_task(self):
        task = self._create_task(Task.STATUS_REJECTED)
        self.auth_as(self.manager)

        response = self.client.put(
            self._cancel_url(task.id), self._cancel_payload(), format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data['code'], 'TASK_STATE_CONFLICT')

    def test_cannot_cancel_already_cancelled_task(self):
        task = self._create_task(Task.STATUS_CANCELLED)
        self.auth_as(self.manager)

        response = self.client.put(
            self._cancel_url(task.id), self._cancel_payload(), format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data['code'], 'TASK_STATE_CONFLICT')

    # ── 权限检查 ──────────────────────────────────────────────────────

    def test_worker_cannot_cancel_task(self):
        task = self._create_task(Task.STATUS_ASSIGNED, worker=self.worker_user)
        self.auth_as(self.worker_user)

        response = self.client.put(
            self._cancel_url(task.id), self._cancel_payload(), format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data['code'], 'VALIDATION_ERROR')
        self.assertIn('unsupported action', response.data['message'])

        task.refresh_from_db()
        self.assertEqual(task.status, Task.STATUS_ASSIGNED)

    def test_farmer_cannot_cancel_task(self):
        task = self._create_task(Task.STATUS_PENDING)
        self.auth_as(self.farmer)

        response = self.client.put(
            self._cancel_url(task.id), self._cancel_payload(), format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(response.data['code'], 'FORBIDDEN')

    def test_anonymous_cannot_cancel_task(self):
        task = self._create_task(Task.STATUS_PENDING)

        response = self.client.put(
            self._cancel_url(task.id), self._cancel_payload(), format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(response.data['code'], 'UNAUTHORIZED')

    # ── 乐观锁 / 版本冲突 ─────────────────────────────────────────────

    def test_cancel_version_mismatch_returns_409(self):
        task = self._create_task(Task.STATUS_PENDING, version=2)
        self.auth_as(self.manager)

        response = self.client.put(
            self._cancel_url(task.id), self._cancel_payload(version=1), format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)
        self.assertEqual(response.data['code'], 'VERSION_CONFLICT')

        task.refresh_from_db()
        self.assertEqual(task.status, Task.STATUS_PENDING)

    def test_cancel_increments_version(self):
        task = self._create_task(Task.STATUS_PENDING, version=3)
        self.auth_as(self.manager)

        response = self.client.put(
            self._cancel_url(task.id), self._cancel_payload(version=3), format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        task.refresh_from_db()
        self.assertEqual(task.version, 4)

    # ── note 字段 ─────────────────────────────────────────────────────

    def test_cancel_note_is_persisted(self):
        task = self._create_task(Task.STATUS_PENDING, note='original note')
        self.auth_as(self.manager)

        response = self.client.put(
            self._cancel_url(task.id),
            self._cancel_payload(note='cancelled due to weather'),
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        task.refresh_from_db()
        self.assertEqual(task.note, 'cancelled due to weather')

    def test_cancel_without_note_is_accepted(self):
        task = self._create_task(Task.STATUS_PENDING)
        self.auth_as(self.manager)

        response = self.client.put(
            self._cancel_url(task.id), self._cancel_payload(note=''), format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['data']['status'], Task.STATUS_CANCELLED)

    # ── 输入校验 ──────────────────────────────────────────────────────

    def test_cancel_missing_version_returns_400(self):
        task = self._create_task(Task.STATUS_PENDING)
        self.auth_as(self.manager)

        response = self.client.put(
            self._cancel_url(task.id),
            {'action': 'cancel', 'note': ''},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data['code'], 'VALIDATION_ERROR')
        self.assertIn('version', response.data['message'])

    def test_cancel_version_zero_task_succeeds(self):
        """任务刚创建时 version=0，取消时发送 version=0 应成功"""
        task = self._create_task(Task.STATUS_PENDING, version=0)
        self.auth_as(self.manager)

        response = self.client.put(
            self._cancel_url(task.id), self._cancel_payload(version=0), format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['data']['status'], Task.STATUS_CANCELLED)

        task.refresh_from_db()
        self.assertEqual(task.status, Task.STATUS_CANCELLED)
        self.assertEqual(task.version, 1)

    def test_cancel_nonexistent_task_returns_404(self):
        self.auth_as(self.manager)

        response = self.client.put(
            '/api/v1/tasks/999999/status', self._cancel_payload(), format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(response.data['code'], 'TASK_NOT_FOUND')

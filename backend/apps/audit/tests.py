from datetime import date, datetime, timedelta
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from apps.fields.models import Field
from apps.tasks.models import Task
from apps.users.models import UserProfile
from apps.workers.models import Worker

from .models import AuditRecord
from .services import (
    export_audit_records_excel,
    log_audit_export,
    log_login,
    log_worker_recommendation,
    record_event,
)

SQLITE_DB = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': ':memory:',
    }
}


def make_user(username, name, role, password='123456'):
    user = User.objects.create_user(username=username, password=password)
    UserProfile.objects.create(user=user, name=name, role=role)
    if role == UserProfile.ROLE_WORKER:
        Worker.objects.create(user=user, name=name, status='idle')
    return user


def auth_as(client, username='manager01', password='123456'):
    response = client.post('/api/v1/auth/login', {'username': username, 'password': password}, format='json')
    token = response.data.get('data', {}).get('access_token') or response.data.get('data', {}).get('token')
    if token:
        client.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')
    return token


def clear_audit():
    AuditRecord.objects.all().delete()


@override_settings(DATABASES=SQLITE_DB)
class AuditRecordModelServiceTests(TestCase):
    def setUp(self):
        self.manager = make_user('manager01', '王经理', UserProfile.ROLE_MANAGER)

    def test_record_event_creates_structured_record(self):
        record = record_event(
            record_type=AuditRecord.RECORD_TYPE_OPERATION,
            action_type=AuditRecord.ACTION_ACCOUNT_CHANGE,
            actor_user=self.manager,
            target_type='user',
            target_id=7,
            target_label='target-user',
            summary='账号变更',
            detail={'changed_at': timezone.now(), 'fields': ['role']},
        )

        self.assertEqual(record.actor_user, self.manager)
        self.assertEqual(record.target_type, 'user')
        self.assertEqual(record.detail['fields'], ['role'])
        self.assertIsInstance(record.detail['changed_at'], str)

    def test_login_summary_uses_profile_name_and_username(self):
        record = log_login(self.manager, login_entry='web')

        self.assertEqual(record.action_type, AuditRecord.ACTION_LOGIN)
        self.assertEqual(record.target_type, 'auth_session')
        self.assertIn('王经理(manager01)', record.summary)
        self.assertEqual(record.detail['entry'], 'web')

    def test_worker_recommendation_records_recommendation_snapshot(self):
        field = Field.objects.create(field_name='一号田', crop_type='水稻', location='东区', area_mu=10)

        record = log_worker_recommendation(
            self.manager,
            field=field,
            pest_type='稻飞虱',
            recommended={'user_id': 3, 'name': '李四'},
            workers=[{'user_id': 3, 'name': '李四', 'match_score': 0.91}],
            total=1,
            task_id=5,
        )

        self.assertEqual(record.record_type, AuditRecord.RECORD_TYPE_RECOMMENDATION)
        self.assertEqual(record.action_type, AuditRecord.ACTION_WORKER_RECOMMENDATION)
        self.assertEqual(record.detail['workers'][0]['name'], '李四')
        self.assertEqual(record.detail['task_id'], 5)

    def test_excel_export_returns_attachment(self):
        log_login(self.manager)

        response = export_audit_records_excel(AuditRecord.objects.all())

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('spreadsheetml', response['Content-Type'])
        self.assertIn('attachment', response['Content-Disposition'])


@override_settings(DATABASES=SQLITE_DB)
class AuditRecordApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.manager = make_user('manager01', '王经理', UserProfile.ROLE_MANAGER)
        self.farmer = make_user('farmer01', '张三', UserProfile.ROLE_FARMER)
        self.worker = make_user('worker01', '李四', UserProfile.ROLE_WORKER)
        self.list_url = '/api/v1/audit-records'
        self.export_url = '/api/v1/audit-records/export'

    def seed_records(self):
        clear_audit()
        login = log_login(self.manager)
        account = record_event(
            record_type=AuditRecord.RECORD_TYPE_OPERATION,
            action_type=AuditRecord.ACTION_ACCOUNT_CHANGE,
            actor_user=self.manager,
            target_type='user',
            target_id=self.farmer.id,
            target_label='张三(farmer01)',
            summary='账号变更',
            detail={'change_kind': 'update'},
        )
        old = record_event(
            record_type=AuditRecord.RECORD_TYPE_RECOMMENDATION,
            action_type=AuditRecord.ACTION_WORKER_RECOMMENDATION,
            actor_user=self.manager,
            target_type='field',
            target_id=1,
            target_label='测试田',
            summary='工人推荐',
            detail={'workers': []},
        )
        yesterday = datetime.combine(date.today() - timedelta(days=1), datetime.min.time(), tzinfo=timezone.get_current_timezone())
        AuditRecord.objects.filter(id=old.id).update(created_at=yesterday)
        return login, account, old

    def test_unauthenticated_returns_unauthorized(self):
        response = self.client.get(self.list_url)

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_non_manager_cannot_access(self):
        auth_as(self.client, 'farmer01')

        response = self.client.get(self.list_url)

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_manager_can_list_paginated_records(self):
        self.seed_records()
        auth_as(self.client)

        response = self.client.get(self.list_url, {'page': 1, 'page_size': 2})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['code'], 'OK')
        self.assertEqual(response.data['data']['page_size'], 2)
        self.assertLessEqual(len(response.data['data']['items']), 2)
        self.assertIn('record_id', response.data['data']['items'][0])
        self.assertIn('actor', response.data['data']['items'][0])
        self.assertIn('target', response.data['data']['items'][0])

    def test_filter_by_record_type_and_action_type(self):
        self.seed_records()
        auth_as(self.client)

        response = self.client.get(self.list_url, {
            'record_type': AuditRecord.RECORD_TYPE_OPERATION,
            'action_type': AuditRecord.ACTION_ACCOUNT_CHANGE,
        })

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(response.data['data']['total'], 1)
        for item in response.data['data']['items']:
            self.assertEqual(item['record_type'], AuditRecord.RECORD_TYPE_OPERATION)
            self.assertEqual(item['action_type'], AuditRecord.ACTION_ACCOUNT_CHANGE)

    def test_filter_by_date_range(self):
        self.seed_records()
        auth_as(self.client)

        response = self.client.get(self.list_url, {
            'start_date': str(date.today()),
            'end_date': str(date.today()),
        })

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        for item in response.data['data']['items']:
            self.assertNotEqual(item['summary'], '工人推荐')

    def test_invalid_filter_returns_400(self):
        auth_as(self.client)

        response = self.client.get(self.list_url, {'record_type': 'invalid'})

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data['code'], 'VALIDATION_ERROR')

    def test_unsupported_method_returns_405_payload(self):
        auth_as(self.client)

        response = self.client.post(self.list_url, {}, format='json')

        self.assertEqual(response.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)
        self.assertEqual(response.data['code'], 'METHOD_NOT_ALLOWED')

    def test_export_xlsx_and_records_export_event(self):
        self.seed_records()
        auth_as(self.client)
        clear_audit()
        log_login(self.manager)

        response = self.client.get(self.export_url, {'format': 'xlsx'})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('spreadsheetml', response['Content-Type'])
        self.assertTrue(AuditRecord.objects.filter(
            action_type=AuditRecord.ACTION_LOG_EXPORT,
            target_type='audit_record_export',
        ).exists())

    def test_export_pdf(self):
        self.seed_records()
        auth_as(self.client)

        response = self.client.get(self.export_url, {'format': 'pdf'})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response['Content-Type'], 'application/pdf')

    def test_export_invalid_format_returns_400(self):
        auth_as(self.client)

        response = self.client.get(self.export_url, {'format': 'csv'})

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)


@override_settings(DATABASES=SQLITE_DB)
class AuditIntegrationTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.manager = make_user('manager01', '王经理', UserProfile.ROLE_MANAGER)
        self.worker = make_user('worker01', '工人甲', UserProfile.ROLE_WORKER)
        self.worker2 = make_user('worker02', '工人乙', UserProfile.ROLE_WORKER)
        self.task_seq = 0
        self.field = Field.objects.create(
            field_name='测试田',
            crop_type='水稻',
            location='东区',
            area_mu=10,
        )

    def make_task(self, task_status, worker=None, version=0):
        self.task_seq += 1
        return Task.objects.create(
            field=self.field,
            pest_type=f'稻飞虱-{self.task_seq}',
            priority=Task.PRIORITY_NORMAL,
            status=task_status,
            worker=worker,
            created_by=self.manager,
            version=version,
        )

    def test_login_and_logout_create_records(self):
        clear_audit()
        token = auth_as(self.client)

        self.assertTrue(AuditRecord.objects.filter(action_type=AuditRecord.ACTION_LOGIN).exists())

        self.client.post('/api/v1/auth/logout', HTTP_AUTHORIZATION=f'Bearer {token}')

        self.assertTrue(AuditRecord.objects.filter(action_type=AuditRecord.ACTION_LOGOUT).exists())

    def test_account_create_update_role_password_disable_create_records(self):
        auth_as(self.client)
        clear_audit()

        create_response = self.client.post('/api/v1/admin/users/', {
            'username': 'new_user',
            'password': '123456',
            'name': '新用户',
            'role': UserProfile.ROLE_FARMER,
        }, format='json')
        self.assertEqual(create_response.status_code, status.HTTP_201_CREATED)
        created_user_id = create_response.data['data']['id']

        update_response = self.client.patch(f'/api/v1/admin/users/{created_user_id}/', {
            'username': 'new_user',
            'password': '654321',
            'name': '新用户',
            'role': UserProfile.ROLE_WORKER,
        }, format='json')
        self.assertEqual(update_response.status_code, status.HTTP_200_OK)

        role_response = self.client.patch(f'/api/v1/admin/users/{created_user_id}/role/', {
            'role': UserProfile.ROLE_MANAGER,
        }, format='json')
        self.assertEqual(role_response.status_code, status.HTTP_200_OK)

        disable_response = self.client.patch(f'/api/v1/admin/users/{created_user_id}/disable/')
        self.assertEqual(disable_response.status_code, status.HTTP_200_OK)

        change_kinds = set(
            AuditRecord.objects.filter(action_type=AuditRecord.ACTION_ACCOUNT_CHANGE)
            .values_list('detail__change_kind', flat=True)
        )
        self.assertTrue({'create', 'password_change', 'role_change', 'disable'}.issubset(change_kinds))

    def test_task_status_changes_create_records(self):
        worker_token = auth_as(self.client, 'worker01')
        clear_audit()

        assigned_task = self.make_task(Task.STATUS_ASSIGNED, worker=self.worker)
        confirm_response = self.client.put(
            f'/api/v1/tasks/{assigned_task.id}/status',
            {'action': 'confirm', 'version': assigned_task.version},
            format='json',
            HTTP_AUTHORIZATION=f'Bearer {worker_token}',
        )
        self.assertEqual(confirm_response.status_code, status.HTTP_200_OK)

        assigned_task = self.make_task(Task.STATUS_ASSIGNED, worker=self.worker)
        reject_response = self.client.put(
            f'/api/v1/tasks/{assigned_task.id}/status',
            {'action': 'reject', 'version': assigned_task.version, 'note': '天气原因'},
            format='json',
            HTTP_AUTHORIZATION=f'Bearer {worker_token}',
        )
        self.assertEqual(reject_response.status_code, status.HTTP_200_OK)

        confirmed_task = self.make_task(Task.STATUS_CONFIRMED, worker=self.worker)
        start_response = self.client.put(
            f'/api/v1/tasks/{confirmed_task.id}/status',
            {'action': 'start', 'version': confirmed_task.version},
            format='json',
            HTTP_AUTHORIZATION=f'Bearer {worker_token}',
        )
        self.assertEqual(start_response.status_code, status.HTTP_200_OK)

        manager_token = auth_as(self.client)
        pending_task = self.make_task(Task.STATUS_PENDING)
        cancel_response = self.client.put(
            f'/api/v1/tasks/{pending_task.id}/status',
            {'action': 'cancel', 'version': pending_task.version},
            format='json',
            HTTP_AUTHORIZATION=f'Bearer {manager_token}',
        )
        self.assertEqual(cancel_response.status_code, status.HTTP_200_OK)

        pending_task = self.make_task(Task.STATUS_PENDING)
        reassign_response = self.client.put(
            f'/api/v1/tasks/{pending_task.id}/status',
            {'action': 'reassign', 'version': pending_task.version, 'worker_id': self.worker2.id},
            format='json',
            HTTP_AUTHORIZATION=f'Bearer {manager_token}',
        )
        self.assertEqual(reassign_response.status_code, status.HTTP_200_OK)

        in_progress_task = self.make_task(Task.STATUS_IN_PROGRESS, worker=self.worker)

        def fake_is_valid(serializer_self):
            serializer_self._validated_data = {
                'drug_used': '吡虫啉',
                'dosage_actual': '10ml/亩',
                'note': '',
                'photos': [],
                'version': in_progress_task.version,
            }
            return True

        with patch('apps.tasks.views.TaskCompleteSerializer.is_valid', fake_is_valid):
            with patch('apps.tasks.views.complete_task') as mock_complete:
                mock_complete.return_value = {
                    'task_id': in_progress_task.id,
                    'status': Task.STATUS_COMPLETED,
                    'log_id': 1,
                }
                complete_response = self.client.put(
                    f'/api/v1/tasks/{in_progress_task.id}/status',
                    {'action': 'complete', 'version': in_progress_task.version},
                    format='json',
                    HTTP_AUTHORIZATION=f'Bearer {worker_token}',
                )
        self.assertEqual(complete_response.status_code, status.HTTP_200_OK)

        status_pairs = set(
            AuditRecord.objects.filter(action_type=AuditRecord.ACTION_TASK_STATUS_CHANGE)
            .values_list('detail__to_status', flat=True)
        )
        self.assertTrue({
            Task.STATUS_CONFIRMED,
            Task.STATUS_REJECTED,
            Task.STATUS_IN_PROGRESS,
            Task.STATUS_CANCELLED,
            Task.STATUS_ASSIGNED,
            Task.STATUS_COMPLETED,
        }.issubset(status_pairs))

    def test_worker_recommendation_endpoint_creates_snapshot_record(self):
        auth_as(self.client)
        clear_audit()

        with patch('apps.tasks.views.recommend_workers') as mock_recommend:
            mock_recommend.return_value = {
                'recommended': {'user_id': self.worker.id, 'name': '工人甲'},
                'workers': [{'user_id': self.worker.id, 'name': '工人甲', 'match_score': 0.91}],
                'total': 1,
            }
            response = self.client.get('/api/v1/tasks/recommend-workers', {
                'field_id': self.field.id,
                'pest_type': '稻飞虱',
            })

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        record = AuditRecord.objects.filter(action_type=AuditRecord.ACTION_WORKER_RECOMMENDATION).first()
        self.assertIsNotNone(record)
        self.assertEqual(record.detail['workers'][0]['name'], '工人甲')

    def test_log_export_endpoint_creates_structured_record(self):
        auth_as(self.client)
        clear_audit()

        response = self.client.get('/api/v1/logs/export', {'format': 'xlsx'})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        record = AuditRecord.objects.filter(
            action_type=AuditRecord.ACTION_LOG_EXPORT,
            target_type='log_export',
        ).first()
        self.assertIsNotNone(record)
        self.assertEqual(record.detail['format'], 'xlsx')

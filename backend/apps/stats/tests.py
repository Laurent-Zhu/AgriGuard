from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from rest_framework import status
from rest_framework.test import APIClient

from apps.fields.models import Field
from apps.tasks.models import Task


SQLITE_DB = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': ':memory:',
    }
}


@override_settings(DATABASES=SQLITE_DB)
class DashboardStatsApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.manager = User.objects.create_user(username='manager01', password='123456')
        self.field = Field.objects.create(
            field_name='Field One',
            crop_type='Rice',
            location='North',
            area_mu=12.5,
        )

    def auth(self):
        self.client.force_authenticate(user=self.manager)

    def create_task(self, task_status, pest_type):
        return Task.objects.create(
            field=self.field,
            pest_type=pest_type,
            priority=Task.PRIORITY_NORMAL,
            status=task_status,
            created_by=self.manager,
        )

    def test_dashboard_stats_counts_task_statuses(self):
        self.create_task(Task.STATUS_PENDING, 'rice_planthopper')
        self.create_task(Task.STATUS_ASSIGNED, 'rice_stemborer')
        self.create_task(Task.STATUS_CONFIRMED, 'aphid')
        self.create_task(Task.STATUS_IN_PROGRESS, 'cotton_bollworm')
        self.create_task(Task.STATUS_COMPLETED, 'corn_borer')
        self.create_task(Task.STATUS_REJECTED, 'cutworm')
        self.create_task(Task.STATUS_CANCELLED, 'armyworm')
        self.auth()

        response = self.client.get('/api/v1/stats/dashboard')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['code'], 'OK')
        self.assertEqual(response.data['message'], 'success')
        self.assertEqual(response.data['data']['total_tasks'], 5)  # cancelled+rejected excluded
        self.assertEqual(response.data['data']['pending_tasks'], 1)
        self.assertEqual(response.data['data']['in_progress_tasks'], 3)
        self.assertEqual(response.data['data']['completed_tasks'], 1)
        self.assertIsNone(response.data['data']['high_risk_fields'])

    def test_dashboard_stats_empty_database(self):
        self.auth()

        response = self.client.get('/api/v1/stats/dashboard')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['data']['total_tasks'], 0)
        self.assertEqual(response.data['data']['pending_tasks'], 0)
        self.assertEqual(response.data['data']['in_progress_tasks'], 0)
        self.assertEqual(response.data['data']['completed_tasks'], 0)
        self.assertIsNone(response.data['data']['high_risk_fields'])

    def test_unauthenticated_request_is_rejected(self):
        response = self.client.get('/api/v1/stats/dashboard')

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_cancelled_and_rejected_tasks_excluded_from_total(self):
        self.create_task(Task.STATUS_PENDING, 'aphid')
        self.create_task(Task.STATUS_CANCELLED, 'aphid')
        self.create_task(Task.STATUS_REJECTED, 'aphid')
        self.auth()

        response = self.client.get('/api/v1/stats/dashboard')

        data = response.data['data']
        self.assertEqual(data['total_tasks'], 1)
        self.assertEqual(data['pending_tasks'], 1)

    def test_in_progress_aggregates_assigned_confirmed_in_progress(self):
        self.create_task(Task.STATUS_ASSIGNED, 'aphid')
        self.create_task(Task.STATUS_CONFIRMED, 'corn_borer')
        self.create_task(Task.STATUS_IN_PROGRESS, 'rice_planthopper')
        self.auth()

        response = self.client.get('/api/v1/stats/dashboard')

        data = response.data['data']
        self.assertEqual(data['in_progress_tasks'], 3)
        self.assertEqual(data['pending_tasks'], 0)
        self.assertEqual(data['completed_tasks'], 0)

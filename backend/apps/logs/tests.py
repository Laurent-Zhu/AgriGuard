from datetime import datetime
from io import BytesIO

from django.contrib.auth.models import User
from django.test import TestCase
from django.utils import timezone
from openpyxl import load_workbook
from rest_framework.test import APIClient

from apps.fields.models import Field
from apps.tasks.models import Task
from apps.workers.models import Worker

from .models import Log
from .services.log_service import LogService, LogValidationError

PHOTOS = [
    'https://example.com/photo1.jpg',
    'https://example.com/photo2.jpg',
]


class LogServiceTests(TestCase):
    def setUp(self):
        self.manager = User.objects.create_user(username='manager01', password='123456')
        self.field = Field.objects.create(field_name='一号水稻田', crop_type='水稻')
        self.worker = Worker.objects.create(name='李四', skill_tags=['水稻'], area='东区')
        self.task = Task.objects.create(
            field=self.field,
            pest_type='二化螟',
            priority=Task.PRIORITY_NORMAL,
            status=Task.STATUS_COMPLETED,
            created_by=self.manager,
        )

    def test_create_from_task_success(self):
        log_id = LogService.create_from_task(
            task_id=self.task.id,
            worker_id=self.worker.id,
            field_id=self.field.id,
            pest_type='二化螟',
            drug_used='氯虫苯甲酰胺',
            dosage_actual='10ml/亩',
            photos=PHOTOS,
            note='喷雾作业完成，天气晴好',
        )

        log = Log.objects.get(id=log_id)
        self.assertEqual(log.task_id, self.task.id)
        self.assertEqual(log.worker_id, self.worker.id)
        self.assertEqual(log.field_id, self.field.id)
        self.assertEqual(log.pest_type, '二化螟')
        self.assertEqual(log.drug_used, '氯虫苯甲酰胺')
        self.assertEqual(log.dosage_actual, '10ml/亩')
        self.assertEqual(log.photos, PHOTOS)
        self.assertEqual(log.note, '喷雾作业完成，天气晴好')
        self.assertIsNotNone(log.operation_time)

    def test_create_from_task_duplicate_returns_existing_log_id(self):
        first_id = LogService.create_from_task(
            task_id=self.task.id,
            worker_id=self.worker.id,
            field_id=self.field.id,
            pest_type='二化螟',
            drug_used='氯虫苯甲酰胺',
            dosage_actual='10ml/亩',
            photos=PHOTOS,
            note='第一次提交',
        )
        second_id = LogService.create_from_task(
            task_id=self.task.id,
            worker_id=self.worker.id,
            field_id=self.field.id,
            pest_type='二化螟',
            drug_used='氯虫苯甲酰胺',
            dosage_actual='10ml/亩',
            photos=PHOTOS,
            note='重复提交',
        )

        self.assertEqual(first_id, second_id)
        self.assertEqual(Log.objects.filter(task_id=self.task.id).count(), 1)


class LogApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.base_url = '/api/v1/logs'

        self.manager = User.objects.create_user(username='manager01', password='123456')
        # worker_user_b 先于 worker_user 创建，使 worker_user.id=3，
        # 避免 worker_a.user_id 与 worker_b.id 因自增序列偶然相等
        self.worker_user_b = User.objects.create_user(username='worker02', password='123456')
        self.worker_user = User.objects.create_user(username='worker01', password='123456')

        self.field_a = Field.objects.create(field_name='一号水稻田', crop_type='水稻')
        self.field_b = Field.objects.create(field_name='三号玉米地', crop_type='玉米')

        self.worker_a = Worker.objects.create(
            name='李四',
            skill_tags=['水稻'],
            area='东区',
            user=self.worker_user,
        )
        self.worker_b = Worker.objects.create(
            name='王五',
            skill_tags=['玉米'],
            area='南区',
            user=self.worker_user_b,
        )

        self.task_a = Task.objects.create(
            field=self.field_a,
            pest_type='二化螟',
            priority=Task.PRIORITY_NORMAL,
            status=Task.STATUS_COMPLETED,
            created_by=self.manager,
        )
        self.task_b = Task.objects.create(
            field=self.field_b,
            pest_type='玉米螟',
            priority=Task.PRIORITY_NORMAL,
            status=Task.STATUS_COMPLETED,
            created_by=self.manager,
        )

        self.log_a = Log.objects.create(
            task=self.task_a,
            worker=self.worker_a,
            field=self.field_a,
            pest_type='二化螟',
            operation_time=timezone.make_aware(datetime(2026, 6, 7, 16, 30, 0)),
            drug_used='氯虫苯甲酰胺',
            dosage_actual='10ml/亩',
            photos=PHOTOS,
            note='喷雾作业完成，天气晴好',
        )
        self.log_b = Log.objects.create(
            task=self.task_b,
            worker=self.worker_b,
            field=self.field_b,
            pest_type='玉米螟',
            operation_time=timezone.make_aware(datetime(2026, 6, 6, 14, 0, 0)),
            drug_used='甲维盐',
            dosage_actual='15ml/亩',
            photos=PHOTOS,
            note='',
        )

    def auth_as_manager(self):
        self.client.force_authenticate(user=self.manager)

    def test_get_logs_list_success(self):
        self.auth_as_manager()
        response = self.client.get(self.base_url)

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body['code'], 'OK')
        self.assertEqual(body['message'], 'success')
        self.assertEqual(body['data']['total'], 2)
        self.assertEqual(body['data']['page'], 1)
        self.assertEqual(body['data']['page_size'], 20)
        self.assertEqual(len(body['data']['items']), 2)

        first = body['data']['items'][0]
        self.assertEqual(first['log_id'], self.log_a.id)
        self.assertEqual(first['task_id'], self.task_a.id)
        self.assertEqual(first['field_name'], '一号水稻田')
        self.assertEqual(first['worker_name'], '李四')
        self.assertEqual(first['pest_type'], '二化螟')
        self.assertEqual(first['drug_used'], '氯虫苯甲酰胺')
        self.assertEqual(first['dosage_actual'], '10ml/亩')
        self.assertEqual(first['photos'], PHOTOS)
        self.assertIn('operation_time', first)
        self.assertEqual(first['note'], '喷雾作业完成，天气晴好')

    def test_get_logs_filter_combination(self):
        self.auth_as_manager()
        response = self.client.get(
            self.base_url,
            {
                'start_date': '2026-06-07',
                'end_date': '2026-06-07',
                'field_id': self.field_a.id,
                'worker_id': self.worker_a.id,
                'pest_type': '二化螟',
                'page': 1,
                'page_size': 10,
            },
        )

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body['data']['total'], 1)
        self.assertEqual(body['data']['items'][0]['log_id'], self.log_a.id)

    def test_get_logs_filter_by_range_field_worker_and_keyword(self):
        self.auth_as_manager()
        response = self.client.get(
            self.base_url,
            {
                'start_date': '2026-06-07',
                'end_date': '2026-06-07',
                'field_id': self.field_a.id,
                'worker_id': self.worker_a.id,
                'pest_type': '二化',
            },
        )

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body['data']['total'], 1)
        self.assertEqual(body['data']['items'][0]['log_id'], self.log_a.id)

    def test_get_logs_worker_filter_uses_worker_id_not_user_id(self):
        self.auth_as_manager()
        response = self.client.get(
            self.base_url,
            {'worker_id': self.worker_a.user_id},
        )

        self.assertNotEqual(self.worker_a.id, self.worker_a.user_id)
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body['data']['total'], 0)
        self.assertEqual(body['data']['items'], [])

    def test_get_logs_pagination_uses_page_size(self):
        self.auth_as_manager()
        response = self.client.get(
            self.base_url,
            {'page': 2, 'page_size': 1},
        )

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body['data']['page'], 2)
        self.assertEqual(body['data']['page_size'], 1)
        self.assertEqual(body['data']['total'], 2)
        self.assertEqual(len(body['data']['items']), 1)
        self.assertEqual(body['data']['items'][0]['log_id'], self.log_b.id)

    def test_get_logs_pest_type_supports_fuzzy_match(self):
        self.auth_as_manager()
        response = self.client.get(
            self.base_url,
            {'pest_type': '二化'},
        )

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body['data']['total'], 1)
        self.assertEqual(body['data']['items'][0]['log_id'], self.log_a.id)

    def test_get_logs_invalid_date_returns_validation_error(self):
        self.auth_as_manager()
        response = self.client.get(self.base_url, {'start_date': 'not-a-date'})

        self.assertEqual(response.status_code, 400)
        body = response.json()
        self.assertEqual(body['code'], 'VALIDATION_ERROR')
        self.assertIsNone(body['data'])

    def test_get_logs_unauthenticated_returns_unauthorized(self):
        response = self.client.get(self.base_url)

        self.assertEqual(response.status_code, 401)
        body = response.json()
        self.assertEqual(body['code'], 'UNAUTHORIZED')
        self.assertIsNone(body['data'])

    def test_create_from_task_invalid_photos_raises_validation_error(self):
        with self.assertRaises(LogValidationError):
            LogService.create_from_task(
                task_id=self.task_a.id,
                worker_id=self.worker_a.id,
                field_id=self.field_a.id,
                pest_type='二化螟',
                drug_used='氯虫苯甲酰胺',
                dosage_actual='10ml/亩',
                photos=[],
                note='',
            )

    # ---------------------------------------------------------------
    # 验收标准 1：单条筛选（field_id / worker_id / pest_type）
    # ---------------------------------------------------------------
    def test_filter_by_field_id_only(self):
        self.auth_as_manager()
        response = self.client.get(self.base_url, {'field_id': self.field_a.id})

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body['code'], 'OK')
        self.assertEqual(body['data']['total'], 1)
        self.assertEqual(len(body['data']['items']), 1)
        self.assertEqual(body['data']['items'][0]['log_id'], self.log_a.id)
        self.assertEqual(body['data']['items'][0]['field_name'], '一号水稻田')

    def test_filter_by_worker_id_only(self):
        self.auth_as_manager()
        response = self.client.get(self.base_url, {'worker_id': self.worker_b.id})

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body['data']['total'], 1)
        self.assertEqual(len(body['data']['items']), 1)
        self.assertEqual(body['data']['items'][0]['log_id'], self.log_b.id)
        self.assertEqual(body['data']['items'][0]['worker_name'], '王五')

    def test_filter_by_pest_type_fuzzy_hit(self):
        # icontains 模糊匹配：'二化' 应命中 '二化螟'
        self.auth_as_manager()
        response = self.client.get(self.base_url, {'pest_type': '二化'})

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body['data']['total'], 1)
        self.assertEqual(len(body['data']['items']), 1)
        self.assertEqual(body['data']['items'][0]['log_id'], self.log_a.id)
        self.assertEqual(body['data']['items'][0]['pest_type'], '二化螟')

    def test_filter_by_pest_type_no_hit(self):
        self.auth_as_manager()
        response = self.client.get(self.base_url, {'pest_type': '不存在的虫害'})

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body['data']['total'], 0)
        self.assertEqual(body['data']['items'], [])

    # ---------------------------------------------------------------
    # 验收标准 2：日期筛选（含边界当天）+ start>end → 400
    # ---------------------------------------------------------------
    def test_filter_by_start_date_only(self):
        # log_a=2026-06-07, log_b=2026-06-06；start=06-07 仅保留 log_a
        self.auth_as_manager()
        response = self.client.get(self.base_url, {'start_date': '2026-06-07'})

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body['data']['total'], 1)
        self.assertEqual(body['data']['items'][0]['log_id'], self.log_a.id)

    def test_filter_by_end_date_only(self):
        # end=06-06 仅保留 log_b
        self.auth_as_manager()
        response = self.client.get(self.base_url, {'end_date': '2026-06-06'})

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body['data']['total'], 1)
        self.assertEqual(body['data']['items'][0]['log_id'], self.log_b.id)

    def test_filter_date_range_inclusive_boundary(self):
        # start=end=06-07，操作时间为当天 16:30，应被「含当天边界」命中
        self.auth_as_manager()
        response = self.client.get(
            self.base_url,
            {'start_date': '2026-06-07', 'end_date': '2026-06-07'},
        )

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body['data']['total'], 1)
        self.assertEqual(body['data']['items'][0]['log_id'], self.log_a.id)

    def test_start_date_after_end_date_returns_400(self):
        self.auth_as_manager()
        response = self.client.get(
            self.base_url,
            {'start_date': '2026-06-08', 'end_date': '2026-06-06'},
        )

        self.assertEqual(response.status_code, 400)
        body = response.json()
        self.assertEqual(body['code'], 'VALIDATION_ERROR')
        self.assertIsNone(body['data'])

    # ---------------------------------------------------------------
    # 验收标准 3：分页
    # ---------------------------------------------------------------
    def _create_logs(self, count):
        """额外造 count 条日志（含独立 task，因 Log.task 为 OneToOne），
        operation_time 递减以保证 '-operation_time' 排序稳定可预期。
        返回按返回顺序（最新在前）排列的全部日志 id 列表。"""
        for index in range(count):
            task = Task.objects.create(
                field=self.field_a,
                pest_type='分页虫害',
                priority=Task.PRIORITY_NORMAL,
                status=Task.STATUS_COMPLETED,
                created_by=self.manager,
            )
            Log.objects.create(
                task=task,
                worker=self.worker_a,
                field=self.field_a,
                pest_type='分页虫害',
                operation_time=timezone.make_aware(datetime(2026, 5, index + 1, 10, 0, 0)),
                drug_used='药剂X',
                dosage_actual='1ml/亩',
                photos=PHOTOS,
                note='',
            )

    def test_pagination_second_page(self):
        # 仅针对 pest_type='分页虫害' 这批数据，避免受 setUp 两条数据干扰
        self._create_logs(5)
        self.auth_as_manager()
        response = self.client.get(
            self.base_url,
            {'pest_type': '分页虫害', 'page': 2, 'page_size': 2},
        )

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body['data']['total'], 5)
        self.assertEqual(body['data']['page'], 2)
        self.assertEqual(body['data']['page_size'], 2)
        self.assertEqual(len(body['data']['items']), 2)

        # 全量按 -operation_time 排序后，第 2 页应为第 3、4 条
        all_ids = list(
            Log.objects.filter(pest_type='分页虫害')
            .order_by('-operation_time')
            .values_list('id', flat=True)
        )
        page2_ids = [item['log_id'] for item in body['data']['items']]
        self.assertEqual(page2_ids, all_ids[2:4])

    def test_page_size_effective(self):
        self._create_logs(5)
        self.auth_as_manager()
        response = self.client.get(
            self.base_url,
            {'pest_type': '分页虫害', 'page': 1, 'page_size': 3},
        )

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body['data']['total'], 5)
        self.assertEqual(body['data']['page_size'], 3)
        self.assertEqual(len(body['data']['items']), 3)

    def test_page_size_too_large_returns_400(self):
        self.auth_as_manager()
        response = self.client.get(self.base_url, {'page_size': 101})

        self.assertEqual(response.status_code, 400)
        body = response.json()
        self.assertEqual(body['code'], 'VALIDATION_ERROR')
        self.assertIsNone(body['data'])

    def test_page_size_too_small_returns_400(self):
        self.auth_as_manager()
        response = self.client.get(self.base_url, {'page_size': 0})

        self.assertEqual(response.status_code, 400)
        body = response.json()
        self.assertEqual(body['code'], 'VALIDATION_ERROR')
        self.assertIsNone(body['data'])

    def test_page_less_than_one_returns_400(self):
        self.auth_as_manager()
        response = self.client.get(self.base_url, {'page': 0})

        self.assertEqual(response.status_code, 400)
        body = response.json()
        self.assertEqual(body['code'], 'VALIDATION_ERROR')
        self.assertIsNone(body['data'])

    # ---------------------------------------------------------------
    # 验收标准 4：参数校验（field_id<1 / worker_id<1）
    # ---------------------------------------------------------------
    def test_field_id_less_than_one_returns_400(self):
        self.auth_as_manager()
        response = self.client.get(self.base_url, {'field_id': 0})

        self.assertEqual(response.status_code, 400)
        body = response.json()
        self.assertEqual(body['code'], 'VALIDATION_ERROR')
        self.assertIsNone(body['data'])

    def test_worker_id_less_than_one_returns_400(self):
        self.auth_as_manager()
        response = self.client.get(self.base_url, {'worker_id': 0})

        self.assertEqual(response.status_code, 400)
        body = response.json()
        self.assertEqual(body['code'], 'VALIDATION_ERROR')
        self.assertIsNone(body['data'])

    # ---------------------------------------------------------------
    # 验收标准 6：无匹配时 200 且 items 为空、total=0
    # ---------------------------------------------------------------
    def test_no_match_returns_empty_200(self):
        self.auth_as_manager()
        response = self.client.get(self.base_url, {'field_id': 99999})

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body['code'], 'OK')
        self.assertEqual(body['data']['total'], 0)
        self.assertEqual(body['data']['items'], [])


class LogExportApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.base_url = '/api/v1/logs/export'

        self.manager = User.objects.create_user(username='manager01', password='123456')
        self.worker_user = User.objects.create_user(username='worker01', password='123456')

        self.field_a = Field.objects.create(field_name='一号水稻田', crop_type='水稻')
        self.field_b = Field.objects.create(field_name='三号玉米地', crop_type='玉米')
        self.worker_a = Worker.objects.create(name='李四', skill_tags=['水稻'], area='东区', user=self.worker_user)
        self.worker_b = Worker.objects.create(name='王五', skill_tags=['玉米'], area='南区')

        self.task_a = Task.objects.create(
            field=self.field_a,
            pest_type='二化螟',
            priority=Task.PRIORITY_NORMAL,
            status=Task.STATUS_COMPLETED,
            created_by=self.manager,
        )
        self.task_b = Task.objects.create(
            field=self.field_b,
            pest_type='玉米螟',
            priority=Task.PRIORITY_NORMAL,
            status=Task.STATUS_COMPLETED,
            created_by=self.manager,
        )

        self.log_a = Log.objects.create(
            task=self.task_a,
            worker=self.worker_a,
            field=self.field_a,
            pest_type='二化螟',
            operation_time=timezone.make_aware(datetime(2026, 6, 7, 16, 30, 0)),
            drug_used='氯虫苯甲酰胺',
            dosage_actual='10ml/亩',
            photos=PHOTOS,
            note='喷雾作业完成，天气晴好',
        )
        self.log_b = Log.objects.create(
            task=self.task_b,
            worker=self.worker_b,
            field=self.field_b,
            pest_type='玉米螟',
            operation_time=timezone.make_aware(datetime(2026, 6, 6, 14, 0, 0)),
            drug_used='甲维盐',
            dosage_actual='15ml/亩',
            photos=PHOTOS,
            note='',
        )

    def auth_as_manager(self):
        self.client.force_authenticate(user=self.manager)

    def _assert_excel_valid(self, content, expected_row_count):
        workbook = load_workbook(filename=BytesIO(content))
        worksheet = workbook.active
        self.assertEqual(worksheet.title, '作业日志')
        self.assertEqual(worksheet.max_row, expected_row_count + 1)  # 含表头
        headers = [cell.value for cell in worksheet[1]]
        self.assertEqual(headers, ['日志ID', '地块', '虫害类型', '作业工人', '使用药剂', '实际用量', '作业时间', '备注'])

    def test_export_excel_success(self):
        self.auth_as_manager()
        response = self.client.get(self.base_url, {'format': 'xlsx'})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response['Content-Type'],
            'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        )
        self.assertIn('attachment', response['Content-Disposition'])
        self.assertTrue(response.content.startswith(b'PK'))
        self._assert_excel_valid(response.content, 2)

    def test_export_pdf_success(self):
        self.auth_as_manager()
        response = self.client.get(self.base_url, {'format': 'pdf'})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/pdf')
        self.assertIn('attachment', response['Content-Disposition'])
        self.assertTrue(response.content.startswith(b'%PDF'))

    def test_export_excel_with_filters(self):
        self.auth_as_manager()
        response = self.client.get(
            self.base_url,
            {
                'format': 'xlsx',
                'start_date': '2026-06-07',
                'end_date': '2026-06-07',
                'field_id': self.field_a.id,
                'worker_id': self.worker_a.id,
                'pest_type': '二化螟',
            },
        )

        self.assertEqual(response.status_code, 200)
        self._assert_excel_valid(response.content, 1)
        workbook = load_workbook(filename=BytesIO(response.content))
        worksheet = workbook.active
        second_row = [cell.value for cell in worksheet[2]]
        self.assertEqual(second_row[0], self.log_a.id)
        self.assertEqual(second_row[1], '一号水稻田')
        self.assertEqual(second_row[2], '二化螟')

    def test_export_empty_data_still_returns_valid_files(self):
        Log.objects.all().delete()
        self.auth_as_manager()

        excel_response = self.client.get(self.base_url, {'format': 'xlsx'})
        self.assertEqual(excel_response.status_code, 200)
        self._assert_excel_valid(excel_response.content, 0)

        pdf_response = self.client.get(self.base_url, {'format': 'pdf'})
        self.assertEqual(pdf_response.status_code, 200)
        self.assertTrue(pdf_response.content.startswith(b'%PDF'))

    def test_export_unauthenticated_returns_forbidden(self):
        response = self.client.get(self.base_url, {'format': 'xlsx'})

        self.assertEqual(response.status_code, 403)
        body = response.json()
        self.assertEqual(body['code'], 'FORBIDDEN')

    def test_export_invalid_format_returns_validation_error(self):
        self.auth_as_manager()
        response = self.client.get(self.base_url, {'format': 'docx'})

        self.assertEqual(response.status_code, 400)
        body = response.json()
        self.assertEqual(body['code'], 'VALIDATION_ERROR')
        self.assertIn('format', body['message'])

    def test_export_invalid_date_returns_validation_error(self):
        self.auth_as_manager()
        response = self.client.get(self.base_url, {'format': 'xlsx', 'start_date': 'not-a-date'})

        self.assertEqual(response.status_code, 400)
        body = response.json()
        self.assertEqual(body['code'], 'VALIDATION_ERROR')
        self.assertIsNone(body['data'])

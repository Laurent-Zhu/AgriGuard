import os
import shutil
import tempfile
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import AccessToken

from apps.recognition.models import Image, RecognitionResult
from apps.recognition.services.inference import (
    PestInferenceService,
    compute_confidence_flags,
    reset_inference_service,
)
from apps.users.models import UserProfile


def make_test_image(name='test.png'):
    png_bytes = (
        b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR'
        b'\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02'
        b'\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDAT'
        b'\x08\xd7c\xf8\xcf\xc0\x00\x00\x03\x01\x01'
        b'\x00\xc9\xfe\x92\xef\x00\x00\x00\x00IEND\xaeB`\x82'
    )
    return SimpleUploadedFile(name, png_bytes, content_type='image/png')


@override_settings(
    DATABASES={
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': ':memory:',
        }
    }
)
class RecognitionAPITestCase(TestCase):
    def setUp(self):
        self._media_root = tempfile.mkdtemp()
        self.settings_override = override_settings(MEDIA_ROOT=self._media_root)
        self.settings_override.enable()

        self.user = User.objects.create_user(username='farmer01', password='123456')
        self.manager_user = User.objects.create_user(username='manager01', password='123456')
        self.worker_user = User.objects.create_user(username='worker01', password='123456')
        self._create_profile(self.user, 'Farmer One', UserProfile.ROLE_FARMER)
        self._create_profile(self.manager_user, 'Manager One', UserProfile.ROLE_MANAGER)
        self._create_profile(self.worker_user, 'Worker One', UserProfile.ROLE_WORKER)
        self.client = self._auth_client(self.user)

        os.environ['USE_MOCK_INFERENCE'] = 'true'
        reset_inference_service()

    def tearDown(self):
        self.settings_override.disable()
        shutil.rmtree(self._media_root, ignore_errors=True)
        os.environ.pop('USE_MOCK_INFERENCE', None)
        reset_inference_service()

    def _create_profile(self, user, name, role):
        return UserProfile.objects.create(
            user=user,
            name=name,
            role=role,
            status=UserProfile.STATUS_ACTIVE,
        )

    def _auth_client(self, user):
        client = APIClient()
        token = AccessToken.for_user(user)
        client.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')
        return client

    def test_post_recognition_success(self):
        response = self.client.post(
            '/api/v1/recognition',
            {'image': make_test_image()},
            format='multipart',
        )

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body['code'], 'OK')
        self.assertEqual(body['message'], 'success')
        data = body['data']
        self.assertIn('image_id', data)
        self.assertIn('result_id', data)
        self.assertIn('confidence', data)
        self.assertIn('recommendation_needed', data)
        self.assertIn('manual_review_required', data)
        self.assertEqual(data['model_version'], 'yolo11s-pest-v1')
        self.assertIsInstance(data['recognition_time'], str)

        confidence = data['confidence']
        if confidence >= 0.8:
            self.assertTrue(data['recommendation_needed'])
            self.assertFalse(data['manual_review_required'])
        elif confidence >= 0.5:
            self.assertFalse(data['recommendation_needed'])
            self.assertTrue(data['manual_review_required'])
        else:
            self.assertFalse(data['recommendation_needed'])
            self.assertFalse(data['manual_review_required'])

    def test_confidence_flags_low_confidence(self):
        with patch(
            'apps.recognition.views.get_inference_service',
        ) as mock_get:
            service = PestInferenceService()
            service._use_mock = True
            mock_get.return_value = service
            with patch.object(service, 'predict', return_value={
                'pest_type': None,
                'confidence': 0.31,
                'model_version': 'yolov8n-pest-v1',
                'raw_output': {'mode': 'test'},
            }):
                response = self.client.post(
                    '/api/v1/recognition',
                    {'image': make_test_image()},
                    format='multipart',
                )
        self.assertEqual(response.status_code, 200)
        data = response.json()['data']
        self.assertIsNone(data['pest_type'])
        self.assertFalse(data['recommendation_needed'])
        self.assertFalse(data['manual_review_required'])

    def test_vlm_scientific_name_returns_chinese_display_name(self):
        class LowConfidenceYoloService(PestInferenceService):
            @property
            def is_available(self):
                return True

            def predict(self, image_path):
                return self._predict_with_fallback(image_path)

            def _run_yolo(self, image_path):
                return {
                    'pest_type': None,
                    'confidence': 0.42,
                    'model_version': 'yolo11s-pest-v1',
                    'raw_output': {'boxes': 1},
                    'source': 'yolo',
                }

        class FakeVLMClient:
            def identify(self, image_path):
                return {
                    'pest_type': 'Cnaphalocrocis medinalis',
                    'zh_name': None,
                    'confidence': 0.88,
                    'is_pest': True,
                    'accepted': True,
                    'raw_response': {
                        'pest_type': 'Cnaphalocrocis medinalis',
                        'zh_name': None,
                        'confidence': 0.88,
                        'is_pest': True,
                    },
                    'source': 'vlm',
                    'model_version': 'kimi-k2.6',
                    'model': 'kimi-k2.6',
                }

        service = LowConfidenceYoloService()
        service._use_mock = False
        with patch('apps.recognition.views.get_inference_service', return_value=service):
            with patch(
                'apps.recognition.services.vlm_client.get_vlm_client',
                return_value=FakeVLMClient(),
            ):
                response = self.client.post(
                    '/api/v1/recognition',
                    {'image': make_test_image('vlm-scientific-name.png')},
                    format='multipart',
                )

        self.assertEqual(response.status_code, 200)
        data = response.json()['data']
        self.assertEqual(data['pest_type'], '稻纵卷叶螟')
        self.assertEqual(data['source'], 'vlm')
        self.assertEqual(data['model_version'], 'kimi-k2.6')
        self.assertEqual(data['raw_output']['en_name'], 'Cnaphalocrocis medinalis')
        self.assertEqual(data['raw_output']['zh_name'], '稻纵卷叶螟')
        self.assertEqual(
            data['raw_output']['raw_response']['pest_type'],
            'Cnaphalocrocis medinalis',
        )

    def test_demo_sample_returns_high_confidence_recommendation(self):
        response = self.client.post(
            '/api/v1/recognition',
            {'image': make_test_image('agriguard-demo-corn-borer.jpg')},
            format='multipart',
        )

        self.assertEqual(response.status_code, 200)
        data = response.json()['data']
        self.assertEqual(data['pest_type'], '玉米螟')
        self.assertGreaterEqual(data['confidence'], 0.8)
        self.assertTrue(data['recommendation_needed'])
        self.assertFalse(data['manual_review_required'])
        self.assertIn('demo', data['model_version'])

    def test_demo_brown_plant_hopper_sample_returns_rice_planthopper_label(self):
        response = self.client.post(
            '/api/v1/recognition',
            {'image': make_test_image('agriguard-demo-brown-plant-hopper.jpg')},
            format='multipart',
        )

        self.assertEqual(response.status_code, 200)
        data = response.json()['data']
        self.assertEqual(data['pest_type'], '稻飞虱')
        self.assertGreaterEqual(data['confidence'], 0.8)
        self.assertTrue(data['recommendation_needed'])

    def test_jwt_bearer_token_authentication(self):
        client = self._auth_client(self.user)
        response = client.post(
            '/api/v1/recognition',
            {'image': make_test_image()},
            format='multipart',
        )
        self.assertEqual(response.status_code, 200)

    def test_post_file_too_large_returns_413(self):
        os.environ['MAX_UPLOAD_BYTES'] = '50'
        image = make_test_image()
        response = self.client.post(
            '/api/v1/recognition',
            {'image': image},
            format='multipart',
        )
        os.environ.pop('MAX_UPLOAD_BYTES', None)

        self.assertEqual(response.status_code, 413)
        body = response.json()
        self.assertEqual(body['code'], 'FILE_TOO_LARGE')

    def test_post_unsupported_media_type_returns_415(self):
        bad_file = SimpleUploadedFile(
            'test.txt',
            b'not-an-image',
            content_type='text/plain',
        )
        response = self.client.post(
            '/api/v1/recognition',
            {'image': bad_file},
            format='multipart',
        )

        self.assertEqual(response.status_code, 415)
        body = response.json()
        self.assertEqual(body['code'], 'UNSUPPORTED_MEDIA_TYPE')

    def test_post_model_unavailable_returns_503(self):
        class UnavailableService(PestInferenceService):
            @property
            def is_available(self):
                return False

        with patch(
            'apps.recognition.views.get_inference_service',
            return_value=UnavailableService(),
        ):
            response = self.client.post(
                '/api/v1/recognition',
                {'image': make_test_image()},
                format='multipart',
            )

        self.assertEqual(response.status_code, 503)
        body = response.json()
        self.assertEqual(body['code'], 'MODEL_SERVICE_UNAVAILABLE')

    def test_get_recognition_history(self):
        self.client.post(
            '/api/v1/recognition',
            {'image': make_test_image()},
            format='multipart',
        )

        response = self.client.get('/api/v1/recognition?page=1&page_size=20')
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body['code'], 'OK')
        data = body['data']
        self.assertEqual(data['page'], 1)
        self.assertEqual(data['page_size'], 20)
        self.assertGreaterEqual(data['total'], 1)
        self.assertGreaterEqual(len(data['items']), 1)
        item = data['items'][0]
        self.assertIn('image_id', item)
        self.assertIn('result_id', item)
        self.assertIn('pest_type', item)
        self.assertIn('confidence', item)
        self.assertIn('recommendation_needed', item)
        self.assertIn('manual_review_required', item)
        self.assertIn('model_version', item)
        self.assertIn('recognition_time', item)
        self.assertIn('status', item)
        self.assertIn('upload_time', item)
        self.assertIn('field_name', item)

    def test_post_without_auth_returns_401(self):
        client = APIClient()
        response = client.post(
            '/api/v1/recognition',
            {'image': make_test_image()},
            format='multipart',
        )
        self.assertEqual(response.status_code, 401)

    def test_post_worker_role_returns_403(self):
        client = self._auth_client(self.worker_user)
        response = client.post(
            '/api/v1/recognition',
            {'image': make_test_image()},
            format='multipart',
        )
        self.assertEqual(response.status_code, 403)

    # ------------------------------------------------------------------ AC-2
    def test_post_duplicate_within_10min_returns_existing(self):
        """Same user uploads same image twice within 10 min — second call returns cached record."""
        first = self.client.post(
            '/api/v1/recognition',
            {'image': make_test_image()},
            format='multipart',
        )
        self.assertEqual(first.status_code, 200)
        first_data = first.json()['data']

        with patch('apps.recognition.views.get_inference_service') as mock_svc:
            second = self.client.post(
                '/api/v1/recognition',
                {'image': make_test_image()},
                format='multipart',
            )
            mock_svc.assert_not_called()

        self.assertEqual(second.status_code, 200)
        second_data = second.json()['data']
        self.assertEqual(second_data['image_id'], first_data['image_id'])
        self.assertEqual(second_data['result_id'], first_data['result_id'])

    # ------------------------------------------------------------------ AC-3 (time window)
    def test_post_duplicate_after_10min_runs_inference(self):
        """Same user uploads same image but existing record is older than 10 min — inference runs."""
        first = self.client.post(
            '/api/v1/recognition',
            {'image': make_test_image()},
            format='multipart',
        )
        self.assertEqual(first.status_code, 200)

        # Move existing record's created_at to 11 minutes ago
        Image.objects.filter(pk=first.json()['data']['image_id']).update(
            created_at=timezone.now() - timedelta(minutes=11)
        )

        second = self.client.post(
            '/api/v1/recognition',
            {'image': make_test_image()},
            format='multipart',
        )
        self.assertEqual(second.status_code, 200)
        self.assertNotEqual(second.json()['data']['image_id'], first.json()['data']['image_id'])

    # ------------------------------------------------------------------ AC-3 (different user)
    def test_post_duplicate_different_user_runs_inference(self):
        """Different user uploads same image within 10 min — inference still runs."""
        # Seed an existing completed record owned by uploader_id=99
        import hashlib
        png_bytes = make_test_image().read()
        file_hash = hashlib.sha256(png_bytes).hexdigest()
        img = Image.objects.create(
            original_filename='test.png',
            file_path='recognition/test.png',
            file_size=len(png_bytes),
            file_hash=file_hash,
            uploader_id=99,
            status=Image.STATUS_COMPLETED,
        )
        RecognitionResult.objects.create(
            image=img,
            pest_type='稻飞虱',
            confidence=0.95,
            recommendation_needed=True,
            manual_review_required=False,
            model_version='yolov8n-pest-v1',
            recognition_time=timezone.now(),
        )

        # Current farmer user differs from uploader_id=99
        second = self.client.post(
            '/api/v1/recognition',
            {'image': make_test_image()},
            format='multipart',
        )
        self.assertEqual(second.status_code, 200)
        self.assertNotEqual(second.json()['data']['image_id'], img.pk)

    # ------------------------------------------------------------------ AC-3 (different field)
    def test_post_same_image_different_field_creates_new_record(self):
        """Same image re-uploaded with a different field_id is not a duplicate — a new record is created."""
        first = self.client.post(
            '/api/v1/recognition',
            {'image': make_test_image()},
            format='multipart',
        )
        self.assertEqual(first.status_code, 200)
        first_id = first.json()['data']['image_id']

        second = self.client.post(
            '/api/v1/recognition',
            {'image': make_test_image(), 'field_id': 1},
            format='multipart',
        )
        self.assertEqual(second.status_code, 200)
        second_id = second.json()['data']['image_id']
        self.assertNotEqual(second_id, first_id)
        self.assertEqual(Image.objects.get(pk=second_id).field_id, 1)

    # ------------------------------------------------------------------ AC-4
    def test_get_farmer_only_sees_own_records(self):
        """Farmer token: GET returns only records owned by that farmer."""
        # Seed a record for another user
        Image.objects.create(
            original_filename='other.png',
            file_path='recognition/other.png',
            file_size=100,
            uploader_id=99,
            status=Image.STATUS_COMPLETED,
        )
        # Upload one record as the current farmer
        self.client.post(
            '/api/v1/recognition',
            {'image': make_test_image()},
            format='multipart',
        )

        response = self.client.get('/api/v1/recognition?page=1&page_size=20')
        self.assertEqual(response.status_code, 200)
        data = response.json()['data']
        # All returned items must belong to the current farmer.
        for item in data['items']:
            img = Image.objects.get(pk=item['image_id'])
            self.assertEqual(img.uploader_id, self.user.pk)

    # ------------------------------------------------------------------ AC-5
    def test_get_manager_sees_all_records(self):
        """Manager token: GET returns records from all users."""
        # Seed a record for uploader_id=99
        Image.objects.create(
            original_filename='other.png',
            file_path='recognition/other.png',
            file_size=100,
            uploader_id=99,
            status=Image.STATUS_COMPLETED,
        )
        # Upload one record as farmer
        self.client.post(
            '/api/v1/recognition',
            {'image': make_test_image()},
            format='multipart',
        )

        manager_client = self._auth_client(self.manager_user)
        response = manager_client.get('/api/v1/recognition?page=1&page_size=20')
        self.assertEqual(response.status_code, 200)
        data = response.json()['data']
        uploader_ids = {
            Image.objects.get(pk=item['image_id']).uploader_id
            for item in data['items']
        }
        self.assertIn(self.user.pk, uploader_ids)
        self.assertIn(99, uploader_ids)

    # ------------------------------------------------------------------ AC-6
    def test_get_without_auth_returns_401(self):
        """No token: GET returns 401."""
        client = APIClient()
        response = client.get('/api/v1/recognition')
        self.assertEqual(response.status_code, 401)

    def test_delete_own_recognition_record(self):
        """Farmer can delete an uploaded recognition record and its result."""
        image = self._seed_result('稻飞虱')

        response = self.client.delete(f'/api/v1/recognition/{image.pk}')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['code'], 'OK')
        self.assertFalse(Image.objects.filter(pk=image.pk).exists())
        self.assertFalse(RecognitionResult.objects.filter(image_id=image.pk).exists())

    def test_delete_other_farmer_record_returns_404(self):
        """Farmer cannot delete records owned by another uploader."""
        image = self._seed_result('稻飞虱', uploader_id=99)

        response = self.client.delete(f'/api/v1/recognition/{image.pk}')

        self.assertEqual(response.status_code, 404)
        self.assertTrue(Image.objects.filter(pk=image.pk).exists())

    def test_delete_manager_can_remove_any_record(self):
        """Manager can delete recognition records across uploaders."""
        image = self._seed_result('稻飞虱', uploader_id=99)
        manager_client = self._auth_client(self.manager_user)

        response = manager_client.delete(f'/api/v1/recognition/{image.pk}')

        self.assertEqual(response.status_code, 200)
        self.assertFalse(Image.objects.filter(pk=image.pk).exists())

    def test_delete_without_auth_returns_401(self):
        """No token: DELETE returns 401."""
        image = self._seed_result('稻飞虱')
        client = APIClient()

        response = client.delete(f'/api/v1/recognition/{image.pk}')

        self.assertEqual(response.status_code, 401)

    # ------------------------------------------------------------------ T-PI-003-1 filter tests

    def _seed_result(self, pest_type, uploader_id=None, field_id=None, status=None):
        """Helper: create an Image + RecognitionResult pair."""
        if uploader_id is None:
            uploader_id = self.user.pk
        img = Image.objects.create(
            original_filename='seed.png',
            file_path='recognition/seed.png',
            file_size=100,
            uploader_id=uploader_id,
            field_id=field_id,
            status=status or Image.STATUS_COMPLETED,
        )
        RecognitionResult.objects.create(
            image=img,
            pest_type=pest_type,
            confidence=0.9,
            recommendation_needed=True,
            manual_review_required=False,
            model_version='yolov8n-pest-v1',
            recognition_time=timezone.now(),
        )
        return img

    def test_filter_pest_type_fuzzy(self):
        """Chinese search term is mapped to English DB names: '飞虱' matches the
        hopper record ('brown plant hopper') but not the aphids record."""
        self._seed_result('brown plant hopper')  # 褐飞虱
        self._seed_result('aphids')  # 蚜虫

        response = self.client.get('/api/v1/recognition?pest_type=飞虱')
        self.assertEqual(response.status_code, 200)
        data = response.json()['data']
        self.assertEqual(len(data['items']), 1)
        self.assertEqual(data['items'][0]['pest_type'], 'brown plant hopper')
        self.assertEqual(data['total'], 1)

    def test_filter_status(self):
        """status filter: only returns images with matching status."""
        Image.objects.create(
            original_filename='proc.png',
            file_path='recognition/proc.png',
            file_size=100,
            uploader_id=self.user.pk,
            status=Image.STATUS_PROCESSING,
        )
        self._seed_result('稻飞虱')  # STATUS_COMPLETED

        response = self.client.get('/api/v1/recognition?status=processing')
        self.assertEqual(response.status_code, 200)
        data = response.json()['data']
        self.assertTrue(all(item['status'] == 'processing' for item in data['items']))
        self.assertEqual(data['total'], 1)

    def test_filter_field_id(self):
        """field_id filter: only returns images with matching field_id."""
        self._seed_result('稻飞虱', field_id=1)
        self._seed_result('白粉病', field_id=2)

        response = self.client.get('/api/v1/recognition?field_id=1')
        self.assertEqual(response.status_code, 200)
        data = response.json()['data']
        self.assertEqual(data['total'], 1)
        self.assertEqual(data['items'][0]['field_id'], 1)

    def test_filter_date_range(self):
        """start_date/end_date filter: returns records within range."""
        img = self._seed_result('稻飞虱')
        # Move created_at to a known past time
        past = timezone.now().replace(year=2020, month=1, day=1)
        Image.objects.filter(pk=img.pk).update(created_at=past)

        response = self.client.get(
            '/api/v1/recognition?start_date=2020-01-01T00:00:00Z&end_date=2020-12-31T23:59:59Z'
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()['data']
        self.assertEqual(data['total'], 1)

        response2 = self.client.get(
            '/api/v1/recognition?start_date=2021-01-01T00:00:00Z&end_date=2021-12-31T23:59:59Z'
        )
        self.assertEqual(response2.status_code, 200)
        self.assertEqual(response2.json()['data']['total'], 0)

    def test_filter_invalid_status_returns_400(self):
        """Unknown status value returns 400."""
        response = self.client.get('/api/v1/recognition?status=unknown')
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()['code'], 'VALIDATION_ERROR')

    def test_filter_invalid_field_id_returns_400(self):
        """Non-integer field_id returns 400."""
        response = self.client.get('/api/v1/recognition?field_id=abc')
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()['code'], 'VALIDATION_ERROR')

    def test_filter_invalid_date_format_returns_400(self):
        """Malformed date string returns 400."""
        response = self.client.get('/api/v1/recognition?start_date=not-a-date')
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()['code'], 'VALIDATION_ERROR')

    def test_filter_start_date_after_end_date_returns_400(self):
        """start_date > end_date returns 400."""
        response = self.client.get(
            '/api/v1/recognition?start_date=2025-12-31T00:00:00Z&end_date=2025-01-01T00:00:00Z'
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()['code'], 'VALIDATION_ERROR')

    def test_filter_combined_and_logic(self):
        """Multiple filters combine with AND logic; total reflects filtered count."""
        self._seed_result('brown plant hopper', field_id=1)  # 褐飞虱
        self._seed_result('brown plant hopper', field_id=2)
        self._seed_result('aphids', field_id=1)  # 蚜虫

        response = self.client.get('/api/v1/recognition?pest_type=褐飞虱&field_id=1')
        self.assertEqual(response.status_code, 200)
        data = response.json()['data']
        self.assertEqual(data['total'], 1)
        self.assertEqual(data['items'][0]['field_id'], 1)
        self.assertIn('brown plant hopper', data['items'][0]['pest_type'])

import hashlib
import os
import tempfile
from datetime import timedelta

from django.conf import settings
from django.core.files.storage import default_storage
from django.db.models import Q
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from rest_framework import permissions
from rest_framework.exceptions import AuthenticationFailed, NotAuthenticated, PermissionDenied, ValidationError
from rest_framework.views import APIView
from rest_framework_simplejwt.authentication import JWTAuthentication

from apps.fields.models import Field
from apps.users.models import UserProfile
from apps.users.permissions import is_manager_user
from apps.users.profile_utils import ensure_user_profile

from .pest_names import get_english_pest_names

from .models import Image, RecognitionResult
from .responses import api_error, api_response
from .serializers import FileTooLargeError, ImageUploadSerializer, UnsupportedMediaTypeError
from .services.inference import (
    ModelServiceUnavailable,
    compute_confidence_flags,
    get_demo_prediction,
    get_inference_service,
)


def _raw_source(raw_output):
    if isinstance(raw_output, dict):
        return raw_output.get('source') or raw_output.get('mode') or 'yolo'
    return 'yolo'


def _is_worker_user(user):
    profile = ensure_user_profile(user)
    return profile is not None and profile.role == UserProfile.ROLE_WORKER


class RecognitionView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [permissions.IsAuthenticated]

    def handle_exception(self, exc):
        if isinstance(exc, (AuthenticationFailed, NotAuthenticated)):
            return api_error('UNAUTHORIZED', 'Authentication credentials were not provided.', 401)
        if isinstance(exc, PermissionDenied):
            return api_error('FORBIDDEN', 'Role is not allowed to upload images.', 403)
        return super().handle_exception(exc)

    def post(self, request):
        serializer = ImageUploadSerializer(data=request.data)
        try:
            serializer.is_valid(raise_exception=True)
        except FileTooLargeError:
            return api_error('FILE_TOO_LARGE', 'Image exceeds size limit', 413)
        except UnsupportedMediaTypeError:
            return api_error('UNSUPPORTED_MEDIA_TYPE', 'Only jpg/jpeg/png/bmp images are supported', 415)
        except ValidationError:
            return api_error('VALIDATION_ERROR', 'Image file is required', 400)

        image_file = serializer.validated_data['image']
        field_id = serializer.validated_data.get('field_id')
        if field_id is not None:
            try:
                field = Field.objects.get(pk=field_id)
            except Field.DoesNotExist:
                return api_error('VALIDATION_ERROR', 'field_id does not exist', 400)
            if field.status != Field.STATUS_ACTIVE:
                return api_error('VALIDATION_ERROR', '地块已停用，无法选择', 400)
        if _is_worker_user(request.user):
            raise PermissionDenied('Role is not allowed to upload images.')

        uploader_id = request.user.pk

        file_bytes = image_file.read()
        file_hash = hashlib.sha256(file_bytes).hexdigest()
        image_file.seek(0)

        dedup_window = timezone.now() - timedelta(minutes=10)
        existing = (
            Image.objects.filter(
                uploader_id=uploader_id,
                file_hash=file_hash,
                field_id=field_id,
                status=Image.STATUS_COMPLETED,
                created_at__gte=dedup_window,
            )
            .select_related('result')
            .first()
        )
        if existing is not None:
            result = getattr(existing, 'result', None)
            if result is not None:
                return api_response(
                    {
                        'image_id': existing.pk,
                        'result_id': result.pk,
                        'pest_type': result.pest_type,
                        'confidence': result.confidence,
                        'recommendation_needed': result.recommendation_needed,
                        'manual_review_required': result.manual_review_required,
                        'model_version': result.model_version,
                        'source': _raw_source(result.raw_output),
                        'raw_output': result.raw_output,
                        'recognition_time': result.recognition_time.isoformat(),
                    }
                )

        saved_path = default_storage.save(f'recognition/{image_file.name}', image_file)
        image = Image.objects.create(
            original_filename=image_file.name,
            file_path=saved_path,
            file_size=image_file.size,
            file_hash=file_hash,
            uploader_id=uploader_id,
            field_id=field_id,
            status=Image.STATUS_PROCESSING,
        )

        inference = get_demo_prediction(image_file.name)
        if inference is None:
            service = get_inference_service()
            if not service.is_available:
                image.status = Image.STATUS_FAILED
                image.save(update_fields=['status'])
                return api_error(
                    'MODEL_SERVICE_UNAVAILABLE',
                    'Recognition model service is unavailable',
                    503,
                )

            temp_path = None
            try:
                _, extension = os.path.splitext(image_file.name)
                with default_storage.open(saved_path, 'rb') as stored_file:
                    with tempfile.NamedTemporaryFile(suffix=extension, delete=False) as tmp:
                        for chunk in stored_file.chunks():
                            tmp.write(chunk)
                        temp_path = tmp.name

                inference = service.predict(temp_path)
            except ModelServiceUnavailable:
                image.status = Image.STATUS_FAILED
                image.save(update_fields=['status'])
                return api_error(
                    'MODEL_SERVICE_UNAVAILABLE',
                    'Recognition model service is unavailable',
                    503,
                )
            finally:
                if temp_path and os.path.exists(temp_path):
                    os.remove(temp_path)

        confidence = float(inference['confidence'])
        recommendation_needed, manual_review_required = compute_confidence_flags(confidence)
        pest_type = inference.get('pest_type')
        # Only apply the YOLO confidence gate for YOLO results; fallback tiers
        # (inaturalist, vlm) manage their own thresholds before returning.
        if inference.get('source', 'yolo') == 'yolo' and confidence < 0.8:
            pest_type = None

        result = RecognitionResult.objects.create(
            image=image,
            pest_type=pest_type,
            confidence=confidence,
            recommendation_needed=recommendation_needed,
            manual_review_required=manual_review_required,
            model_version=inference['model_version'],
            recognition_time=timezone.now(),
            raw_output=inference.get('raw_output'),
        )

        image.status = Image.STATUS_COMPLETED
        image.save(update_fields=['status'])

        return api_response(
            {
                'image_id': image.pk,
                'result_id': result.pk,
                'pest_type': pest_type,
                'confidence': confidence,
                'recommendation_needed': recommendation_needed,
                'manual_review_required': manual_review_required,
                'model_version': result.model_version,
                'source': inference.get('source') or _raw_source(result.raw_output),
                'raw_output': result.raw_output,
                'recognition_time': result.recognition_time.isoformat(),
            }
        )

    def get(self, request):
        try:
            page = max(int(request.query_params.get('page', 1)), 1)
            page_size = max(int(request.query_params.get('page_size', 20)), 1)
        except ValueError:
            return api_error('VALIDATION_ERROR', 'Invalid pagination parameters', 400)

        # --- filter param validation ---
        pest_type = request.query_params.get('pest_type')
        status_filter = request.query_params.get('status')
        field_id_raw = request.query_params.get('field_id')
        start_date_raw = request.query_params.get('start_date')
        end_date_raw = request.query_params.get('end_date')

        valid_statuses = {c[0] for c in Image.STATUS_CHOICES}
        if status_filter is not None and status_filter not in valid_statuses:
            return api_error('VALIDATION_ERROR', f'Invalid status value: {status_filter}', 400)

        field_id = None
        if field_id_raw is not None:
            try:
                field_id = int(field_id_raw)
            except ValueError:
                return api_error('VALIDATION_ERROR', 'field_id must be an integer', 400)

        start_date = None
        if start_date_raw is not None:
            start_date = parse_datetime(start_date_raw)
            if start_date is None:
                return api_error('VALIDATION_ERROR', 'Invalid start_date format, expected ISO 8601', 400)

        end_date = None
        if end_date_raw is not None:
            end_date = parse_datetime(end_date_raw)
            if end_date is None:
                return api_error('VALIDATION_ERROR', 'Invalid end_date format, expected ISO 8601', 400)

        if start_date is not None and end_date is not None and start_date > end_date:
            return api_error('VALIDATION_ERROR', 'start_date must not be later than end_date', 400)

        # --- build queryset ---
        if is_manager_user(request.user):
            queryset = Image.objects.all().select_related('result')
        else:
            queryset = Image.objects.filter(
                uploader_id=request.user.pk,
            ).select_related('result')

        if pest_type is not None:
            en_names = get_english_pest_names(pest_type)
            # Always search the original term (matches Chinese records from demo/mock)
            # plus any translated English names (matches real YOLO records)
            all_terms = {pest_type} | set(en_names)
            q = Q()
            for name in all_terms:
                q |= Q(result__pest_type__icontains=name)
            queryset = queryset.filter(q)
        if status_filter is not None:
            queryset = queryset.filter(status=status_filter)
        if field_id is not None:
            queryset = queryset.filter(field_id=field_id)
        if start_date is not None:
            queryset = queryset.filter(created_at__gte=start_date)
        if end_date is not None:
            queryset = queryset.filter(created_at__lte=end_date)

        total = queryset.count()
        start = (page - 1) * page_size
        end = start + page_size

        page_images = list(queryset[start:end])

        # Batch-fetch field names for this page (field_id is IntegerField, not FK)
        field_ids = {img.field_id for img in page_images if img.field_id is not None}
        if field_ids:
            from apps.fields.models import Field
            field_map = {f.pk: f.field_name for f in Field.objects.filter(pk__in=field_ids)}
        else:
            field_map = {}

        items = []
        for image in page_images:
            result = getattr(image, 'result', None)
            image_url = (
                f"{settings.MEDIA_URL}{image.file_path}" if image.file_path else None
            )
            items.append(
                {
                    'image_id': image.pk,
                    'result_id': result.pk if result else None,
                    'pest_type': result.pest_type if result else None,
                    'confidence': result.confidence if result else 0.0,
                    'recommendation_needed': result.recommendation_needed if result else False,
                    'manual_review_required': result.manual_review_required if result else False,
                    'model_version': result.model_version if result else None,
                    'source': _raw_source(result.raw_output) if result else None,
                    'raw_output': result.raw_output if result else None,
                    'recognition_time': result.recognition_time.isoformat() if result else None,
                    'status': image.status,
                    'upload_time': image.created_at.isoformat(),
                    'field_id': image.field_id,
                    'field_name': field_map.get(image.field_id),
                    'image_url': image_url,
                }
            )

        return api_response(
            {
                'items': items,
                'page': page,
                'page_size': page_size,
                'total': total,
            }
        )

    def delete(self, request, image_id):
        queryset = Image.objects.all()
        if not is_manager_user(request.user):
            queryset = queryset.filter(
                uploader_id=request.user.pk,
            )

        try:
            image = queryset.get(pk=image_id)
        except Image.DoesNotExist:
            return api_error('RECOGNITION_NOT_FOUND', 'Recognition record not found', 404)

        file_path = image.file_path
        image.delete()
        if file_path and default_storage.exists(file_path):
            default_storage.delete(file_path)

        return api_response(None, message='deleted')

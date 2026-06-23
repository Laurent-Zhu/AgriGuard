import os

from rest_framework import serializers
from rest_framework.exceptions import APIException

ALLOWED_CONTENT_TYPES = {
    'image/jpeg',
    'image/png',
    'image/bmp',
}
ALLOWED_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.bmp'}


def max_upload_bytes() -> int:
    return int(os.getenv('MAX_UPLOAD_BYTES', str(10 * 1024 * 1024)))


class FileTooLargeError(APIException):
    status_code = 413
    default_code = 'FILE_TOO_LARGE'
    default_detail = 'Image exceeds size limit'


class UnsupportedMediaTypeError(APIException):
    status_code = 415
    default_code = 'UNSUPPORTED_MEDIA_TYPE'
    default_detail = 'Only jpg/jpeg/png/bmp images are supported'


class ImageUploadSerializer(serializers.Serializer):
    image = serializers.FileField(required=True)
    field_id = serializers.IntegerField(required=False, allow_null=True)

    def validate_image(self, uploaded_file):
        content_type = getattr(uploaded_file, 'content_type', '') or ''
        extension = os.path.splitext(getattr(uploaded_file, 'name', ''))[1].lower()

        if content_type not in ALLOWED_CONTENT_TYPES and extension not in ALLOWED_EXTENSIONS:
            raise UnsupportedMediaTypeError()

        if uploaded_file.size > max_upload_bytes():
            raise FileTooLargeError()

        return uploaded_file

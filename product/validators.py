from django.conf import settings
from django.core.exceptions import ValidationError


def validate_image_size(file):
    """Reject uploaded images larger than settings.MAX_IMAGE_UPLOAD_SIZE (5 MB)."""
    limit = getattr(settings, 'MAX_IMAGE_UPLOAD_SIZE', 5 * 1024 * 1024)
    if file.size > limit:
        raise ValidationError(f'Image too large. The maximum size is {limit // (1024 * 1024)} MB.')

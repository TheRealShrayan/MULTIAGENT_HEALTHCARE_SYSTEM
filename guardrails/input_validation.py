
import io
import re

from PIL import Image, UnidentifiedImageError

from .config import get_settings


class InputValidationError(ValueError):
    def __init__(self, code: str, message: str, status_code: int = 400):
        super().__init__(message)
        self.code = code
        self.status_code = status_code


def validate_message(message: str) -> str:
    settings = get_settings()

    if not isinstance(message, str):
        raise InputValidationError("INVALID_MESSAGE", "Message must be text.")

    message = message.strip()

    if not message:
        raise InputValidationError("EMPTY_MESSAGE", "Message cannot be empty.")

    if len(message) > settings.max_message_chars:
        raise InputValidationError(
            "MESSAGE_TOO_LONG",
            f"Message exceeds {settings.max_message_chars} characters.",
            413,
        )

    if not any(char.isprintable() for char in message):
        raise InputValidationError(
            "INVALID_MESSAGE", "Message contains no printable characters."
        )

    return message


def validate_identifier(value: str, field_name: str = "identifier") -> str:
    if not isinstance(value, str):
        raise InputValidationError(
            "INVALID_IDENTIFIER", f"{field_name} must be text."
        )

    value = value.strip()
    settings = get_settings()

    if not value or len(value) > settings.max_identifier_chars:
        raise InputValidationError(
            "INVALID_IDENTIFIER", f"{field_name} has an invalid length."
        )

    if not re.fullmatch(r"[A-Za-z0-9_-]+", value):
        raise InputValidationError(
            "INVALID_IDENTIFIER",
            f"{field_name} contains unsupported characters.",
        )

    return value


def validate_image_bytes(
    data: bytes,
    filename: str = "",
    content_type: str = "",
) -> Image.Image:
    settings = get_settings()

    if not isinstance(data, bytes) or not data:
        raise InputValidationError("EMPTY_IMAGE", "Image upload is empty.")

    if len(data) > settings.max_upload_bytes:
        raise InputValidationError(
            "IMAGE_TOO_LARGE", "Image exceeds the upload size limit.", 413
        )

    allowed_types = {"image/jpeg", "image/png", "image/webp"}

    if content_type and content_type.lower() not in allowed_types:
        raise InputValidationError(
            "UNSUPPORTED_IMAGE_TYPE", "Unsupported image content type.", 415
        )

    try:
        with Image.open(io.BytesIO(data)) as image:
            if image.format not in {"JPEG", "PNG", "WEBP"}:
                raise InputValidationError(
                    "UNSUPPORTED_IMAGE_TYPE", "Unsupported image format.", 415
                )

            width, height = image.size

            if width < settings.min_image_dimension or height < settings.min_image_dimension:
                raise InputValidationError(
                    "IMAGE_DIMENSIONS_TOO_SMALL", "Image dimensions are too small."
                )

            if width * height > settings.max_image_pixels:
                raise InputValidationError(
                    "IMAGE_PIXELS_TOO_LARGE", "Image dimensions exceed the pixel limit.", 413
                )

            image.verify()

        with Image.open(io.BytesIO(data)) as image:
            return image.convert("RGB")

    except InputValidationError:
        raise
    except (UnidentifiedImageError, OSError, ValueError):
        raise InputValidationError(
            "INVALID_IMAGE", "Uploaded file is not a valid supported image."
        ) from None


def validate_audio_bytes(data: bytes) -> bytes:
    settings = get_settings()

    if not isinstance(data, bytes) or not data:
        raise InputValidationError("EMPTY_AUDIO", "Audio upload is empty.")

    if len(data) > settings.max_audio_bytes:
        raise InputValidationError(
            "AUDIO_TOO_LARGE", "Audio exceeds the upload size limit.", 413
        )

    return data

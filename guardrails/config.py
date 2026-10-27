
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    # G1: Input validation
    max_message_chars: int = 4000
    max_identifier_chars: int = 64
    max_upload_bytes: int = 10 * 1024 * 1024  # 10 MB
    max_audio_bytes: int = 10 * 1024 * 1024   # 10 MB
    max_image_pixels: int = 20_000_000
    min_image_dimension: int = 16

    # G5: ECG output validation
    ecg_min_top_prob: float = 0.60
    ecg_min_margin: float = 0.15

    # G8: Reliability
    request_timeout_s: float = 30.0


_settings = Settings()


def get_settings() -> Settings:
    return _settings

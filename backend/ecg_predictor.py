"""
Lifelink AI — ECG Image Prediction Module

Loads the trained ECG CNN and predicts one of four
ECG image classes.

This is an experimental hackathon model, not a
clinically validated diagnostic system.
"""

import json
from io import BytesIO
from pathlib import Path

import numpy as np
import tensorflow as tf
from PIL import Image, UnidentifiedImageError


# --------------------------------------------------
# Model artifact paths
# --------------------------------------------------

MODEL_DIR = Path(__file__).resolve().parent / "models" / "ecg"

MODEL_PATH = MODEL_DIR / "ecg_model.keras"
CLASS_NAMES_PATH = MODEL_DIR / "class_names.json"
PREPROCESSING_PATH = MODEL_DIR / "preprocessing.json"


# --------------------------------------------------
# Cached model
# Load it once, not for every uploaded image.
# --------------------------------------------------

_model = None
_class_names = None
_image_size = (224, 224)


def load_ecg_model():
    """Load the saved model and its configuration."""

    global _model, _class_names, _image_size

    if _model is not None:
        return _model, _class_names

    # Check that all required artifacts exist.
    required_files = [
        MODEL_PATH,
        CLASS_NAMES_PATH,
        PREPROCESSING_PATH,
    ]

    for path in required_files:
        if not path.is_file():
            raise FileNotFoundError(
                f"Required ECG artifact not found: {path}"
            )

    # Load class labels in the exact order used during training.
    with open(CLASS_NAMES_PATH, "r", encoding="utf-8") as file:
        class_names = json.load(file)

    if not isinstance(class_names, list) or not class_names:
        raise ValueError("class_names.json must contain a non-empty list.")

    # Load preprocessing configuration.
    with open(PREPROCESSING_PATH, "r", encoding="utf-8") as file:
        preprocessing = json.load(file)

    image_size = tuple(preprocessing.get("image_size", [224, 224]))

    if len(image_size) != 2:
        raise ValueError("Invalid image_size in preprocessing.json.")

    # Load the trained Keras model.
    model = tf.keras.models.load_model(
        MODEL_PATH,
        compile=False
    )

    # Protect against accidentally mismatching the artifacts.
    output_classes = model.output_shape[-1]

    if output_classes != len(class_names):
        raise ValueError(
            f"Model outputs {output_classes} classes, "
            f"but class_names.json contains {len(class_names)}."
        )

    # Cache artifacts only after successful validation.
    _model = model
    _class_names = class_names
    _image_size = image_size

    print("ECG model loaded successfully.")
    print("Input shape:", model.input_shape)
    print("Classes:", class_names)

    return _model, _class_names


# --------------------------------------------------
# Predict an ECG image from uploaded bytes
# --------------------------------------------------

def predict_ecg_image(image_bytes: bytes) -> dict:
    """
    Predict the class of an ECG image.

    Args:
        image_bytes: Raw bytes read from an uploaded image.

    Returns:
        Dictionary containing the predicted class and
        the model scores for every class.
    """

    if not image_bytes:
        raise ValueError("The uploaded image is empty.")

    model, class_names = load_ecg_model()

    # Decode the uploaded image and convert it to RGB.
    try:
        with Image.open(BytesIO(image_bytes)) as image:
            image = image.convert("RGB")
            image = image.resize(
                (_image_size[1], _image_size[0]),
                Image.Resampling.BILINEAR
            )
            image_array = np.asarray(
                image,
                dtype=np.float32
            )

    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise ValueError(
            "Invalid or unsupported image. Upload a valid ECG image."
        ) from exc

    # Shape: (1, height, width, 3)
    batch = np.expand_dims(image_array, axis=0)

    # The saved model already contains its normalization layer.
    scores = model.predict(batch, verbose=0)[0]

    if not np.all(np.isfinite(scores)):
        raise RuntimeError("The model produced invalid prediction scores.")

    predicted_index = int(np.argmax(scores))

    return {
        "predicted_class": class_names[predicted_index],
        "model_score": float(scores[predicted_index]),
        "class_scores": {
            name: float(score)
            for name, score in zip(class_names, scores)
        },
        "disclaimer": (
            "Experimental ECG image classifier for a hackathon. "
            "This prediction is not a medical diagnosis."
        ),
    }
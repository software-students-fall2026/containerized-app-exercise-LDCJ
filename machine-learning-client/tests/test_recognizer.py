"""Tests for reading MediaPipe's results."""

from types import SimpleNamespace
from unittest.mock import MagicMock

import cv2
import numpy as np

from ml_client.recognizer import decode_image, predict, read_result


def test_reads_a_known_gesture():
    """A Victory gesture becomes scissors with its score."""
    gesture = SimpleNamespace(category_name="Victory", score=0.9)
    result = SimpleNamespace(gestures=[[gesture]], handedness=[], hand_landmarks=[[]])
    assert read_result(result)["move"] == "scissors"
    assert read_result(result)["confidence"] == 0.9


def test_no_hand_in_photo():
    """No hand found means no_hand."""
    result = SimpleNamespace(gestures=[], handedness=[], hand_landmarks=[])
    assert read_result(result)["move"] == "no_hand"


def test_bad_image_bytes():
    """Bytes that are not a picture cannot be decoded."""
    assert decode_image(b"not a picture") is None


def test_predict_with_a_real_image():
    """A real (all black) photo goes through the whole pipeline."""
    _, photo = cv2.imencode(".jpg", np.zeros((10, 10, 3), dtype=np.uint8))
    model = MagicMock()
    model.recognize.return_value = SimpleNamespace(
        gestures=[], handedness=[], hand_landmarks=[]
    )
    assert predict(model, photo.tobytes())["move"] == "no_hand"

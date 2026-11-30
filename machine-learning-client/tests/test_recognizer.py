"""Tests for reading MediaPipe's results."""

from types import SimpleNamespace
from unittest.mock import MagicMock

import cv2
import numpy as np

from ml_client.recognizer import decode_image, predict, read_result


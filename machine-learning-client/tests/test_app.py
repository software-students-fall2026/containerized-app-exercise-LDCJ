"""Tests for the ML client's web routes."""

import io
from unittest.mock import MagicMock

from pymongo.errors import PyMongoError

from ml_client import app as app_module


def post_photo(monkeypatch, prediction, database=None):
    """Send a fake photo to /predict, with the model's answer decided ahead of time."""
    monkeypatch.setattr(app_module.recognizer, "predict", lambda *_: prediction)
    client = app_module.create_app(MagicMock(), database or MagicMock()).test_client()
    photo = {"image": (io.BytesIO(b"fake photo"), "hand.jpg")}
    return client.post("/predict", data=photo, content_type="multipart/form-data")


def test_health():
    """The health check answers ok."""
    client = app_module.create_app(MagicMock(), MagicMock()).test_client()
    assert client.get("/health").get_json() == {"status": "ok"}


def test_rock_is_returned_and_saved(monkeypatch):
    """A rock prediction comes back to the web app and is saved."""
    database = MagicMock()
    rock = {"move": "rock", "confidence": 0.95, "gesture": "Closed_Fist"}
    response = post_photo(monkeypatch, rock, database)
    assert response.get_json() == {"move": "rock", "confidence": 0.95}
    database.insert_one.assert_called_once()


def test_missing_photo():
    """Asking without a photo is an error."""
    client = app_module.create_app(MagicMock(), MagicMock()).test_client()
    assert client.post("/predict").status_code == 400


def test_unreadable_photo(monkeypatch):
    """A file that is not a picture is an error."""
    assert post_photo(monkeypatch, None).status_code == 400


def test_no_hand(monkeypatch):
    """No hand in the photo gives a 422."""
    no_hand = {"move": "no_hand", "confidence": 0.0, "gesture": None}
    assert post_photo(monkeypatch, no_hand).status_code == 422


def test_database_down_still_answers(monkeypatch):
    """If MongoDB is down, the player still gets their move."""
    database = MagicMock()
    database.insert_one.side_effect = PyMongoError("down")
    paper = {"move": "paper", "confidence": 0.9, "gesture": "Open_Palm"}
    assert post_photo(monkeypatch, paper, database).status_code == 200

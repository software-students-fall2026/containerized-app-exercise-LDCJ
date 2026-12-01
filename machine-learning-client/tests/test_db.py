"""Tests for the database helpers."""

from unittest.mock import MagicMock

from ml_client import db


def test_collection_name(monkeypatch):
    """Predictions go into the predictions collection of MONGO_DBNAME."""
    monkeypatch.setenv("MONGO_DBNAME", "test_rps")
    assert db.get_collection().full_name == "test_rps.predictions"


def test_save_prediction():
    """A saved prediction keeps the move and gets a time."""
    collection = MagicMock()
    saved = db.save_prediction(
        collection, {"move": "rock", "confidence": 0.9, "gesture": "Closed_Fist"}
    )
    assert saved["move"] == "rock"
    assert "created_at" in saved
    collection.insert_one.assert_called_once_with(saved)

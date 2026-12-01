"""Tests for the web app routes."""

import io
from datetime import datetime, timezone
from unittest.mock import Mock

import requests
from pymongo.errors import PyMongoError


def log_in(client, username="leo"):
    """Put a username in the session, as if that user had already logged in."""
    with client.session_transaction() as flask_session:
        flask_session["username"] = username


def sign_up(client, username="leo", password="secret123"):
    """Fill in and submit the create account form."""
    return client.post("/register", data={"username": username, "password": password})


def fake_agent(monkeypatch, result):
    """Make the gesture agent reply with the given result, without a real request."""
    response = Mock()
    response.json.return_value = result
    monkeypatch.setattr("app.requests.post", Mock(return_value=response))


def fake_opponent(monkeypatch, move):
    """Make the opponent always play the given move instead of a random one."""
    monkeypatch.setattr("app.random.choice", lambda moves: move)


def send_photo(client, content_type="image/jpeg", data=b"fake image bytes"):
    """Post a fake photo to the play route the same way the browser does."""
    return client.post(
        "/api/plays",
        data={"image": (io.BytesIO(data), "hand.jpg", content_type)},
        content_type="multipart/form-data",
    )


def test_register_page(client):
    """The create account page loads."""
    response = client.get("/register")
    assert response.status_code == 200
    assert b"Create account" in response.data


def test_register_creates_user(client, app):
    """Signing up saves the user with a hashed password and logs them in."""
    response = sign_up(client, "leo", "secret123")

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/")
    saved = app.db.users.find_one({"username": "leo"})
    assert saved is not None
    assert saved["password_hash"] != "secret123"
    assert b"Logged in as" in client.get("/").data


def test_register_missing_fields(client, app):
    """Signing up without a password is rejected and no user is saved."""
    response = sign_up(client, "leo", "")

    assert response.status_code == 400
    assert b"Enter a username and a password." in response.data
    assert app.db.users.count_documents({}) == 0


def test_register_username_taken(client, app):
    """The same username cannot be registered twice."""
    sign_up(client, "leo", "secret123")

    response = sign_up(client, "leo", "another456")

    assert response.status_code == 400
    assert b"already taken" in response.data
    assert app.db.users.count_documents({}) == 1


def test_login_page(client):
    """The login page loads."""
    response = client.get("/login")
    assert response.status_code == 200
    assert b"Log in" in response.data


def test_login_success(client):
    """The right username and password open the game page."""
    sign_up(client, "leo", "secret123")
    client.get("/logout")

    response = client.post("/login", data={"username": "leo", "password": "secret123"})

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/")
    assert client.get("/").status_code == 200


def test_login_wrong_password(client):
    """A wrong password is rejected and the user stays logged out."""
    sign_up(client, "leo", "secret123")
    client.get("/logout")

    response = client.post("/login", data={"username": "leo", "password": "wrong"})

    assert response.status_code == 401
    assert b"Wrong username or password." in response.data
    assert client.get("/").status_code == 302


def test_login_unknown_user(client):
    """A username that was never registered is rejected."""
    response = client.post("/login", data={"username": "nobody", "password": "x"})
    assert response.status_code == 401
    assert b"Wrong username or password." in response.data


def test_logout(client):
    """After logging out, the game page sends the user back to the login page."""
    log_in(client)

    response = client.get("/logout")

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")
    assert client.get("/").status_code == 302


def test_home_page_requires_login(client):
    """Without logging in, the home page redirects to the login page."""
    response = client.get("/")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")


def test_home_page(client):
    """The home page loads and shows the game title and the user's name."""
    log_in(client, "leo")

    response = client.get("/")

    assert response.status_code == 200
    assert b"Rock Paper Scissors" in response.data
    assert b"/history" in response.data
    assert b"leo" in response.data


def test_play_requires_login(client, app):
    """Without logging in, a round is refused and nothing is saved."""
    response = send_photo(client)
    assert response.status_code == 401
    assert "Log in" in response.get_json()["error"]
    assert app.db.games.count_documents({}) == 0


def test_play_win(client, app, monkeypatch):
    """Rock beats scissors, and the round is saved under the user's name."""
    log_in(client, "leo")
    fake_agent(monkeypatch, {"move": "rock", "confidence": 0.9})
    fake_opponent(monkeypatch, "scissors")

    response = send_photo(client)

    assert response.status_code == 200
    assert response.get_json() == {
        "player_move": "rock",
        "opponent_move": "scissors",
        "outcome": "win",
        "confidence": 0.9,
    }
    saved = app.db.games.find_one()
    assert saved["outcome"] == "win"
    assert saved["username"] == "leo"
    assert saved["image_size"] == len(b"fake image bytes")


def test_play_loss(client, monkeypatch):
    """Rock loses to paper."""
    log_in(client)
    fake_agent(monkeypatch, {"move": "rock"})
    fake_opponent(monkeypatch, "paper")

    response = send_photo(client)

    assert response.status_code == 200
    assert response.get_json()["outcome"] == "loss"
    assert response.get_json()["confidence"] is None


def test_play_tie(client, monkeypatch):
    """The same move on both sides is a tie."""
    log_in(client)
    fake_agent(monkeypatch, {"move": "paper"})
    fake_opponent(monkeypatch, "paper")

    response = send_photo(client)

    assert response.status_code == 200
    assert response.get_json()["outcome"] == "tie"
    assert response.get_json()["player_move"] == "paper"


def test_play_without_image(client, app):
    """A request with no photo is rejected and nothing is saved."""
    log_in(client)

    response = client.post("/api/plays")

    assert response.status_code == 400
    assert "error" in response.get_json()
    assert app.db.games.count_documents({}) == 0


def test_play_wrong_file_type(client):
    """A file that is not an image is rejected."""
    log_in(client)

    response = send_photo(client, content_type="text/plain")

    assert response.status_code == 400
    assert "error" in response.get_json()
    assert "JPEG" in response.get_json()["error"]


def test_play_empty_image(client):
    """An empty photo is rejected."""
    log_in(client)

    response = send_photo(client, data=b"")

    assert response.status_code == 400
    assert "error" in response.get_json()
    assert "non-empty" in response.get_json()["error"]


def test_play_agent_down(client, app, monkeypatch):
    """If the agent cannot be reached, the route answers 502 and saves nothing."""
    log_in(client)
    monkeypatch.setattr("app.requests.post", Mock(side_effect=requests.ConnectionError))

    response = send_photo(client)

    assert response.status_code == 502
    assert "error" in response.get_json()
    assert app.db.games.count_documents({}) == 0


def test_play_unknown_move(client, app, monkeypatch):
    """A move that is not rock, paper or scissors is rejected."""
    log_in(client)
    fake_agent(monkeypatch, {"move": "lizard"})

    response = send_photo(client)

    assert response.status_code == 502
    assert "unknown hand gesture" in response.get_json()["error"]
    assert app.db.games.count_documents({}) == 0


def test_play_agent_reply_not_a_dictionary(client, monkeypatch):
    """A reply from the agent in the wrong shape is rejected."""
    log_in(client)
    fake_agent(monkeypatch, ["rock"])

    response = send_photo(client)

    assert response.status_code == 502
    assert "error" in response.get_json()
    assert "unknown hand gesture" in response.get_json()["error"]


def test_play_database_error(client, app, monkeypatch):
    """If the round cannot be saved, the route answers 503."""
    log_in(client)
    fake_agent(monkeypatch, {"move": "rock"})
    monkeypatch.setattr(app.db.games, "insert_one", Mock(side_effect=PyMongoError))

    response = send_photo(client)

    assert response.status_code == 503
    assert "error" in response.get_json()
    assert "save" in response.get_json()["error"]


def test_play_image_too_large(client, app):
    """A photo over the size limit gets a readable 413 error."""
    log_in(client)
    app.config["MAX_CONTENT_LENGTH"] = 10

    response = send_photo(client, data=b"more than ten bytes")

    assert response.status_code == 413
    assert "error" in response.get_json()
    assert "8 MB" in response.get_json()["error"]


def test_history_requires_login(client):
    """Without logging in, the history page redirects to the login page."""
    response = client.get("/history")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")


def test_history_empty(client):
    """With no rounds saved, the history page says so."""
    log_in(client)

    response = client.get("/history")

    assert response.status_code == 200
    assert b"No rounds played yet." in response.data
    assert b"Wins: 0" in response.data


def test_history_with_rounds(client, app):
    """The history page counts the outcomes and lists the newest round first."""
    log_in(client, "leo")
    app.db.games.insert_many(
        [
            {
                "username": "leo",
                "player_move": "rock",
                "opponent_move": "scissors",
                "outcome": "win",
                "created_at": datetime(2026, 11, 1, 10, 0, tzinfo=timezone.utc),
            },
            {
                "username": "leo",
                "player_move": "paper",
                "opponent_move": "scissors",
                "outcome": "loss",
                "created_at": datetime(2026, 11, 2, 10, 0, tzinfo=timezone.utc),
            },
            {
                "username": "leo",
                "player_move": "rock",
                "opponent_move": "rock",
                "outcome": "tie",
                "created_at": datetime(2026, 11, 3, 10, 0, tzinfo=timezone.utc),
            },
        ]
    )

    page = client.get("/history").data.decode()

    assert "Wins: 1" in page
    assert "Losses: 1" in page
    assert "Ties: 1" in page
    assert page.index("2026-11-03") < page.index("2026-11-01")


def test_history_shows_only_own_rounds(client, app):
    """A user sees their own rounds, not another user's."""
    log_in(client, "leo")
    app.db.games.insert_many(
        [
            {
                "username": "leo",
                "player_move": "rock",
                "opponent_move": "scissors",
                "outcome": "win",
                "created_at": datetime(2026, 11, 1, 10, 0, tzinfo=timezone.utc),
            },
            {
                "username": "julian",
                "player_move": "paper",
                "opponent_move": "scissors",
                "outcome": "loss",
                "created_at": datetime(2026, 11, 2, 10, 0, tzinfo=timezone.utc),
            },
        ]
    )

    page = client.get("/history").data.decode()

    assert "Wins: 1" in page
    assert "Losses: 0" in page
    assert "2026-11-01" in page
    assert "2026-11-02" not in page


def test_predictions_requires_login(client):
    """Without logging in, the agent activity page redirects to the login page."""
    response = client.get("/predictions")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")


def test_predictions_empty(client):
    """With nothing saved by the agent, the page says so and shows zero totals."""
    log_in(client)

    response = client.get("/predictions")

    assert response.status_code == 200
    assert b"No predictions yet." in response.data
    assert b"Rock: 0" in response.data


def test_predictions_with_data(client, app):
    """The page counts each move and lists the agent's newest prediction first."""
    log_in(client)
    app.db.predictions.insert_many(
        [
            {
                "move": "rock",
                "confidence": 0.91,
                "gesture": "Closed_Fist",
                "created_at": datetime(2026, 11, 1, 10, 0, tzinfo=timezone.utc),
            },
            {
                "move": "no_hand",
                "confidence": 0.0,
                "gesture": None,
                "created_at": datetime(2026, 11, 2, 10, 0, tzinfo=timezone.utc),
            },
            {
                "move": "scissors",
                "confidence": 0.8,
                "gesture": "Victory",
                "created_at": datetime(2026, 11, 3, 10, 0, tzinfo=timezone.utc),
            },
        ]
    )

    page = client.get("/predictions").data.decode()

    assert "Rock: 1" in page
    assert "Scissors: 1" in page
    assert "No hand found: 1" in page
    assert "Closed_Fist" in page
    assert "91%" in page
    assert page.index("2026-11-03") < page.index("2026-11-01")

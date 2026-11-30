"""Tests for the leaderboard page and ranking logic."""

import mongomock

# CI lints this file alone, so pylint cannot see leaderboard.py; pytest can.
from leaderboard import (  # pylint: disable=import-error
    TOP_PLAYERS,
    build_leaderboard,
)


def log_in(client, username="leo"):
    """Put a username in the session, as if that user had already logged in."""
    with client.session_transaction() as flask_session:
        flask_session["username"] = username


def add_rounds(games, username, wins=0, losses=0, ties=0):
    """Save finished rounds for one player straight into the database."""
    for outcome, count in (("win", wins), ("loss", losses), ("tie", ties)):
        for _ in range(count):
            games.insert_one({"username": username, "outcome": outcome})


def fake_games():
    """An empty in-memory games collection."""
    return mongomock.MongoClient().rps.games


def test_build_leaderboard_empty():
    """No rounds means nobody is on the board."""
    assert not build_leaderboard(fake_games())


def test_build_leaderboard_totals():
    """Each player's wins, losses, ties, rounds and win rate are added up."""
    games = fake_games()
    add_rounds(games, "leo", wins=3, losses=1)

    rows = build_leaderboard(games)

    assert rows == [
        {
            "username": "leo",
            "wins": 3,
            "losses": 1,
            "ties": 0,
            "rounds": 4,
            "win_rate": 75,
            "rank": 1,
        }
    ]


def test_build_leaderboard_ranks_by_wins():
    """The player with the most wins is first."""
    games = fake_games()
    add_rounds(games, "carina", wins=1)
    add_rounds(games, "julian", wins=5)
    add_rounds(games, "leo", wins=3)

    rows = build_leaderboard(games)

    assert [row["username"] for row in rows] == ["julian", "leo", "carina"]
    assert [row["rank"] for row in rows] == [1, 2, 3]


def test_build_leaderboard_breaks_ties_by_win_rate():
    """With equal wins, the better win rate ranks higher."""
    games = fake_games()
    add_rounds(games, "leo", wins=2, losses=2)
    add_rounds(games, "carina", wins=2)

    rows = build_leaderboard(games)

    assert [row["username"] for row in rows] == ["carina", "leo"]


def test_build_leaderboard_breaks_ties_by_name():
    """Players with identical results are listed in name order."""
    games = fake_games()
    add_rounds(games, "zoe", wins=1)
    add_rounds(games, "amir", wins=1)

    rows = build_leaderboard(games)

    assert [row["username"] for row in rows] == ["amir", "zoe"]


def test_build_leaderboard_skips_rounds_without_a_player():
    """Rounds saved before accounts existed are not counted."""
    games = fake_games()
    games.insert_one({"outcome": "win"})
    add_rounds(games, "leo", ties=1)

    rows = build_leaderboard(games)

    assert [row["username"] for row in rows] == ["leo"]
    assert rows[0]["win_rate"] == 0


def test_leaderboard_needs_login(client):
    """Logged-out visitors are sent to the login page."""
    response = client.get("/leaderboard")

    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


def test_leaderboard_empty(client):
    """The page explains what to do when nobody has played yet."""
    log_in(client)

    response = client.get("/leaderboard")

    assert response.status_code == 200
    assert b"No rounds played yet" in response.data
    assert b"Play a round to get on the board" in response.data


def test_leaderboard_shows_players_and_my_rank(client, app):
    """The page lists players and highlights the logged-in player's rank."""
    add_rounds(app.db.games, "julian", wins=4)
    add_rounds(app.db.games, "leo", wins=1, losses=1)
    log_in(client, "leo")

    response = client.get("/leaderboard")
    page = response.data.decode()

    assert response.status_code == 200
    assert page.index("julian") < page.index("leo</th>")
    assert "#2" in page
    assert "of 2" in page
    assert 'class="is-me"' in page


def test_leaderboard_only_shows_top_players(client, app):
    """Only the top players are listed, but my own rank is still shown."""
    for number in range(TOP_PLAYERS + 5):
        add_rounds(app.db.games, f"player{number:02d}", wins=100 - number)
    add_rounds(app.db.games, "leo", losses=1)
    log_in(client, "leo")

    response = client.get("/leaderboard")
    page = response.data.decode()

    assert page.count('<th scope="row"') == TOP_PLAYERS
    assert f"#{TOP_PLAYERS + 6}" in page

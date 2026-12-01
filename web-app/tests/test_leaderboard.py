"""Tests for the leaderboard page and ranking logic."""

import pytest

# CI lints this file alone, so pylint cannot see leaderboard.py; pytest can.
from leaderboard import (  # pylint: disable=import-error
    TOP_PLAYERS,
    build_leaderboard,
)


def add_rounds(games, username, wins=0, losses=0, ties=0):
    """Save finished rounds for one player straight into the database."""
    for outcome, count in (("win", wins), ("loss", losses), ("tie", ties)):
        for _ in range(count):
            games.insert_one({"username": username, "outcome": outcome})


def ranked_names(games):
    """The usernames on the leaderboard, best first."""
    return [row["username"] for row in build_leaderboard(games)]


@pytest.fixture(name="games")
def fixture_games(app):
    """The app's empty in-memory games collection."""
    return app.db.games


@pytest.fixture(name="leo")
def fixture_leo(client):
    """A test client logged in as "leo"."""
    with client.session_transaction() as flask_session:
        flask_session["username"] = "leo"
    return client


def test_build_leaderboard_empty(games):
    """No rounds means nobody is on the board."""
    assert not build_leaderboard(games)


def test_build_leaderboard_totals(games):
    """Each player's wins, losses, ties, rounds and win rate are added up."""
    add_rounds(games, "leo", wins=3, losses=1)

    assert build_leaderboard(games) == [
        {
            "username": "leo",
            "wins": 3,
            "losses": 1,
            "ties": 0,
            "rounds": 4,
            "points": 9,
            "win_rate": 75,
            "rank": 1,
        }
    ]


def test_build_leaderboard_ranks_by_wins(games):
    """The player with the most wins is first."""
    add_rounds(games, "carina", wins=1)
    add_rounds(games, "julian", wins=5)
    add_rounds(games, "leo", wins=3)

    assert ranked_names(games) == ["julian", "leo", "carina"]
    assert [row["rank"] for row in build_leaderboard(games)] == [1, 2, 3]


def test_build_leaderboard_ties_earn_points(games):
    """With no wins, the player with ties ranks above one with only losses."""
    add_rounds(games, "newacc", losses=1)
    add_rounds(games, "carinutzza", losses=1, ties=2)

    assert ranked_names(games) == ["carinutzza", "newacc"]
    assert [row["points"] for row in build_leaderboard(games)] == [2, 0]


def test_build_leaderboard_ranks_by_points(games):
    """A win is worth three ties, so one win beats two ties."""
    add_rounds(games, "leo", ties=2)
    add_rounds(games, "julian", wins=1, losses=3)

    assert ranked_names(games) == ["julian", "leo"]


def test_build_leaderboard_equal_points_more_wins_first(games):
    """With equal points, the player with more wins ranks higher."""
    add_rounds(games, "leo", ties=3)
    add_rounds(games, "julian", wins=1)

    assert ranked_names(games) == ["julian", "leo"]


def test_build_leaderboard_breaks_ties_by_fewer_losses(games):
    """With equal points and wins, fewer losses ranks higher."""
    add_rounds(games, "leo", wins=2, losses=2)
    add_rounds(games, "carina", wins=2)

    assert ranked_names(games) == ["carina", "leo"]


def test_build_leaderboard_breaks_ties_by_name(games):
    """Players with identical results are listed in name order."""
    add_rounds(games, "zoe", wins=1)
    add_rounds(games, "amir", wins=1)

    assert ranked_names(games) == ["amir", "zoe"]


def test_build_leaderboard_skips_rounds_without_a_player(games):
    """Rounds saved before accounts existed are not counted."""
    games.insert_one({"outcome": "win"})
    add_rounds(games, "leo", ties=1)

    assert ranked_names(games) == ["leo"]
    assert build_leaderboard(games)[0]["win_rate"] == 0


def test_leaderboard_needs_login(client):
    """Logged-out visitors are sent to the login page."""
    response = client.get("/leaderboard")

    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


def test_leaderboard_empty(leo):
    """The page explains what to do when nobody has played yet."""
    response = leo.get("/leaderboard")

    assert response.status_code == 200
    assert b"No rounds played yet" in response.data
    assert b"Play a round to get on the board" in response.data


def test_leaderboard_shows_players_and_my_rank(leo, games):
    """The page lists players and highlights the logged-in player's rank."""
    add_rounds(games, "julian", wins=4)
    add_rounds(games, "leo", wins=1, losses=1)

    response = leo.get("/leaderboard")
    page = response.data.decode()

    assert response.status_code == 200
    assert page.index("julian") < page.index("leo</th>")
    assert "#2" in page
    assert "of 2" in page
    assert 'class="is-me"' in page


def test_leaderboard_only_shows_top_players(leo, games):
    """Only the top players are listed, but my own rank is still shown."""
    for number in range(TOP_PLAYERS + 5):
        add_rounds(games, f"player{number:02d}", wins=100 - number)
    add_rounds(games, "leo", losses=1)

    page = leo.get("/leaderboard").data.decode()

    assert page.count('<th scope="row"') == TOP_PLAYERS
    assert f"#{TOP_PLAYERS + 6}" in page

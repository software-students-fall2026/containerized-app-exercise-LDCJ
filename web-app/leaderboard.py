"""Leaderboard page that ranks every player by their saved rounds."""

from flask import redirect, render_template, session, url_for

TOP_PLAYERS = 20
OUTCOMES = ("win", "loss", "tie")


def count_outcome(outcome):
    """Aggregation expression that adds 1 for every round with this outcome."""
    return {"$sum": {"$cond": [{"$eq": ["$outcome", outcome]}, 1, 0]}}


def build_leaderboard(games):
    """Total each player's wins, losses and ties and rank every player.

    Players are ranked by wins, then by win rate, then by fewer rounds
    played, then by name so the order is always the same.
    """
    pipeline = [
        {"$match": {"username": {"$exists": True}, "outcome": {"$in": OUTCOMES}}},
        {
            "$group": {
                "_id": "$username",
                "wins": count_outcome("win"),
                "losses": count_outcome("loss"),
                "ties": count_outcome("tie"),
                "rounds": {"$sum": 1},
            }
        },
    ]

    rows = []
    for totals in games.aggregate(pipeline):
        rows.append(
            {
                "username": totals["_id"],
                "wins": totals["wins"],
                "losses": totals["losses"],
                "ties": totals["ties"],
                "rounds": totals["rounds"],
                "win_rate": round(100 * totals["wins"] / totals["rounds"]),
            }
        )

    rows.sort(
        key=lambda row: (
            -row["wins"],
            -row["win_rate"],
            row["rounds"],
            row["username"],
        )
    )
    for rank, row in enumerate(rows, start=1):
        row["rank"] = rank
    return rows


def register_leaderboard(app):
    """Add the leaderboard page to the app."""

    @app.route("/leaderboard")
    def leaderboard():
        """Show the top players and where the logged-in player ranks."""
        if "username" not in session:
            return redirect(url_for("login"))

        username = session["username"]
        rows = build_leaderboard(app.db.games)
        my_row = next((row for row in rows if row["username"] == username), None)
        return render_template(
            "leaderboard.html",
            rows=rows[:TOP_PLAYERS],
            my_row=my_row,
            username=username,
            total_players=len(rows),
        )

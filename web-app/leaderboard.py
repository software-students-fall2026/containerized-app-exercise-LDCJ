"""Leaderboard page that ranks every player by their saved rounds."""

from flask import redirect, render_template, session, url_for

TOP_PLAYERS = 20
OUTCOMES = ("win", "loss", "tie")
POINTS_PER_WIN = 3
POINTS_PER_TIE = 1


def count_outcome(outcome):
    """Aggregation expression that adds 1 for every round with this outcome."""
    return {"$sum": {"$cond": [{"$eq": ["$outcome", outcome]}, 1, 0]}}


def build_leaderboard(games):
    """Total each player's wins, losses and ties and rank every player.

    Like a sports league, a win is worth 3 points, a tie 1 and a loss 0.
    Players are ranked by points, then by wins, then by fewer losses,
    then by name so the order is always the same.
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
        {
            "$project": {
                "_id": 0,
                "username": "$_id",
                "wins": 1,
                "losses": 1,
                "ties": 1,
                "rounds": 1,
                "points": {
                    "$add": [
                        {"$multiply": ["$wins", POINTS_PER_WIN]},
                        {"$multiply": ["$ties", POINTS_PER_TIE]},
                    ]
                },
                "win_rate": {"$multiply": [{"$divide": ["$wins", "$rounds"]}, 100]},
            }
        },
        {"$sort": {"points": -1, "wins": -1, "losses": 1, "username": 1}},
    ]

    rows = list(games.aggregate(pipeline))
    for rank, row in enumerate(rows, start=1):
        row["rank"] = rank
        row["win_rate"] = round(row["win_rate"])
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

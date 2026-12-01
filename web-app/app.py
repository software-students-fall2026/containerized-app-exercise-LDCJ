"""Web app for the camera-based rock paper scissors game."""

import os
import random
from datetime import datetime, timezone

import requests
from dotenv import load_dotenv
from flask import (
    Flask,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from pymongo import MongoClient
from pymongo.errors import PyMongoError
from werkzeug.security import check_password_hash, generate_password_hash

from leaderboard import register_leaderboard

load_dotenv()

ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}
MOVES = ("rock", "paper", "scissors")
WINNING_PAIRS = {
    ("rock", "scissors"),
    ("paper", "rock"),
    ("scissors", "paper"),
}
MAX_IMAGE_SIZE = 8 * 1024 * 1024
PREDICTION_MOVES = ("rock", "paper", "scissors", "unknown", "no_hand")


def add_account_routes(app):
    """Add the register, login and logout pages to the app."""

    @app.route("/register", methods=["GET", "POST"])
    def register():
        """Show the sign-up form, and create a new user when it is submitted."""
        if request.method == "GET":
            return render_template("register.html")

        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        if not username or not password:
            error = "Enter a username and a password."
            return render_template("register.html", error=error), 400

        if app.db.users.find_one({"username": username}) is not None:
            error = "That username is already taken."
            return render_template("register.html", error=error), 400

        app.db.users.insert_one(
            {
                "username": username,
                "password_hash": generate_password_hash(password),
                "created_at": datetime.now(timezone.utc),
            }
        )
        session["username"] = username
        return redirect(url_for("home"))

    @app.route("/login", methods=["GET", "POST"])
    def login():
        """Show the login form, and log the user in when it is submitted."""
        if request.method == "GET":
            return render_template("login.html")

        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        user = app.db.users.find_one({"username": username})
        if user is None or not check_password_hash(user["password_hash"], password):
            error = "Wrong username or password."
            return render_template("login.html", error=error), 401

        session["username"] = username
        return redirect(url_for("home"))

    @app.route("/logout")
    def logout():
        """Log the user out and go back to the login page."""
        session.clear()
        return redirect(url_for("login"))


def add_prediction_routes(app):
    """Add the page that shows what the gesture agent saved to the database."""

    @app.route("/predictions")
    def predictions():
        """Show the agent's latest predictions and how often it saw each move."""
        if "username" not in session:
            return redirect(url_for("login"))

        latest = list(app.db.predictions.find().sort("created_at", -1).limit(20))
        totals = {}
        for move in PREDICTION_MOVES:
            totals[move] = app.db.predictions.count_documents({"move": move})
        return render_template("predictions.html", predictions=latest, totals=totals)


def create_app():
    """Create the Flask app and connect it to MongoDB and the gesture agent."""
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = MAX_IMAGE_SIZE
    app.secret_key = os.getenv("SECRET_KEY", "dev-secret-key")

    client = MongoClient(os.getenv("MONGO_URI", "mongodb://localhost:27017"))
    app.db = client[os.getenv("MONGO_DBNAME", "rps")]

    agent_url = os.getenv(
        "ML_CLIENT_URL",
        "http://machine-learning-client:8000/predict",
    )

    add_account_routes(app)
    register_leaderboard(app)
    add_prediction_routes(app)

    @app.route("/")
    def home():
        """Show the game page."""
        if "username" not in session:
            return redirect(url_for("login"))

        games_played = app.db.games.count_documents({})
        return render_template(
            "index.html",
            games_played=games_played,
            username=session["username"],
        )

    @app.post("/api/plays")
    def play():
        """Send a photo to the agent and save the round result."""
        if "username" not in session:
            return jsonify(error="Log in to play."), 401

        image = request.files.get("image")
        content_type = image.mimetype if image is not None else ""
        image_bytes = image.read() if image is not None else b""

        if (
            image is None
            or not image.filename
            or content_type not in ALLOWED_IMAGE_TYPES
            or not image_bytes
        ):
            return jsonify(error="Provide a non-empty JPEG, PNG, or WebP image."), 400

        try:
            response = requests.post(
                agent_url,
                files={
                    "image": (
                        image.filename,
                        image_bytes,
                        content_type,
                    )
                },
                timeout=20,
            )
            response.raise_for_status()
            agent_result = response.json()
        except (requests.RequestException, ValueError):
            app.logger.exception("Gesture agent request failed")
            return jsonify(error="The gesture agent could not read that photo."), 502

        player_move = (
            agent_result.get("move") if isinstance(agent_result, dict) else None
        )
        if player_move not in MOVES:
            return jsonify(error="The agent returned an unknown hand gesture."), 502

        opponent_move = random.choice(MOVES)
        if player_move == opponent_move:
            outcome = "tie"
        elif (player_move, opponent_move) in WINNING_PAIRS:
            outcome = "win"
        else:
            outcome = "loss"

        game = {
            "username": session["username"],
            "player_move": player_move,
            "opponent_move": opponent_move,
            "outcome": outcome,
            "confidence": agent_result.get("confidence"),
            "image_content_type": content_type,
            "image_size": len(image_bytes),
            "created_at": datetime.now(timezone.utc),
        }

        try:
            app.db.games.insert_one(game)
        except PyMongoError:
            app.logger.exception("Could not save game result")
            return jsonify(error="Could not save the round result."), 503

        return (
            jsonify(
                player_move=player_move,
                opponent_move=opponent_move,
                outcome=outcome,
                confidence=game["confidence"],
            ),
            200,
        )

    @app.route("/history")
    def history():
        """Show the logged-in user's past rounds and win, loss and tie counts."""
        if "username" not in session:
            return redirect(url_for("login"))

        username = session["username"]
        games = list(
            app.db.games.find({"username": username}).sort("created_at", -1).limit(50)
        )
        stats = {
            "win": app.db.games.count_documents(
                {"username": username, "outcome": "win"}
            ),
            "loss": app.db.games.count_documents(
                {"username": username, "outcome": "loss"}
            ),
            "tie": app.db.games.count_documents(
                {"username": username, "outcome": "tie"}
            ),
        }
        return render_template("history.html", games=games, stats=stats)

    @app.errorhandler(413)
    def image_too_large(_error):
        """Return a readable error for oversized photo uploads."""
        return jsonify(error="Keep the photo under 8 MB."), 413

    return app

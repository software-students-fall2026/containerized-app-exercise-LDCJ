# Rock Paper Scissors

![Lint-free](https://github.com/software-students-fall2026/containerized-app-exercise-LDCJ/actions/workflows/lint.yml/badge.svg)
![Web app CI](https://github.com/software-students-fall2026/containerized-app-exercise-LDCJ/actions/workflows/web-app.yml/badge.svg)

A browser-based Rock Paper Scissors game that uses a camera photo to recognize the player’s hand gesture. The web app sends the photo to a machine-learning client, which predicts rock, paper, or scissors. The app chooses an opponent move, calculates the result, and saves the round to MongoDB.

## Features

- Capture a hand photo using the browser camera.
- Recognize rock, paper, or scissors with MediaPipe.
- Show the player’s move, the opponent’s move, and the round result.
- Store predictions and game results in MongoDB.
- View totals and recent rounds on the history page.

## Team

- [Carina Ilie](https://github.com/carinutza)
- [Abubakar Diallo](https://github.com/Dialloni)
- [Julian Leitersdorf](https://github.com/Jrleitersdorf)
- [Leonid (Leo) Gurevich](https://github.com/Leonid2004)

## Project structure

- `web-app/` — Flask game interface, camera capture, history page, and web-app tests.
- `machine-learning-client/` — Flask prediction service and MediaPipe gesture recognition.
- `docker-compose.yml` — configuration for the web app, ML client, and MongoDB.
- `env.example` — example environment variables.

## Run the application

### Requirements

- Docker Desktop with Docker Compose
- A browser with camera access

From the repository root, start all three services:

```bash
docker compose up --build
```

Open the game at http://localhost:5001.

### To see service logs:
```bash
docker compose logs -f
```

### Stop the services and keep their containers with:

```bash
docker compose stop
```

## Configuration and data

The current Compose configuration doesn’t define persistent storage for MongoDB. Removing the containers with `docker compose down` also removes the database data.

Docker Compose provides the services with these settings:

| Variable | Compose value | Purpose |
|---|---|---|
| `MONGO_URI` | `mongodb://mongodb:27017` | Connects to MongoDB by its Compose service name. |
| `MONGO_DBNAME` | `rps` | Database used by the app and ML client. |
| `ML_CLIENT_URL` | `http://machine-learning-client:8000/predict` | Prediction endpoint called by the web app. |

No starter data needs to be imported. The database starts empty and receives prediction and game records as rounds are played. The MediaPipe gesture model downloads the first time the ML client makes a prediction, so internet access is needed for that first prediction.

For local development outside Docker, copy the example configuration and adjust the connection URLs for the processes you’re running:

```bash
cp env.example .env
```

## Services

- **Web app** is running on [port 5001](http://localhost:5001)
  - `GET /` — game page
  - `POST /api/plays` — send a captured image and play a round
  - `GET /history` — game totals and recent rounds
- **Machine-learning client:** provides `GET /health` and `POST /predict` inside the Docker network.
- **MongoDB:** stores predictions and game results in the `rps` database.

## Development checks

Each subsystem has its own Pipenv environment. From the relevant folder:

```bash
pipenv install --dev
pipenv run black --check .
pipenv run pylint **/*.py
```

The current GitHub Actions workflow runs Pylint and Black checks for both subsystems. Add the pytest and coverage commands here once both test suites are in place.

Putting in a place holder for other stuff we need here!!
-
-
-
-
-
-
-
-
-
-
-
-
-
-
-
-
-
-
-
-
-
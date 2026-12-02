![Lint-free](https://github.com/software-students-fall2026/containerized-app-exercise-LDCJ/actions/workflows/lint.yml/badge.svg)
![Web app CI](https://github.com/software-students-fall2026/containerized-app-exercise-LDCJ/actions/workflows/web-app.yml/badge.svg)
![ML client CI](https://github.com/software-students-fall2026/containerized-app-exercise-LDCJ/actions/workflows/ml-client.yml/badge.svg)

# Rock Paper Scissors

A browser game of rock paper scissors that you play with your real hand. You show your hand to the camera, a machine learning model recognises whether it is rock, paper or scissors, the computer picks a random move, and the app tells you who won. Every round is saved, and each player has an account with their own history and win, loss and tie totals.

## Team

- [Carina Ilie](https://github.com/carinutza)
- [Abubakar Diallo](https://github.com/Dialloni)
- [Julian Leitersdorf](https://github.com/Jrleitersdorf)
- [Leonid (Leo) Gurevich](https://github.com/Leonid2004)

## How it works

The system is three Docker containers that talk to each other:

```text
Browser  -->  Web app (Flask, port 5001)  -->  ML client (Flask, port 8000)
                     |                                  |
                     +----------->  MongoDB  <----------+
```

| Subsystem | Folder | What it does |
|---|---|---|
| Web app | `web-app/` | Shows the pages, takes the photo from the browser camera, sends it to the ML client, picks the opponent's move, decides the winner and saves the round. Also handles accounts and the history page. |
| Machine learning client | `machine-learning-client/` | Receives a photo, finds the hand with MediaPipe, classifies it as rock, paper or scissors, saves the prediction and returns it. |
| Database | none (official `mongo` image) | Stores users, predictions and game rounds. |

One round, step by step:

1. The browser captures a photo and sends it to the web app.
2. The web app forwards the photo to the ML client.
3. The ML client recognises the hand gesture, saves the prediction to MongoDB and replies with the move and a confidence score.
4. The web app picks a random move for the opponent, works out the result and saves the round to MongoDB.
5. The browser shows both moves and the result.

## Run the app

### Requirements

- [Docker Desktop](https://www.docker.com/products/docker-desktop/), running
- A browser with a camera
- An internet connection for the first build and the first round

### Start

Clone the repository and start all three containers from the repository root:

```bash
git clone https://github.com/software-students-fall2026/containerized-app-exercise-LDCJ.git
cd containerized-app-exercise-LDCJ
docker compose up --build
```

The first build takes a few minutes. When the logs stop moving, open http://localhost:5001.

No `.env` file is needed for this. Docker Compose passes the settings to the containers itself.

### Play

1. Click **Create one** on the login page and choose a username and password.
2. Click **Start camera** and allow camera access.
3. Show rock, paper or scissors, then click **Take photo** and **Send to agent**.
4. Open the history page to see your totals and your last rounds.

The first round can take 10 to 20 seconds, because the ML client downloads the MediaPipe gesture model the first time it is used.

### Stop

Press `Ctrl+C` in the terminal, then choose one:

```bash
docker compose stop    # stop the containers and keep the data
docker compose down    # remove the containers and delete the data
```

### Troubleshooting

- **"port is already allocated"**: something else is using port 5001 or 27017. If you have an older MongoDB container, stop it with `docker stop mongodb` and start again.
- **The camera does not start**: allow camera access for `localhost` in the browser's site settings.
- **"The gesture agent could not read that photo"**: no hand was found in the photo, or the model was still downloading. Try again with your hand clearly visible.

## Configuration

### Environment variables

| Variable | Used by | Value in Docker Compose | Purpose |
|---|---|---|---|
| `MONGO_URI` | web app, ML client | `mongodb://mongodb:27017` | Address of the database. |
| `MONGO_DBNAME` | web app, ML client | `rps` | Name of the database. |
| `ML_CLIENT_URL` | web app | `http://machine-learning-client:8000/predict` | Address the web app sends photos to. |
| `SECRET_KEY` | web app | not set | Signs the login session cookie. A development default is used when it is not set. |
| `ML_CLIENT_PORT` | ML client | not set | Port the ML client listens on. Defaults to `8000`. |

### The `.env` file

A `.env` file is only needed when you run the subsystems without Docker Compose (see "Development" below). It is not in version control. Create it from the example file in the repository root:

```bash
cp env.example .env
```

On Windows Command Prompt use `copy env.example .env`.

Then open `.env` and set the values for your machine:

```text
MONGO_URI=mongodb://localhost:27017
MONGO_DBNAME=rps
ML_CLIENT_URL=http://localhost:8000/predict
SECRET_KEY=any-long-random-text
```

### Database

MongoDB runs from the official `mongo` image and needs no setup. No starter data has to be imported: the database starts empty and fills up as people register and play.

| Collection | Written by | Contents |
|---|---|---|
| `users` | web app | Username, hashed password, creation time. Passwords are never stored in plain text. |
| `predictions` | ML client | Recognised move, confidence, MediaPipe gesture name, time. |
| `games` | web app | Username, both moves, outcome, confidence, time. |

To look inside the database while the containers are running:

```bash
docker compose exec mongodb mongosh rps --quiet --eval 'db.games.find().toArray()'
```

Docker Compose does not give MongoDB a volume, so `docker compose down` deletes all data.

## Routes

**Web app** (http://localhost:5001)

| Route | Purpose |
|---|---|
| `GET /register`, `POST /register` | Create an account. |
| `GET /login`, `POST /login` | Log in. |
| `GET /logout` | Log out. |
| `GET /` | Game page. Requires login. |
| `POST /api/plays` | Send a photo and play one round. Requires login. |
| `GET /history` | Your totals and last 50 rounds. Requires login. |
| `GET /leaderboard` | All players ranked by points (win 3, tie 1, loss 0). Requires login. |
| `GET /predictions` | The ML client's latest predictions and totals per move. Requires login. |

**ML client** (reachable only from the other containers, at `http://machine-learning-client:8000`)

| Route | Purpose |
|---|---|
| `GET /health` | Check that the service is up. |
| `POST /predict` | Send a photo in the `image` field, get back `{"move": ..., "confidence": ...}`. |

## Development

Each subsystem has its own Pipenv environment and Python 3.12.

### Run without Docker Compose

1. Start MongoDB:

   ```bash
   docker run --name mongodb -d -p 27017:27017 mongo
   ```

2. Create the `.env` file as described under "Configuration".

3. Start the ML client in one terminal:

   ```bash
   cd machine-learning-client
   pipenv sync --dev
   pipenv run python -m ml_client.app
   ```

4. Start the web app in a second terminal:

   ```bash
   cd web-app
   pipenv sync --dev
   pipenv run flask run --port 5001
   ```

5. Open http://localhost:5001.

### Tests

Web app tests use a fake in-memory database and a fake ML client, so nothing else has to be running:

```bash
cd web-app
pipenv sync --dev
pipenv run pytest --cov=app --cov-report=term-missing
```

ML client tests replace the MediaPipe recognizer and MongoDB with fakes, so nothing else has to be running either. The coverage settings are in `machine-learning-client/pyproject.toml`, so plain `pytest` reports coverage and fails below 80%:

```bash
cd machine-learning-client
pipenv sync --dev
pipenv run pytest
```

### Formatting and linting

Run in `web-app/` or `machine-learning-client/` before every push:

```bash
pipenv run black .
pipenv run pylint **/*.py
```

### Continuous integration

- `lint.yml` runs black and pylint on both subsystems for every push and pull request.
- `web-app.yml` installs the web app, runs its tests with a minimum of 80% coverage and builds its Docker image, on every pull request and every merge to `main`.
- `ml-client.yml` installs the ML client, runs its tests with a minimum of 80% coverage and builds its Docker image, on every pull request and every merge to `main`.
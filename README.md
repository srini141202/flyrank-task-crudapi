# Task API

A CRUD API for managing a to-do list: you can create, read, update and delete tasks. Built with Python and FastAPI, stored in PostgreSQL, and packaged with Docker so the whole stack starts with one command.

This project grew in three steps without changing the API (same endpoints, same requests, same responses): an in-memory list, then SQLite, and now PostgreSQL running in Docker.

## Quick start

Requires [Docker](https://www.docker.com/) (with Docker Compose). Nothing else needs to be installed.

```bash
git clone https://github.com/srini141202/flyrank-task-crudapi.git
cd flyrank-task-crudapi
cp .env.example .env
docker compose up
```

Then open http://localhost:3000/docs to try the API in Swagger UI. The first run builds the app image and downloads PostgreSQL, so it takes a little longer; later runs are fast.

Edit `.env` before the first run if you want a different database password. Press Ctrl+C to stop; to start it again later, run `docker compose up` again.

## How it works

`docker compose up` starts two containers from [`compose.yaml`](compose.yaml):

| Service | What it is |
|---------|------------|
| `db` | PostgreSQL 17. Its data lives in a named Docker volume (`taskdata`), so tasks survive restarts and `docker compose down`. It has a health check (`pg_isready`). |
| `api` | This app, built from the [`Dockerfile`](Dockerfile). It starts only after `db` reports healthy, and reaches it by the service name `db`. Published on port 3000. |

Code layout:

- `main.py`: the FastAPI routes. They validate input and choose status codes and JSON responses, and contain no SQL.
- `repository.py`: all the database code (the repository pattern). Every query uses `%s` placeholders (parameterized queries), so user input is never treated as SQL.
- `Dockerfile`: builds the app image (`python:3.13-slim`, installs `requirements.txt` first so code changes reuse the cached dependency layer).

## Configuration

Settings come from environment variables, never from the code. `.env.example` lists them with placeholder values; your real `.env` is git-ignored.

| Variable | Used for |
|----------|----------|
| `POSTGRES_PASSWORD` | The database password. Compose uses it for the `db` service and to build the app's connection string. |
| `DATABASE_URL` | The connection string the app reads. Inside Docker, Compose sets it for you (host `db`); the value in `.env` is for running the app outside Docker. |

If `DATABASE_URL` is missing, the app refuses to start with a clear error instead of failing later.

## Endpoints

| Method | Path | What it does | Success | Errors |
|--------|------|--------------|---------|--------|
| GET | `/` | API name, version and endpoints | 200 | none |
| GET | `/health` | Health check | 200 | none |
| GET | `/tasks` | List all tasks | 200 | none |
| GET | `/tasks/{task_id}` | Get one task | 200 | 404 |
| POST | `/tasks` | Create a task | 201 | 400 |
| PUT | `/tasks/{task_id}` | Update a task's title and/or done | 200 | 400, 404 |
| DELETE | `/tasks/{task_id}` | Delete a task | 204 | 404 |

A task looks like this:

```json
{"id": 1, "title": "Sample Task", "done": true}
```

Errors are returned as JSON, for example `{"error": "Task 99 not found"}`. A `task_id` that is not a number returns 400.

## Request bodies

- `POST /tasks` needs a non-empty `title`: `{"title": "Buy milk"}`. The server sets `id` and `done`.
- `PUT /tasks/{task_id}` takes `title`, `done`, or both: `{"done": true}`. Fields you leave out stay unchanged.

## Example request

```bash
curl -i http://localhost:3000/tasks/1
```

```
HTTP/1.1 200 OK
date: Fri, 11 Dec 2026 23:44:50 GMT
server: uvicorn
content-length: 42
content-type: application/json

{"id":1,"title":"Sample Task","done":true}
```

## The database

- **Created automatically:** on startup the app creates the `tasks` table if it does not exist (`id` SERIAL primary key, `title` text, `done` boolean).
- **Seeded once:** if the table is empty, three sample tasks are inserted. Restarting never duplicates them.
- **Persistent:** data lives in the `taskdata` volume. `docker compose down` removes the containers but keeps the data; `docker compose down -v` also deletes the volume, which wipes all tasks.

Looking inside the running database:

```bash
docker compose exec db psql -U postgres -d tasks
```

`\dt` lists the tables, and `SELECT * FROM tasks;` shows the rows (here the 3 seeded tasks plus 2 created through the API):

![psql showing the tasks table and its 5 rows](postgres-data.png)

## Project history

The API contract (endpoints, requests, responses) stayed the same through every step; only where the data is stored changed:

1. **A1:** in-memory list (data lost on restart).
2. **A2:** SQLite file database (`tasks.db`), using `?` placeholders for safe queries.
3. **A3:** PostgreSQL in Docker, with the database code moved into `repository.py` and the whole stack started by Docker Compose.

The A2 version is the commit `af21ace` in this repository's history. While exploring the A2 SQLite database in DB Browser for SQLite, I ran:

```sql
SELECT * FROM tasks WHERE done = 1;
```

It returned the two completed tasks, ids 1 and 3, because `WHERE done = 1` keeps only the rows whose `done` column is 1 (completed).

![tasks.db open in DB Browser for SQLite (A2)](dbbrowser.png)

## Swagger UI

Open http://localhost:3000/docs for interactive documentation of every endpoint.

![Swagger UI showing all endpoints](swagger.png)

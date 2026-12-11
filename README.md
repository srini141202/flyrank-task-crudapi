# Task API

A CRUD API for managing a to-do list: you can create, read, update and delete tasks. Built with Python and FastAPI, with Swagger UI for documentation.

Tasks are stored in a SQLite database (`tasks.db`), so they are still there after the server restarts. This project started as an in-memory version (a Python list) and was moved to SQLite without changing the API: same endpoints, same requests, same responses.

## Why SQLite

SQLite is a database that lives in a single file, so there is nothing to install or run besides Python (the `sqlite3` module is built in). That makes it ideal for a small project like this: zero setup, and data that survives restarts because it is written to disk instead of kept in memory. For a much bigger application with many users writing at once, a server database such as PostgreSQL would be a better fit.

## The database

- **File:** `tasks.db`, in the folder where the server is started.
- **Created automatically:** on startup, the app creates the file and the `tasks` table if they do not exist (`id` integer primary key, `title` text, `done` integer 0/1).
- **Seeded once:** if the table is empty, three sample tasks are inserted. Restarting never duplicates them.
- **Git-ignored:** `tasks.db` is local data, so each clone starts with its own fresh database.
- **Safe queries:** every query that uses a value from a request (ids and titles) passes it through a `?` placeholder (a parameterized query), so user input is never treated as SQL.

## Postgres database (A3, in progress)

This project is moving from SQLite to PostgreSQL. The command below starts a PostgreSQL 17 server in a Docker container named `taskdb`, reachable at `localhost:5432`, with an empty database called `tasks`. Its data is stored in a Docker volume called `taskdata`, so the data survives even if the container is removed and created again.

```bash
docker run --name taskdb -e POSTGRES_PASSWORD=dev -e POSTGRES_DB=tasks -p 5432:5432 -v taskdata:/var/lib/postgresql/data -d postgres:17
```

Check it is running with `docker ps`, and open a SQL prompt with `docker exec -it taskdb psql -U postgres -d tasks`. The password `dev` is a placeholder for local development only; later stages read credentials from a git-ignored `.env` file.

## Install and run

Requires Python 3.10 or newer. Download or clone this repository, open a terminal in its folder, then run (macOS/Linux commands):

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
fastapi dev main.py
```

The server runs at http://localhost:8000. Open http://localhost:8000/docs to try the API in Swagger UI. Press Ctrl+C to stop the server.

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

## Exploring the database

Query run in DB Browser for SQLite:

```sql
SELECT * FROM tasks WHERE done = 1;
```

It returned the two completed tasks, ids 1 and 3, because `WHERE done = 1` keeps only the rows whose `done` column is 1 (completed).

`tasks.db` open in DB Browser for SQLite, showing the `tasks` table with the three seeded tasks:

![tasks.db open in DB Browser for SQLite](dbbrowser.png)

## Example request

```bash
curl -i http://localhost:8000/tasks/1
```

```
HTTP/1.1 200 OK
date: Sat, 28 Nov 2026 21:08:19 GMT
server: uvicorn
content-length: 42
content-type: application/json

{"id":1,"title":"Sample Task","done":true}
```

## Swagger UI

![Swagger UI showing all endpoints](swagger.png)

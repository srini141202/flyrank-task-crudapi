# Task API

A CRUD API for managing a to-do list: you can create, read, update and delete tasks. Built with Python and FastAPI, with Swagger UI for documentation.

Tasks are held in memory (a Python list). When the server restarts, any changes are lost and the list returns to the 3 sample tasks.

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

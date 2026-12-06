from fastapi import FastAPI, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from fastapi.exceptions import RequestValidationError
import sqlite3

app = FastAPI()

def init_db():
    connection = sqlite3.connect("tasks.db")
    connection.execute("""
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY,
            title TEXT,
            done INTEGER
        )
    """)
    cursor = connection.execute("SELECT COUNT(*) FROM tasks")
    row = cursor.fetchone()
    count = row[0]
    if count == 0:
        connection.execute("""
            INSERT INTO tasks (title, done) VALUES
            ('Sample Task', 1),
            ('Sample Task 2', 0),
            ('Sample Task 3', 1);
            """)
    connection.commit()
    connection.close()

init_db()
    
@app.exception_handler(RequestValidationError)
def handle_invalid_input(request, exc):
    return JSONResponse(status_code=400, content={"error": "Bad request: Invalid input"})

tasks = [{ "id": 1, "title": "Sample Task", "done": True}, 
         { "id": 2, "title": "Sample Task 2", "done": False}, 
         { "id": 3, "title": "Sample Task 3", "done": True}
         ]
class TaskCreate(BaseModel):
    title: str | None = None

class TaskUpdate(BaseModel):
    title: str | None = None
    done: bool | None = None

@app.get("/", summary="Returns name and version of the API along with available endpoints")
def read_root():
    return {"name": "Task API", "version": "1.0", "endpoints": ["/tasks"]}

@app.get("/health", summary="Returns the health status of the API")
def health_check():
    return {"status": "ok"}

@app.get("/tasks", summary="Returns all tasks")
def get_tasks():
    connection = sqlite3.connect("tasks.db")
    cursor = connection.execute("SELECT * FROM tasks")
    rows = cursor.fetchall()
    result =[]
    for row in rows:
        result.append(
            {
                "id": row[0],
                "title": row[1],
                "done": bool(row[2])
            }
        )
    connection.close()
    return result

@app.post("/tasks", status_code=201, summary="Creates a new task")
def create_task(post: TaskCreate):
    if post.title is None or post.title.strip() == "":
        return JSONResponse(status_code=400, content={"error": "Bad Request: Task title is required and cannot be empty"})
    connection = sqlite3.connect("tasks.db")
    cursor = connection.execute("INSERT INTO tasks (title, done) values (?, ?)",
                                (post.title, 0)
                                )
    new_id = cursor.lastrowid
    connection.commit()
    connection.close()
    return {
        "id": new_id,
        "title": post.title,
        "done": False
    }

@app.get("/tasks/{task_id}", summary="Returns a specific task by its ID")
def get_task(task_id: int):
    connection = sqlite3.connect("tasks.db")
    cursor = connection.execute("SELECT * FROM tasks WHERE id = ?", (task_id,))
    row = cursor.fetchone()
    connection.close()
    if row is None:
        return JSONResponse(status_code=404, content={"error": f"Task {task_id} not found"})
    else:
        return {
            "id": row[0],
            "title": row[1],
            "done": bool(row[2])
        }


@app.put("/tasks/{task_id}", summary="Updates an existing task by its ID")
def update_task(task_id: int, changes: TaskUpdate):
    if changes.title is None and changes.done is None:
        return JSONResponse(status_code=400, content={"error": "Bad Request: At least one field (title or done) must be provided for update"})
    if changes.title is not None and changes.title.strip() == "":
        return JSONResponse(status_code=400, content={"error": "Bad Request: Task title cannot be empty"})
    connection = sqlite3.connect("tasks.db")
    cursor = connection.execute("SELECT * FROM tasks WHERE id = ?", (task_id,))
    row = cursor.fetchone()
    if row is None:
        connection.close()
        return JSONResponse(status_code=404, content={"error": f"Task {task_id} not found"})
    if changes.title is not None:
        new_title = changes.title
    else:
        new_title = row[1]
    if changes.done is not None:
        new_done = int(changes.done)
    else:
        new_done = row[2]
    connection.execute("UPDATE tasks SET title = ?, done = ? WHERE id = ?", (new_title, new_done, task_id))
    connection.commit()
    connection.close()
    return {
    "id": task_id,
    "title": new_title,
    "done": bool(new_done)
}
    

@app.delete("/tasks/{task_id}", status_code=204, summary="Deletes a specific task by its ID")
def delete_task(task_id: int):
    connection = sqlite3.connect("tasks.db")
    cursor = connection.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
    if cursor.rowcount == 0:
        connection.close()
        return JSONResponse(status_code=404, content={"error": f"Task {task_id} not found"})
    connection.commit()
    connection.close()
    return Response(status_code=204)
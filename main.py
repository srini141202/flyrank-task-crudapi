from fastapi import FastAPI
from fastapi.responses import JSONResponse
from pydantic import BaseModel

app = FastAPI()
tasks = [{ "id": 1, "title": "Sample Task", "done": True}, 
         { "id": 2, "title": "Sample Task 2", "done": False}, 
         { "id": 3, "title": "Sample Task 3", "done": True}
         ]
class TaskCreate(BaseModel):
    title: str | None = None

@app.get("/")
def read_root():
    return {"name": "Task API", "version": "1.0", "endpoints": ["/tasks"]}

@app.get("/health")
def health_check():
    return {"status": "ok"}

@app.get("/tasks")
def get_tasks():
    return tasks

@app.post("/tasks", status_code=201)
def create_task(post: TaskCreate):
    if post.title is None or post.title.strip() == "":
        return JSONResponse(status_code=400, content={"error": " Bad Request: Task title is required and cannot be empty"})
    new_id = 1
    for task in tasks:
        if task["id"] >= new_id:
            new_id = task["id"] + 1
    new_task = {"id": new_id, "title": post.title, "done": False}
    tasks.append(new_task)
    return new_task

@app.get("/tasks/{task_id}")
def get_task(task_id: int):
    for task in tasks:
        if task["id"] == task_id:
            return task
    return JSONResponse(status_code=404, content={"error": f"Task {task_id} not found"})


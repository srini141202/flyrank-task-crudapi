from fastapi import FastAPI
from fastapi.responses import JSONResponse

app = FastAPI()
tasks = [{ "id": 1, "title": "Sample Task", "done": True}, 
         { "id": 2, "title": "Sample Task 2", "done": False}, 
         { "id": 3, "title": "Sample Task 3", "done": True}
         ]

@app.get("/")
def read_root():
    return {"name": "Task API", "version": "1.0", "endpoints": ["/tasks"]}

@app.get("/health")
def health_check():
    return {"status": "ok"}

@app.get("/tasks")
def get_tasks():
    return tasks

@app.get("/tasks/{task_id}")
def get_task(task_id: int):
    for task in tasks:
        if task["id"] == task_id:
            return task
    return JSONResponse(status_code=404, content={"error": f"Task {task_id} not found"})
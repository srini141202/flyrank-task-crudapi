from fastapi import FastAPI, Response, Header
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from fastapi.exceptions import RequestValidationError
import repository
import auth
from supabase_auth.errors import AuthApiError, AuthWeakPasswordError

app = FastAPI()

repository.init_db()
    
@app.exception_handler(RequestValidationError)
def handle_invalid_input(request, exc):
    return JSONResponse(status_code=400, content={"error": "Bad request: Invalid input"})

class TaskCreate(BaseModel):
    title: str | None = None

class TaskUpdate(BaseModel):
    title: str | None = None
    done: bool | None = None

class Credentials(BaseModel):
    email: str | None = None
    password: str | None = None

@app.post("/auth/signup", status_code=201)
def signup(post: Credentials):
    if (post.email is None or post.email.strip() == "") or (post.password is None or post.password.strip() == ""):
        return JSONResponse(status_code=400, content={"error": "Bad Request: Credentials Email & Password is required and cannot be empty"})
    try:
        response = auth.supabase.auth.sign_up(
            {"email": post.email,
            "password": post.password})
    except (AuthApiError, AuthWeakPasswordError):
        return JSONResponse(status_code=400, content={"error": "Signup failed"})
    return response.user

@app.post("/auth/login", status_code=200)
def login(post: Credentials):
    if (post.email is None or post.email.strip() == "") or (post.password is None or post.password.strip() == ""):
        return JSONResponse(status_code=400, content={"error": "Bad Request: Credentials Email & Password is required and cannot be empty"})
    try:
        response = auth.supabase.auth.sign_in_with_password(
            {"email": post.email,
            "password": post.password})
    except (AuthApiError, AuthWeakPasswordError):
        return JSONResponse(status_code=401, content={"error": "Invalid login credentials"})
    return {"access_token": response.session.access_token,
            "refresh_token": response.session.refresh_token}

@app.get("/public/info")
def public_info():
    return {"message": "Welcome stranger! This info is public."}

@app.get("/protected/profile")
def profile(authorization: str | None = Header(default=None)):
    if (authorization is None or not authorization.startswith("Bearer ")):
        return JSONResponse(status_code=401, content={"error": "Access token required"})
    token = authorization.removeprefix("Bearer ")
    if token.strip() == "":
        return JSONResponse(status_code=401, content={"error": "Access token required"})
    try:
        response = auth.supabase.auth.get_user(token)
    except AuthApiError:
        return JSONResponse(status_code=401, content={"error": "Invalid or expired token"})
    return {"id": response.user.id,
            "email": response.user.email,
            "created_at": response.user.created_at}

@app.get("/", summary="Returns name and version of the API along with available endpoints")
def read_root():
    return {"name": "Task API", "version": "1.0", "endpoints": ["/tasks"]}

@app.get("/health", summary="Returns the health status of the API")
def health_check():
    return {"status": "ok"}

@app.get("/tasks", summary="Returns all tasks")
def get_tasks():
    tasks = repository.get_all_tasks()
    return tasks

@app.post("/tasks", status_code=201, summary="Creates a new task")
def create_task(post: TaskCreate):
    if post.title is None or post.title.strip() == "":
        return JSONResponse(status_code=400, content={"error": "Bad Request: Task title is required and cannot be empty"})
    new_task = repository.create_task(post.title)
    return new_task

@app.get("/tasks/{task_id}", summary="Returns a specific task by its ID")
def get_task(task_id: int):
    task = repository.get_task(task_id)
    if task is None:
        return JSONResponse(status_code=404, content={"error": f"Task {task_id} not found"})
    else:
        return task


@app.put("/tasks/{task_id}", summary="Updates an existing task by its ID")
def update_task(task_id: int, changes: TaskUpdate):
    if changes.title is None and changes.done is None:
        return JSONResponse(status_code=400, content={"error": "Bad Request: At least one field (title or done) must be provided for update"})
    if changes.title is not None and changes.title.strip() == "":
        return JSONResponse(status_code=400, content={"error": "Bad Request: Task title cannot be empty"})
    existing_task = repository.get_task(task_id)
    if existing_task is None:
        return JSONResponse(status_code=404, content={"error": f"Task {task_id} not found"})
    if changes.title is not None:
        new_title = changes.title
    else:
        new_title = existing_task["title"]
    if changes.done is not None:
        new_done = changes.done
    else:
        new_done = existing_task["done"]
    updated_task = repository.update_task(task_id, new_title, new_done)
    return updated_task

@app.delete("/tasks/{task_id}", status_code=204, summary="Deletes a specific task by its ID")
def delete_task(task_id: int):
    deleted = repository.delete_task(task_id)
    if deleted is False:
        return JSONResponse(status_code=404, content={"error": f"Task {task_id} not found"})
    return Response(status_code=204)
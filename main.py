import os
from typing import Any
from fastapi import FastAPI, Response, Header, HTTPException, Depends, Body
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from fastapi.exceptions import RequestValidationError
import repository
import auth
from supabase_auth.errors import AuthApiError, AuthWeakPasswordError
from openai import OpenAIError
from llm.schema import TriageResult
from llm.triage import BadAnswer, NoAnswer, triage_message

app = FastAPI()

repository.init_db()
    
@app.exception_handler(RequestValidationError)
def handle_invalid_input(request, exc):
    return JSONResponse(status_code=400, content={"error": "Bad request: Invalid input"})
@app.exception_handler(HTTPException)
def handle_http_error(request, exc):
    return JSONResponse(status_code=exc.status_code, content={"error": exc.detail})

class TaskCreate(BaseModel):
    title: str | None = None

class TaskUpdate(BaseModel):
    title: str | None = None
    done: bool | None = None

class Credentials(BaseModel):
    email: str | None = None
    password: str | None = None

class TriageRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    text: str = Field(min_length=1, max_length=2000)

STUB_RESULT = TriageResult(
    category="billing",
    urgency="high",
    confidence=0.95,
    reason="The customer says they were charged twice.",
)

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
def profile(user = Depends(auth.require_user)):
    return user

@app.get("/protected/dashboard")
def dashboard(user = Depends(auth.require_user)):
    return {"message": "Welcome to your dashboard",
            "email": user["email"]}

@app.post("/auth/logout", status_code=204)
def logout(token= Depends(auth.get_token)):
    auth.end_session(token)
    return Response(status_code=204)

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

@app.post("/triage", summary="Sorts a customer support message")
def triage(body: Any = Body()):
    if not isinstance(body, dict):
        return JSONResponse(status_code=400, content={"error": "body: must be a JSON object"})
    try:
        data = TriageRequest.model_validate(body)
    except ValidationError as exc:
        problem = exc.errors()[0]
        # Pydantic gives no field name when the name itself is unreadable.
        field = problem["loc"][0] if problem["loc"] else "body"
        return JSONResponse(status_code=400, content={"error": f"{field}: {problem['msg']}"})
    if os.getenv("LLM_ENABLED", "true").strip().lower() != "true":
        return JSONResponse(status_code=503, content={"error": "Triage is switched off at the moment"})
    if os.getenv("LLM_STUB") == "1":
        return STUB_RESULT
    try:
        return triage_message(data.text)
    except (OpenAIError, NoAnswer) as exc:
        print(f"AI call failed: {type(exc).__name__}")
        return JSONResponse(status_code=503, content={"error": "Triage is not available"})
    except TimeoutError:
        print("AI call failed: too slow")
        return JSONResponse(status_code=504, content={"error": "The AI took too long to answer. Please try again."})
    except BadAnswer:
        return JSONResponse(status_code=422, content={"error": "The AI did not give a usable answer. Please try again."})

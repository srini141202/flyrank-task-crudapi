import os
from dotenv import load_dotenv
from supabase import create_client
from fastapi import Header, HTTPException, Depends
from supabase_auth.errors import AuthApiError

load_dotenv()

url = os.getenv("SUPABASE_URL")
key = os.getenv("SUPABASE_KEY")

if url is None or key is None:
    raise RuntimeError("SUPABASE_URL OR SUPABASE_KEY is not set. " \
    "Copy .env.example to .env and fill it in.")

supabase = create_client(url, key)

print("Supabase client configured")

def require_user(authorization: str | None = Header(default=None)):
    if (authorization is None or not authorization.startswith("Bearer ")):
        raise HTTPException(status_code=401, detail="Access token required")
    token = authorization.removeprefix("Bearer ")
    if token.strip() == "":
        raise HTTPException(status_code=401, detail="Access token required")
    try:
        response = supabase.auth.get_user(token)
    except AuthApiError:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    return {"id": response.user.id,
            "email": response.user.email,
            "created_at": response.user.created_at}

def get_token(authorization: str | None = Header(default=None),user = Depends(require_user)):
    return authorization.removeprefix("Bearer ")

def end_session(token):
    response = supabase.auth.admin.sign_out(token)
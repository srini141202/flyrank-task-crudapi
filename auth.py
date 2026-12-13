import os
from dotenv import load_dotenv
from supabase import create_client
from fastapi import Header, HTTPException, Depends
from supabase_auth.errors import AuthApiError
from fastapi.security import HTTPBearer

load_dotenv()

url = os.getenv("SUPABASE_URL")
key = os.getenv("SUPABASE_KEY")

if url is None or key is None:
    raise RuntimeError("SUPABASE_URL OR SUPABASE_KEY is not set. " \
    "Copy .env.example to .env and fill it in.")

supabase = create_client(url, key)

print("Supabase client configured")

bearer = HTTPBearer(auto_error=False)
def require_user(credentials = Depends(bearer)):
    if credentials is None:
        raise HTTPException(status_code=401, detail="Access token required")
    token = credentials.credentials
    try:
        response = supabase.auth.get_user(token)
    except AuthApiError:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    return {"id": response.user.id,
            "email": response.user.email,
            "created_at": response.user.created_at}

def get_token(credentials = Depends(bearer), user = Depends(require_user)):
    return credentials.credentials

def end_session(token):
    response = supabase.auth.admin.sign_out(token)
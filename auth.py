import os
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()

url = os.getenv("SUPABASE_URL")
key = os.getenv("SUPABASE_KEY")

if url is None or key is None:
    raise RuntimeError("SUPABASE_URL OR SUPABASE_KEY is not set. " \
    "Copy .env.example to .env and fill it in.")

supabase = create_client(url, key)

print("Supabase client configured")
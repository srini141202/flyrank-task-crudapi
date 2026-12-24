"""Throwaway check: can we reach the AI provider? Each run sends one request."""

import os

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

client = OpenAI(
    base_url=os.environ["LLM_BASE_URL"],
    api_key=os.environ["LLM_API_KEY"],
    timeout=30,
    max_retries=0,
)

res = client.chat.completions.create(
    model=os.environ["LLM_MODEL"],
    messages=[
        {"role": "user", "content": "Reply with exactly the word: ready"}
    ],
)

print("Model:", res.model)
print("Reply:", res.choices[0].message.content)

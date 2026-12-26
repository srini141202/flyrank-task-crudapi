import json
import os
from pathlib import Path

from openai import OpenAI

PROMPT_VERSION = "triage-v1"
PROMPT_FILE = Path(__file__).parent.parent / "prompts" / f"{PROMPT_VERSION}.md"
PROMPT = PROMPT_FILE.read_text(encoding="utf-8")


def ask_model(text):
    client = OpenAI(
        base_url=os.environ["LLM_BASE_URL"],
        api_key=os.environ["LLM_API_KEY"],
        timeout=30,
        max_retries=0,
    )
    res = client.chat.completions.create(
        model=os.environ["LLM_MODEL"],
        temperature=0,
        messages=[
            {"role": "system", "content": PROMPT},
            {"role": "user", "content": json.dumps({"message": text}, ensure_ascii=False)},
        ],
    )
    return res.choices[0].message.content

import json
import os
from datetime import datetime, timezone
from pathlib import Path

from openai import OpenAI
from pydantic import ValidationError

from llm.schema import TriageResult

PROMPT_VERSION = "triage-v1"
PROMPT_FILE = Path(__file__).parent.parent / "prompts" / f"{PROMPT_VERSION}.md"
PROMPT = PROMPT_FILE.read_text(encoding="utf-8")
QUARANTINE_FILE = Path(__file__).parent.parent / "logs" / "quarantine.jsonl"


class NoAnswer(Exception):
    """The provider replied, but there was no answer inside."""


class BadAnswer(Exception):
    """The AI's answer was still invalid after one repair."""


def ask_model(messages):
    client = OpenAI(
        base_url=os.environ["LLM_BASE_URL"],
        api_key=os.environ["LLM_API_KEY"],
        timeout=30,
        max_retries=0,
    )
    try:
        res = client.chat.completions.create(
            model=os.environ["LLM_MODEL"],
            temperature=0,
            messages=messages,
        )
        answer = res.choices[0].message.content
    except (AttributeError, IndexError, TypeError, ValueError):
        answer = None   # a damaged reply: not JSON, or the answer is not where it should be
    if not answer:
        raise NoAnswer("The provider's reply contains no answer")
    return answer


def read_answer(raw):
    start = raw.find("{")
    end = raw.rfind("}")
    if start == -1 or end < start:
        raise ValueError("The answer contains no JSON object")
    return TriageResult.model_validate_json(raw[start:end + 1])


def describe(error):
    if not isinstance(error, ValidationError):
        return str(error)
    problems = []
    for problem in error.errors():
        field = problem["loc"][0] if problem["loc"] else "answer"
        problems.append(f"{field}: {problem['msg']}")
    return "; ".join(problems)


def quarantine(text, answer, problem):
    line = json.dumps({
        "time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "prompt_version": PROMPT_VERSION,
        "input": text,
        "output": answer,
        "error": problem,
    })
    try:
        QUARANTINE_FILE.parent.mkdir(exist_ok=True)
        with QUARANTINE_FILE.open("a", encoding="utf-8") as file:
            file.write(line + "\n")
    except OSError as exc:
        print(f"Could not write to the quarantine log: {type(exc).__name__}")


def triage_message(text):
    messages = [
        {"role": "system", "content": PROMPT},
        {"role": "user", "content": json.dumps({"message": text}, ensure_ascii=False)},
    ]
    answer = ask_model(messages)
    try:
        return read_answer(answer)
    except ValueError as error:
        problem = describe(error)

    # Repair once: the AI does not remember, so send everything again plus the exact error.
    messages.append({"role": "assistant", "content": answer})
    messages.append({"role": "user", "content": (
        f"Your previous answer was rejected for this reason: {problem}. "
        "Return only corrected JSON matching the schema."
    )})
    answer = ask_model(messages)
    try:
        return read_answer(answer)
    except ValueError as error:
        problem = describe(error)
        quarantine(text, answer, problem)
        raise BadAnswer(problem)

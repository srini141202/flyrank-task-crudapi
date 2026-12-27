import asyncio
import json
import os
import random
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

from openai import APIConnectionError, APIStatusError, AsyncOpenAI, OpenAIError
from pydantic import ValidationError

from llm.schema import TriageResult

PROMPT_VERSION = "triage-v1"
PROMPT_FILE = Path(__file__).parent.parent / "prompts" / f"{PROMPT_VERSION}.md"
PROMPT = PROMPT_FILE.read_text(encoding="utf-8")
LOG_FOLDER = Path(__file__).parent.parent / "logs"
QUARANTINE_FILE = LOG_FOLDER / "quarantine.jsonl"
USAGE_FILE = LOG_FOLDER / "usage.jsonl"
TIME_LIMIT = 30   # seconds in total for one call to the AI
TOTAL_LIMIT = 60   # seconds in total for one customer message: all calls and waits
MAX_WAIT = 5   # seconds; if the provider asks for a longer wait, we do not retry


class NoAnswer(Exception):
    """The provider replied, but there was no answer inside."""


class BadAnswer(Exception):
    """The AI's answer was still invalid after one repair."""


def write_line(path, data):
    line = json.dumps({
        "time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "prompt_version": PROMPT_VERSION,
        **data,
    })
    try:
        LOG_FOLDER.mkdir(exist_ok=True)
        with path.open("a", encoding="utf-8") as file:
            file.write(line + "\n")
    except OSError as exc:
        print(f"Could not write to {path.name}: {type(exc).__name__}")


def log_usage(res, start, repair, result):
    usage = getattr(res, "usage", None)
    write_line(USAGE_FILE, {
        "model": getattr(res, "model", None),
        "input_tokens": getattr(usage, "prompt_tokens", None),
        "output_tokens": getattr(usage, "completion_tokens", None),
        "duration_ms": round((time.monotonic() - start) * 1000),
        "repair": repair,
        "result": result,
    })


async def send(messages):
    async with AsyncOpenAI(
        base_url=os.environ["LLM_BASE_URL"],
        api_key=os.environ["LLM_API_KEY"],
        max_retries=0,
    ) as client:
        return await client.chat.completions.create(
            model=os.environ["LLM_MODEL"],
            temperature=0,
            messages=messages,
        )


async def ask_once(messages, repair):
    start = time.monotonic()
    res = None
    result = "stopped"   # stays like this only if the total limit ends the call
    try:
        res = await asyncio.wait_for(send(messages), TIME_LIMIT)
        answer = res.choices[0].message.content
        result = "answer" if answer else "no answer"
    except (AttributeError, IndexError, TypeError, ValueError):
        answer = None   # a damaged reply: not JSON, or the answer is not where it should be
        result = "no answer"
    except (OpenAIError, TimeoutError) as error:
        result = type(error).__name__
        raise
    finally:
        log_usage(res, start, repair, result)
    if not answer:
        raise NoAnswer("The provider's reply contains no answer")
    return answer


def requested_wait(headers):
    """Seconds the provider asks us to wait, or 0 if it does not say."""
    after = headers.get("retry-after")
    reset = headers.get("x-ratelimit-reset")
    try:
        if after and after.isdigit():
            return int(after)
        if after:
            return parsedate_to_datetime(after).timestamp() - time.time()
        if reset:
            return int(reset) / 1000 - time.time()
    except ValueError:
        pass
    return 0


def wait_before_retry(error):
    """Seconds to wait before one more try, or None if we must not retry."""
    wait = 0
    if isinstance(error, APIStatusError):
        if error.status_code not in (408, 429) and error.status_code < 500:
            return None
        if error.response.headers.get("x-should-retry") == "false":
            return None
        wait = requested_wait(error.response.headers)
    elif not isinstance(error, (APIConnectionError, TimeoutError)):
        return None
    if wait > MAX_WAIT:
        return None
    return max(wait, random.uniform(1, 2))


async def ask_model(messages, repair=False):
    try:
        return await ask_once(messages, repair)
    except (OpenAIError, TimeoutError) as error:
        wait = wait_before_retry(error)
        if wait is None:
            raise
        print(f"AI call failed: {type(error).__name__}. Trying once more in {wait:.1f} s")
    await asyncio.sleep(wait)
    return await ask_once(messages, repair)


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


async def triage_steps(text):
    messages = [
        {"role": "system", "content": PROMPT},
        {"role": "user", "content": json.dumps({"message": text}, ensure_ascii=False)},
    ]
    answer = await ask_model(messages)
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
    answer = await ask_model(messages, repair=True)
    try:
        return read_answer(answer)
    except ValueError as error:
        problem = describe(error)
        write_line(QUARANTINE_FILE, {"input": text, "output": answer, "error": problem})
        raise BadAnswer(problem)


def triage_message(text):
    return asyncio.run(asyncio.wait_for(triage_steps(text), TOTAL_LIMIT))

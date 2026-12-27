"""Sends the 8 cases through the running API and prints the score.

Start the app first, with the real AI (LLM_STUB=0). Then run: python evals/run_eval.py
"""
import json
import time
import urllib.error
import urllib.request
from pathlib import Path

URL = "http://localhost:3000/triage"
CASES_FILE = Path(__file__).parent / "cases.json"
USAGE_FILE = Path(__file__).parent.parent / "logs" / "usage.jsonl"
PAUSE = 3   # seconds between two cases, because OpenRouter allows 20 requests a minute


def ask(text):
    """Send one message to the API and return the status code and the answer."""
    body = json.dumps({"text": text}).encode()
    request = urllib.request.Request(URL, data=body, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=90) as response:
            return response.status, json.load(response)
    except urllib.error.HTTPError as error:
        return error.code, json.load(error)


def usage_lines():
    if not USAGE_FILE.exists():
        return []
    return [json.loads(line) for line in USAGE_FILE.read_text(encoding="utf-8").splitlines()]


def find_mistakes(case, status, answer):
    """Compare the answer with our answer sheet. An empty list means everything matched."""
    if status != 200:
        return [f"no answer: {status} {answer.get('error')}"]
    mistakes = []
    for field in ("category", "urgency"):
        if answer[field] != case[field]:
            mistakes.append(f"{field}: expected {case[field]}, got {answer[field]}")
    limit = case.get("confidence_below")
    if limit is not None and answer["confidence"] >= limit:
        mistakes.append(f"confidence: expected below {limit}, got {answer['confidence']}")
    return mistakes


def main():
    cases = json.loads(CASES_FILE.read_text(encoding="utf-8"))
    category_ok = 0
    all_ok = 0
    calls = 0
    for number, case in enumerate(cases):
        if number:
            time.sleep(PAUSE)
        before = len(usage_lines())
        try:
            status, answer = ask(case["text"])
        except OSError as error:
            print(f"Stopped: no reply from {URL} ({error}). Is the app running?")
            return
        new_lines = usage_lines()[before:]
        if not new_lines:
            print("Stopped: the AI was not called. Check LLM_STUB=0 and LLM_ENABLED=true.")
            return
        calls += len(new_lines)
        mistakes = find_mistakes(case, status, answer)
        category_ok += status == 200 and answer["category"] == case["category"]
        all_ok += not mistakes
        print(f"{case['id']}. {'OK   ' if not mistakes else 'WRONG'} {case['text'][:50]}")
        print(f"     model: {new_lines[-1]['model']}")
        for mistake in mistakes:
            print(f"     {mistake}")
    total = len(cases)
    print()
    print(f"Category correct: {category_ok} of {total} ({category_ok / total:.0%})")
    print(f"Everything correct: {all_ok} of {total}")
    print(f"Prompt: {new_lines[-1]['prompt_version']}, date: {new_lines[-1]['time'][:10]}, calls to the AI: {calls}")


if __name__ == "__main__":
    main()

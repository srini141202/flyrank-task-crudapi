# ADR 0002: LLM provider — OpenRouter

- **Status:** Accepted
- **Implemented:** No, `/triage` does not call the AI yet. The account, API key and settings are ready, and one
  test call with `llm/hello.py` succeeded.
- **Not covered here:** whether to put the provider behind our own interface ("provider
  abstraction"). That is a separate decision, not made yet.

## Context and problem

The endpoint needs a model to talk to. The assignment requires a $0 path with no credit
card and offers two lanes. Both are reached with the same OpenAI Python SDK, by changing
three settings: base URL, API key and model ID.

The facts below come from the assignment PDF (Week 7, A17). OpenRouter's documentation, checked on
2026-12-23, confirms the limits of 20 requests per minute and 50 per day for accounts that have bought
less than 10 credits. It does not say whether failed requests count, so this design assumes that
they do. Limits and free models can change.

## Options considered

| | OpenRouter (hosted) | Ollama (local) |
|---|---|---|
| Setup | Sign up, turn on two privacy settings, create an API key | Install the app, download a model (`gemma3:1b`, about 815 MB) |
| Base URL | `https://openrouter.ai/api/v1` | `http://localhost:11434/v1/` |
| API key | A real secret, kept in `.env` | The literal string `ollama` (required but ignored) |
| Model | `openrouter/free` (routes to whichever free model is available) | Fixed, e.g. `gemma3:1b` |
| Limits | 20 requests per minute, **50 per day; assume failed requests count** | None |
| Privacy | Free endpoints need settings that allow prompts to be **used for training and published** | Nothing leaves the machine |
| Works from the Docker container | Yes, as it is | Needs `host.docker.internal` instead of `localhost` |
| "Wrong key gives 401, no retry" checkpoint (Stage 4) | Can be tested for real | Cannot be tested for real: Ollama ignores the key |
| Repeatability | Lower: `openrouter/free` may answer with different models | Higher: one fixed model |
| What it teaches | A real hosted API: keys, quotas, 401/429 errors, usage data | A local sandbox without quotas |

## Decision

**OpenRouter**, model `openrouter/free`, with **invented test data only**.

## Reasons

- Nothing to install, and no Docker networking change.
- It makes the API-key, 401 and 429 lessons real, including the Stage 4 checkpoint.
- Stub mode (`LLM_STUB=1`) and tests against a fake local server keep real calls well under the daily limit.

## Consequences and limitations

- **Privacy:** prompts sent through free endpoints may be used for training and published.
  Only made-up support messages are ever sent: no real personal, confidential or employer data.
- **Quota:** 50 requests a day, and we assume failed requests count. A buggy retry loop could use the
  whole allowance quickly. Every live run is planned, with its request count stated beforehand.
- **Varying model:** `openrouter/free` can route to different models, so evaluation scores
  may vary between runs. The model that actually answered (reported in the response) is logged.
- **Cost:** $0 on the free tier. The README's 10,000-requests-a-day estimate will have to use
  a paid model's published price, because the free tier cannot serve that volume.
- **Secret handling:** the API key lives only in `.env`, which is git-ignored. `.env.example`
  lists the variable names with placeholders instead of the real key. The key is never printed or committed.
- **Switching later:** changing provider means changing three settings (base URL, key, model), not code.

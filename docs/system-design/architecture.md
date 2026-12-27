# Architecture: `POST /triage`

> **Status: IMPLEMENTED (Stage 5).** Everything on this page is built and tested.

`POST /triage` takes one customer support message and returns one sorting decision as
validated JSON: what kind of problem it is and how urgent it is. The decision is made by an
LLM, but the endpoint never returns the model's raw text. The exact fields and categories
are defined in [`JOB-CARD.md`](../../JOB-CARD.md).

![Architecture of POST /triage: clients call main.py, main.py calls the llm package, the llm package calls OpenRouter over HTTPS](diagrams/architecture.svg)

Editable source: [`diagrams/architecture.mmd`](diagrams/architecture.mmd) (Mermaid).
The SVG was rendered from it with Mermaid 11.17.2.

How one request travels through these components, step by step: [request-lifecycle.md](request-lifecycle.md).
What happens when something fails: [failure-handling.md](failure-handling.md).

## How to read the diagram

| Visual | Meaning |
|---|---|
| Solid outline | Exists today (built and tested) |
| Thick brown arrow | An HTTP request that crosses a boundary (client → our app, our app → internet) |
| Thin grey arrow | A Python function call inside our app (no network) |
| Dotted arrow | Reading a file or setting, writing a log, or test traffic |
| Outer boxes | Boundaries: client side, our application, the external AI provider |

Arrows show **who calls whom**. Each answer travels back along the same arrow.

| Colour | Component type |
|---|---|
| Grey | Clients (who calls our API) |
| Teal | FastAPI routes in `main.py` |
| Red | Validation (checking data before trusting it) |
| Blue | Business logic: the triage service |
| Indigo | The OpenAI SDK client |
| Amber | Files and settings read at runtime |
| Green | Logs |
| Brown / orange | The external provider (OpenRouter) |
| Purple | The AI model |

## Components and responsibilities

| Component | Status | Its one job | Must not |
|---|---|---|---|
| Client (curl, Swagger UI) | Exists | Sends `POST /triage` with a JSON body | Send or ever see our provider API key |
| Eval script `evals/run_eval.py` | Exists | Sends 8 hand-labelled cases **through the API**, like a real client, and scores the answers (an end-to-end test) | Run inside the app or during real requests |
| `main.py` routes | Exists | Receive the request, check the input, the kill switch and stub mode, call `llm/`, turn the result into a status code and JSON | Talk to the provider directly or contain prompt text |
| Input validation (`main.py`) | Exists | Reject bad input with HTTP 400 naming the field, **before** any model call | Let bad input reach the model (it costs quota) |
| Triage service (`llm/`) | Exists (`llm/triage.py`) | Run one triage: build messages, call the SDK client, retry once if it can help, validate, repair once, log, and keep to the 60-second total limit | Know about HTTP status codes or routes |
| OpenAI SDK client (`llm/`) | Exists (`llm/triage.py`) | Send one request to the provider. Our own code stops it after 30 seconds | Retry on its own (`max_retries=0`): the triage service decides |
| Output validation (`llm/`) | Exists (`llm/triage.py` and `llm/schema.py`) | Treat the model's text as untrusted: parse JSON, check it against the schema, repair once | Return raw model text to the caller |
| `prompts/triage-v1.md` | Exists | The versioned instructions (system prompt) | Contain user data or code |
| `.env` settings | Exists: base URL, API key, model, `LLM_STUB` and `LLM_ENABLED` | Hold the base URL, API key, model and switches outside the code | Be committed to Git |
| Logs | Exists (`logs/usage.jsonl`, `logs/quarantine.jsonl`) | One usage line per model call, also when the call fails; a quarantine line only when the model's answer is still invalid after the one permitted repair attempt | Be sent to the client |
| OpenRouter | External service | Check our key and limits, route the request to a free model | (Not ours to control) |
| AI model | External | Read the messages and write text back | (Not ours to control; treated as untrusted) |

Files in `llm/` so far:

| File | What it holds |
|---|---|
| `schema.py` | The output schema `TriageResult`: the only fields, values and limits allowed in an answer |
| `triage.py` | Reads the prompt once at startup. `triage_message(text)` asks the AI, checks the answer, repairs it once if needed, and quarantines it if it is still invalid. Also holds the time limits, the retry and the usage log |
| `hello.py` | A throwaway script that checks the connection to the provider. The API does not use it |

## Boundaries

- **Client side → our application:** HTTP from the caller into the `api` container on port 3000. `/triage` has no login (it does not use the login check that guards `/protected`).
- **Our application → internet:** HTTPS from the SDK client to `https://openrouter.ai/api/v1`, carrying our API key in an `Authorization: Bearer` header. This is the only place the key travels.
- **Inside our application:** plain Python function calls between `main.py` and `llm/`, plus reading the prompt file and settings and writing logs.

Existing parts not drawn, because `/triage` does not use them: PostgreSQL (the `db`
container used by `/tasks`) and Supabase Auth (used by `/auth` and `/protected`).

## Technologies and why

| Technology | Status | Why |
|---|---|---|
| FastAPI | Exists | The API built in earlier assignments; the PDF says to add the endpoint to it |
| Pydantic | Exists (comes with FastAPI) | Input and output schemas, with enums for closed category lists |
| python-dotenv + `.env` | Exists | Keeps secrets and settings out of the code |
| Docker Compose | Exists | Runs the `api` and `db` containers with one command |
| OpenAI Python SDK (`openai`) | Installed (3.76.1) | A client library that speaks the request shape most providers copy; pointing it at OpenRouter is configuration, not code |
| OpenRouter, model `openrouter/free` | Chosen ([ADR 0002](decisions/0002-provider-openrouter.md)) | Hosted, free, no credit card; makes keys, 401s and rate limits real |
| Mermaid | Docs only | Diagrams kept as text next to the code |

## Key decisions

| ADR | Decision | Status |
|---|---|---|
| [0001](decisions/0001-project-structure.md) | Thin `main.py` + `llm/` package; `/triage` added to the existing app | Accepted |
| [0002](decisions/0002-provider-openrouter.md) | OpenRouter (hosted) instead of Ollama (local) | Accepted |
| [0003](decisions/0003-input-validation.md) | Input is checked inside `/triage`: 400 naming the field, shared handler unchanged | Accepted |
| [0004](decisions/0004-retry-and-error-handling.md) | One retry for temporary provider failures; our own 503/504 to the client | Accepted |

All ADRs: [decisions/README.md](decisions/README.md).

## Known limitations

- **Prompt injection is reduced, not prevented.** Customer text is sent as a separate `user` message and the
  output is validated, but a tricked answer that uses permitted values still passes. See
  [request-lifecycle.md](request-lifecycle.md#prompt-injection).
- **Startup dependency.** The whole app needs Postgres and Supabase settings to start, even if a client only uses
  `/triage`. The example settings have a valid shape, so a clean copy starts without a Supabase account; signup and login
  do not work with them. See [ADR 0001](decisions/0001-project-structure.md).
- **The evaluation is small.** It has 8 cases, and `openrouter/free` can pick a different model for each one, so the score can
  change between runs. The current score is in the [README](../../README.md#evaluation).
- **The `Dockerfile` copies only what it names.** A new folder that the app needs must be added
  there. In the same way, the container receives only the settings listed in `compose.yaml`.
- **A slow provider can make a client wait up to 60 seconds.** That is our total limit for one message.
- **Good answers are not stored**, so a rude or wrong answer that passes validation is only noticed when people report it.

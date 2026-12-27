# Architecture: `POST /triage`

> **Status: PARTLY IMPLEMENTED (Stage 3).**
> Built: the `POST /triage` route, input validation, stub mode, the prompt file, the call to the AI, output validation
> with one repair, and the quarantine log.
> Retries, a total time limit, the kill switch, the usage log and `evals/` do not exist yet.
> Components with a **dashed outline** are not built yet or not finished. Components with a **solid outline** exist today.
> This page will be updated stage by stage as each part is built and tested.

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
| Dashed outline | Proposed: not built yet, or not finished. `.env` and `llm/` are dashed because they exist but are incomplete |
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
| Eval script `evals/run_eval.py` | Proposed | Sends 8 hand-labelled cases **through the API**, like a real client, and scores the answers (an end-to-end test) | Run inside the app or during real requests |
| `main.py` routes | Exists | Receive the request, check the input, call `llm/`, turn the result into a status code and JSON | Talk to the provider directly or contain prompt text |
| Input validation (`main.py`) | Exists | Reject bad input with HTTP 400 naming the field, **before** any model call | Let bad input reach the model (it costs quota) |
| Triage service (`llm/`) | Partly: `llm/triage.py` builds the messages, calls the client, checks the answer and quarantines failures. The kill switch and usage log are proposed. Stub mode is in `main.py` for now | Run one triage: stub mode, kill switch, build messages, call the SDK client, validate, log | Know about HTTP status codes or routes |
| OpenAI SDK client (`llm/`) | Partly: it calls the provider with a 30-second timeout and no retries. The retry policy is proposed (Stage 4) | Send the request to the provider with an explicit timeout and retry policy | Keep the SDK's default 10-minute timeout |
| Output validation (`llm/`) | Exists (`llm/triage.py` and `llm/schema.py`) | Treat the model's text as untrusted: parse JSON, check it against the schema, repair once | Return raw model text to the caller |
| `prompts/triage-v1.md` | Exists | The versioned instructions (system prompt) | Contain user data or code |
| `.env` settings | Exists, with the base URL, API key, model and the stub switch; the kill switch is proposed | Hold the base URL, API key, model and switches outside the code | Be committed to Git |
| Logs | Partly: the quarantine log exists; the usage line is proposed | One usage line per model call; a quarantine line only when the model's answer is still invalid after the one permitted repair attempt | Be sent to the client |
| OpenRouter | External service | Check our key and limits, route the request to a free model | (Not ours to control) |
| AI model | External | Read the messages and write text back | (Not ours to control; treated as untrusted) |

Files in `llm/` so far:

| File | What it holds |
|---|---|
| `schema.py` | The output schema `TriageResult`: the only fields, values and limits allowed in an answer |
| `triage.py` | Reads the prompt once at startup. `triage_message(text)` asks the AI, checks the answer, repairs it once if needed, and quarantines it if it is still invalid |
| `hello.py` | A throwaway script that checks the connection to the provider. The API does not use it |

More files will be added here as they are built.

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
| [0004](decisions/0004-retry-and-error-handling.md) | One retry for temporary provider failures; our own 503/504 to the client | Accepted (some details open) |

All ADRs: [decisions/README.md](decisions/README.md).

## Known limitations

- **Prompt injection is reduced, not prevented.** Customer text is sent as a separate `user` message and the
  output is validated, but a tricked answer that uses permitted values still passes. See
  [request-lifecycle.md](request-lifecycle.md#prompt-injection).
- **Startup dependency (accepted for now, revisit in Stage 5).** `main.py` imports
  `repository` and `auth` and calls `repository.init_db()` when the app starts, and
  `auth.py` refuses to start without Supabase settings. So `/triage` cannot run unless
  Postgres is reachable and Supabase is configured, even though it uses neither. This
  comes from reading the code; it has not been tested in this assignment yet. It also
  affects the PDF's Stage 5 "stranger clones and runs it" checkpoint. Options will be
  investigated in Stage 5. Authentication will not be weakened to solve it. See
  [ADR 0001](decisions/0001-project-structure.md).
- **The `Dockerfile` copies only what it names.** A new folder that the app needs must be added
  there. In the same way, the container receives only the settings listed in `compose.yaml`.
- **The 30-second timeout does not limit the total time.** One real test with two calls took 95 seconds. The cause has not
  been checked yet. To be fixed in Stage 4.

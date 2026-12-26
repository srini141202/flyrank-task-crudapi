# ADR 0001: Project structure for the triage endpoint

- **Status:** Accepted
- **Implemented:** Partly. `/triage` is in the existing app and `llm/` holds the output schema. The code that calls the AI
  does not exist yet.
- **Covers:** where the LLM code lives, and whether `/triage` joins the existing app or becomes a separate service.

## Context and problem

`POST /triage` has many separate jobs: check the input, load a versioned prompt, call an
external LLM provider with a timeout and retries, parse and validate the answer, repair it
once, log usage, quarantine failures, and honour a stub mode and a kill switch.

The existing app already separates responsibilities: `main.py` holds routes, validation
and status codes, and `repository.py` holds all the SQL (refactored that way in an earlier
assignment). The assignment PDF says to "add one endpoint to the API you have been
growing all program".

Two questions:
1. Where does the LLM code live?
2. Is `/triage` part of the existing FastAPI app, or a separate service?

## Decision 1: where the LLM code lives

### Options considered

| | Option 1: everything in the route in `main.py` | Option 2: thin `main.py` + `llm/` package |
|---|---|---|
| Advantages | Everything in one place; no imports to follow | One job per file; timeout and retry changes stay inside `llm/`; `llm/` can be tested without HTTP; same pattern as `repository.py` |
| Disadvantages | The route grows to 100+ lines; HTTP and model logic mixed; hard to test without a real model call | More files and imports to track; following one request means opening several files |
| Complexity | Lowest at first, highest later | Slightly higher at first, stays steady |

### Decision

**Option 2.** `main.py` keeps the HTTP concerns. A new `llm/` package holds everything about
the model. The prompt lives in `prompts/` and the evaluation set and script in `evals/`. All
three folders are at the repository root, next to `main.py`. The existing app is not
reorganised (the PDF's example layout uses `src/`, but this repo has no `src/`).

### Reasons

- It is the pattern already used and understood (`repository.py`).
- The assignment adds many separate safety mechanisms. In one function they would hide each other.
- The evaluation script stays outside the app and calls the API like a real client, so it also catches mistakes in `main.py` (an end-to-end test).

## Decision 2: same app or separate service

### Options considered

| | Option A: add `/triage` to the existing app | Option B: a separate triage service |
|---|---|---|
| Advantages | What the PDF asks for; one container, one port, one `docker compose up`; nothing new to learn | Could start without Postgres or Supabase; could be restarted, scaled or switched off on its own |
| Disadvantages | `/triage` depends on Postgres and Supabase at startup (see Consequences) | A second app, Dockerfile, port and set of settings; against the PDF's wording; a microservice split this project does not need |
| Complexity | Low | Noticeably higher |

### Decision

**Option A.** `POST /triage` is added to the existing FastAPI app, in the existing `api` container.

### Reasons

It matches the assignment, keeps one application that is easy to understand, and avoids adding
architecture just to look sophisticated.

## Consequences and limitations

- **Startup dependency (accepted for now; revisit in Stage 5).** When the app starts,
  `main.py` imports `repository` and `auth` and calls `repository.init_db()`. `auth.py`
  raises an error if the Supabase settings are missing. Startup happens before any route
  exists, so if either check fails, no route answers, including `/triage`, which uses
  neither Postgres nor Supabase. This is from reading the code. It has not been tested
  in this assignment yet; an earlier assignment's notes record that empty Supabase settings
  are rejected at startup. It also affects the PDF's Stage 5 checkpoint, where a stranger
  clones the repo, adds a key and runs it: today they would also need a Supabase project.
  Possible solutions are to be investigated in Stage 5 and brought back for a decision.
  **Existing authentication must not be weakened to solve it.**
- The `Dockerfile` copies named files only (`COPY main.py repository.py auth.py .`).
  `llm/` and `prompts/` must be added to it, or the container starts without them.
- There are more files to navigate; `docs/system-design/architecture.md` is the map.

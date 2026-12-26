# ADR 0003: Input validation — field-specific HTTP 400 for `/triage`

- **Status:** Accepted
- **Implemented:** Yes, in Stage 1.
- **Not covered here:** the exact wording of the messages, which comes from Pydantic. The maximum length of `text` is
  2,000 characters, set in [`JOB-CARD.md`](../../../JOB-CARD.md).

## Context and problem

The assignment requires invalid input to `/triage` to return HTTP 400 with a JSON message **naming the
field**, before any model call.

The existing app has one shared handler for `RequestValidationError` in `main.py`. For every endpoint it
returns the same reply, which does not name the field:

```json
{"error": "Bad request: Invalid input"}
```

The behaviour of the endpoints from the earlier assignments (A1–A5) must not change.

The pattern already used by `POST /tasks` (an optional field plus an `if` check in the function) is not
enough. It catches a missing value, but a wrong type such as `{"text": 123}` is rejected by FastAPI
before the function runs, so the client still gets the general message.

## Decision

**Option A: validate inside the `/triage` function.** The endpoint accepts any well-formed JSON body and
checks it itself with a Pydantic model, turning a `ValidationError` into a 400 that names the field.
The shared handler is not changed.

Simplified sketch, not final code:

```python
def triage(body: Any = Body()):
    try:
        data = TriageRequest.model_validate(body)
    except ValidationError as exc:
        ...  # 400 naming the field
```

### What the client receives

| Situation | Response | Produced by |
|---|---|---|
| `text` is missing | **400 naming `text`** | `/triage` |
| `text` has the wrong type, e.g. `123` | **400 naming `text`** | `/triage` |
| `text` is empty (`""`) | **400 naming `text`** | `/triage` |
| `text` is only whitespace (`"   "`) | **400 naming `text`** | `/triage` |
| `text` is too long | **400 naming `text`** | `/triage` |
| Malformed JSON, e.g. `{bad` | **General 400**, no field named | The existing shared handler |

The AI is not called in any of these cases.

This ADR is about the **client's input** only. An **AI answer** that is still invalid after one repair
returns **422**, which is a different check: see [ADR 0004](0004-retry-and-error-handling.md).

## Options considered

| | **A: inside `/triage` (chosen)** | B: path rule in the shared handler | C: custom FastAPI route class | D: change the shared handler for all |
|---|---|---|---|---|
| Edits code shared by A1–A5 | **No** | Yes | No | Yes |
| A1–A5 replies change | **No** | No, if the rule is correct | No | **Yes**, breaks the requirement |
| Where the `/triage` logic lives | **All in one place** | Split between handler and endpoint | In a separate class | In the shared handler |
| `/docs` describes `text` automatically | No | Yes | Expected, not tested | Expected, not tested |
| If the URL is renamed | Still works | The rule silently stops applying | Still works | Still works |
| Readability | Simple | Simple | Harder to explain | Simple |

## Reasons

The check stays inside `/triage`, with all its code together, and nothing changes for A1–A5.

It also uses the same pattern (`model_validate` and `ValidationError`) that is planned for checking the
AI's answer in Stage 3, so there is one idea to learn and maintain.

## Consequences and limitations

- **`/docs`:** the automatic API page no longer describes the `text` field. It can probably be added by
  hand; this has not been tested.
- **Malformed JSON** keeps the general message. FastAPI rejects it before our function runs, and there is
  no field to name.
- **A body that is valid JSON but not an object**, such as `[]`, has no field to name either. `/triage`
  returns a 400 that refers to the body.
- **Whitespace-only text** is not caught by a minimum length alone. The text must be stripped first.
- **Several errors at once:** only the first one is reported.
- **An unreadable field name** (a broken Unicode character) gives Pydantic no field to name, so the 400 refers to the body.

## Evidence

**Before the decision.** Checked with small throwaway scripts that used the project's installed FastAPI and
Pydantic and a copy of the shared handler. **The real application was not run or changed.**

- Option A returned a 400 naming `text` for missing, wrong-type, empty and overlong values, and the
  general 400 for malformed JSON. The copied `/tasks` reply for a wrong type did not change.
- Options B and C also named the field in the same four cases.
- Whitespace-only text was tested on the Pydantic model alone: accepted with only a minimum length,
  rejected when stripping was added.

**On the real endpoint (Stage 1).** `main.py` was tested with a fake in-memory database:

- `/triage` returned a 400 naming `text` for missing, wrong-type, empty, whitespace-only and overlong values, a 400 naming an
  extra field, and the general 400 for malformed JSON.
- 22 requests to the existing routes got the same replies before and after the change. Successful logins were not tested.

A missing `text` was also checked with `curl` against the app running in Docker.

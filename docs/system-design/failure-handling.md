# Failure handling: `POST /triage`

> **Status: PARTLY IMPLEMENTED (Stage 3).** The two **400** rows, the repair, the **422** and the quarantine log exist in
> code. When a call to the AI fails, the client gets our own **503**, but there is **no retry yet**, a timeout also gives
> 503 instead of 504, and `LLM_ENABLED` does not exist yet.
> The decisions on this page are approved ([ADR 0003](decisions/0003-input-validation.md) and
> [ADR 0004](decisions/0004-retry-and-error-handling.md)),
> but the rest of this behaviour does not exist in code yet. Details still to be decided are marked **OPEN**.

This page describes what happens when a request does not go to plan. The success path is in
[request-lifecycle.md](request-lifecycle.md); the components are in [architecture.md](architecture.md).

![Flowchart of the failure paths of POST /triage: checks before the AI call, failed calls to OpenRouter with one retry, and invalid AI answers with one repair](diagrams/failure-handling.svg)

Not shown in the diagram: if the required `Retry-After` wait is longer than the remaining total request time
budget, the application skips the retry and returns HTTP 503.

Editable source: [`diagrams/failure-handling.mmd`](diagrams/failure-handling.mmd) (Mermaid).
The SVG was rendered from it with Mermaid 11.17.2.

## How to read the diagram

| Part | Meaning |
|---|---|
| Blue hexagon | A decision |
| Purple box | Prepares or sends an AI call |
| Orange thick arrow | Goes back for another AI call (a retry or a repair) |
| Dashed outline | The step is agreed; a detail of it is still **OPEN** |
| Rounded box | The response the client receives: green = success, yellow = 4xx, red = 5xx |

## What happens for each failure

| What went wrong | AI called? | Retry? | Client receives |
|---|---|---|---|
| `text` is missing, wrong type, empty, only whitespace or too long | No | No | **400**, naming the field |
| Request body is malformed JSON | No | No | **400**, general message (no field to name) |
| `LLM_ENABLED=false` | No | No | **503** |
| Timeout | Yes | Once | **504** if the retry also times out |
| Connection failure (no connection to OpenRouter) | Attempted | Once | **503** |
| OpenRouter 5xx | Yes | Once | **503** |
| OpenRouter 429, temporary rate limit (per minute) | Yes | At most once | **503** |
| OpenRouter 429, daily quota used up | Yes | No | **503** |
| OpenRouter 400, 401 or 403 | Yes | No | **503** |
| Reply arrives with no answer inside (an error inside a 200, damaged or empty) | Yes | No, and no repair: there is nothing to correct | **503** |
| AI answer fails validation | Yes | No: **repair** once | **422** if the repaired answer also fails |

If the retry fails in a different way from the first try, the response follows the **last** failure.

## The retry rule

> Retry only when the problem might go away by itself.

- **Transient (temporary) failures** can clear without us changing anything: timeouts,
  connection failures, 5xx and the per-minute 429.
- **Permanent failures** cannot. A wrong API key (401) is still wrong four seconds later;
  a person has to fix it. Retrying only adds waiting time and uses up quota.

### How permanent errors are never retried

The policy is an **allow-list**: only the four transient failures above may be retried.
**Everything else is not retried**, including 400, 401, 403 and any code we did not expect.
Listing what may be retried is safer than listing what may not: an error we forgot about
stops at once instead of wasting quota.

### One retry per AI operation

One request to `/triage` can contain two AI operations: the first call and, if the answer is
invalid, the repair call. **Each operation may be retried once**, so a request can make at most
4 calls to OpenRouter.

### The SDK's default is not our policy

The OpenAI Python SDK has its own retry behaviour, which applies if we configure nothing. It is separate
from the policy we chose:

| | SDK default (`openai` 3.76.1) | Our policy ([ADR 0004](decisions/0004-retry-and-error-handling.md)) |
|---|---|---|
| Retries per call | 2, so up to 3 requests | 1, so up to 2 requests |
| Timeouts, connection failures, 5xx | Retried | Retried |
| 429 | Retried, unless the response headers stop it (for example, a very long `Retry-After`) | Depends on the cause: see [the 429 rule](#our-429-rule) |
| 401 | Not retried | Not retried |

The SDK column was checked in the installed package's code and by counting requests to a local fake
server. Our policy is **not implemented yet**. In Stage 4 the SDK's retries must be set explicitly, so that
they do not add to ours.

### Our 429 rule

**Not every 429 is retried.** It depends on the cause:

| Cause of the 429 | Our application |
|---|---|
| Temporary rate limit | Retries **at most once**, and only if the retry delay fits in the total request time budget. Otherwise it returns **503** |
| Daily quota used up | **Does not retry.** It returns **503** with our own error message |

This is our policy, not the SDK's default. How to tell the two causes apart is still **OPEN** (Stage 4).

## `Retry-After`

`Retry-After` is an HTTP response header, usually sent with a 429 or 503. In it the provider tells
us how long to wait before trying again. It is an **instruction from the provider, not a guarantee
that the retry will succeed**: the service may still be busy after the wait.

| Situation | What we do |
|---|---|
| Retryable failure, short wait | Wait at least that long, then make the one retry |
| Retryable failure, wait too long for the time budget | Do not retry; send the 5xx response now |
| Header missing or unreadable | Use our own delay (OPEN) |
| Failure is not retryable (for example 401) | Ignore the header; no retry |

- It affects **when** we retry, or cancels the retry. It never adds a second retry.
- It has two formats: a number of seconds, or an HTTP date. The code must handle both.
- A very long wait may be a hint that the daily quota is used up, but this is not a decided rule.
- **Not verified:** whether OpenRouter's free tier sends `Retry-After`. The design works without it.

## What the client is told

The status code describes the **client's** request to us, not our request to OpenRouter. If our API
key is wrong, the client did nothing wrong and cannot fix it, so passing on a 401 would mislead them.

- OpenRouter's status codes and error messages are **never** passed on. The client receives our own
  code and our own short message, in the API's existing error shape, for example:

  ```json
  {"error": "The triage service is temporarily unavailable. Please try again later."}
  ```

- Raw model text is never returned, on success or on failure.
- **422 is an exception to the reasoning above.** An invalid AI answer is not the client's fault, so a
  5xx such as 502 would arguably fit better. The assignment requires 422, so we use 422.

## What we log

The real cause goes to our logs, because we are the ones who have to fix it.

- **Log:** the kind of failure, the provider's status code, whether a retry or repair happened,
  the duration, the model and the prompt version.
- **Never log:** the API key, or request headers that contain it.
- **Keep the user's message out of ordinary logs.** It may contain sensitive text.
- **Quarantine log** (`logs/quarantine.jsonl`, only when the repaired answer also fails): the assignment
  requires the raw model output **with the input**, the validation error and the prompt version. This
  is the one place where input is stored. It is acceptable for this project because only invented test
  data is used. The `logs/` folder is git-ignored. In Docker it is a
  volume, so the log survives when the container is replaced.
  Real customer data would need redaction and a deletion policy first.

## Repair and retry together

A retry handles **no answer**; a repair handles a **wrong answer**. Both can happen in one request.

**Illustration only, not an approved timeout configuration:** if each call were limited to 30 seconds,
4 calls that each take the full time would add up to about 120 seconds, plus the waits between them.
The example shows why a total time budget is needed.

## Open decisions

| Open | Decide in |
|---|---|
| Retry delay, exponential backoff and jitter | Stage 4 |
| How to tell a temporary 429 from a used-up daily quota | Stage 4 |
| Timeout per call and total request time budget, including a repair call | Stage 4 |

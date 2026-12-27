# Failure handling: `POST /triage`

> **Status: IMPLEMENTED (Stage 4).** Everything on this page exists in code. It was tested with a fake provider; the 401
> case was also tested with the real one.
> The decisions are recorded in [ADR 0003](decisions/0003-input-validation.md) and
> [ADR 0004](decisions/0004-retry-and-error-handling.md).

This page describes what happens when a request does not go to plan. The success path is in
[request-lifecycle.md](request-lifecycle.md); the components are in [architecture.md](architecture.md).

![Flowchart of the failure paths of POST /triage: checks before the AI call, failed calls to OpenRouter with one retry, and invalid AI answers with one repair](diagrams/failure-handling.svg)

Not shown in the diagram: the 60-second limit for the whole message. When it runs out, the client gets a 504 at once,
whatever step is running. The 5-second question is also asked for a 408 or a 5xx that names a wait.

Editable source: [`diagrams/failure-handling.mmd`](diagrams/failure-handling.mmd) (Mermaid).
The SVG was rendered from it with Mermaid 11.17.2.

## How to read the diagram

| Part | Meaning |
|---|---|
| Blue hexagon | A decision |
| Purple box | Prepares or sends an AI call |
| Orange thick arrow | Goes back for another AI call (a retry or a repair) |
| Rounded box | The response the client receives: green = success, yellow = 4xx, red = 5xx |

## What happens for each failure

| What went wrong | AI called? | Retry? | Client receives |
|---|---|---|---|
| `text` is missing, wrong type, empty, only whitespace or too long | No | No | **400**, naming the field |
| Request body is malformed JSON | No | No | **400**, general message (no field to name) |
| `LLM_ENABLED` is anything other than `true` (not set counts as `true`) | No | No | **503** |
| Timeout: our 30-second limit for one call | Yes | Once | **504** if the retry also times out |
| The 60-second limit for the whole message runs out | Yes | No | **504** |
| Connection failure (no connection to OpenRouter) | Attempted | Once | **503** |
| OpenRouter 408 (it timed out) or 5xx | Yes | Once | **503** |
| OpenRouter 429, no wait named or at most 5 seconds | Yes | Once | **503** |
| OpenRouter 429 that asks for more than 5 seconds | Yes | No | **503** |
| OpenRouter 400, 401, 402, 403 or any other 4xx | Yes | No | **503** |
| Reply arrives with no answer inside (an error inside a 200, damaged or empty) | Yes | No, and no repair: there is nothing to correct | **503** |
| AI answer fails validation | Yes | No: **repair** once | **422** if the repaired answer also fails |

If the retry fails in a different way from the first try, the response follows the **last** failure.

## The retry rule

> Retry only when the problem might go away by itself.

- **Transient (temporary) failures** can clear without us changing anything: timeouts,
  connection failures, 408, 5xx and a short 429.
- **Permanent failures** cannot. A wrong API key (401) is still wrong four seconds later;
  a person has to fix it. Retrying only adds waiting time and uses up quota.

### How permanent errors are never retried

The policy is an **allow-list**: only the transient failures above may be retried.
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
| Timeouts, connection failures, 408, 5xx | Retried | Retried |
| 429 | Retried, unless the response headers stop it (for example, a very long `Retry-After`) | Depends on the cause: see [the 429 rule](#our-429-rule) |
| 401 | Not retried | Not retried |

The SDK column was checked in the installed package's code and by counting requests to a local fake
server. The SDK's retries are turned off with `max_retries=0`, so that they do not add to ours.

### Our 429 rule

**Not every 429 is retried.** It depends on how long the provider asks us to wait:

| The provider asks for | Our application |
|---|---|
| Nothing, or at most 5 seconds | Waits, then retries **once** |
| More than 5 seconds | **Does not retry.** It returns **503** with our own error message |

We do not try to find out whether the daily quota is used up: OpenRouter documents no separate message for it. If the
quota is gone and no long wait is named, the cost is one wasted retry.

### How long we wait

A random time between 1 and 2 seconds, or longer if the provider asks for it, up to 5 seconds. The random part keeps
many clients from retrying at the same moment. The assignment suggests waits of 1, 2 and 4 seconds; with only one retry,
only the first wait is needed.

### Time limits

| Limit | Seconds | Covers |
|---|---|---|
| `TIME_LIMIT` | 30 | One call to the provider |
| `TOTAL_LIMIT` | 60 | One customer message: all calls and waits |

The SDK's own `timeout` limits only the silence between two pieces of data. In a test with a fake server that kept
sending small pieces, a 3-second timeout never stopped an 8-second reply. So we use `asyncio.wait_for`, which limits the total time.

## `Retry-After`

`Retry-After` is an HTTP response header, usually sent with a 429 or 503. In it the provider tells
us how long to wait before trying again. It is an **instruction from the provider, not a guarantee
that the retry will succeed**: the service may still be busy after the wait.

| Situation | What we do |
|---|---|
| Retryable failure, short wait | Wait at least that long, then make the one retry |
| Retryable failure, wait longer than 5 seconds | Do not retry; send the 503 now |
| Header missing | Use `X-RateLimit-Reset` if it is there, otherwise our own delay |
| Header unreadable | Use our own delay |
| Failure is not retryable (for example 401) | Ignore the header; no retry |

- It affects **when** we retry, or cancels the retry. It never adds a second retry.
- It has two formats: a number of seconds, or an HTTP date. The code handles both.
- OpenRouter's documentation (checked on 2026-12-27) says that free-model limits send `X-RateLimit-Reset`, not `Retry-After`.
  It does not say whether that time is the minute or the day limit. We have not seen a real 429 yet.
- `X-Should-Retry: false` also cancels the retry.

## What the client is told

The status code describes the **client's** request to us, not our request to OpenRouter. If our API
key is wrong, the client did nothing wrong and cannot fix it, so passing on a 401 would mislead them.

- OpenRouter's status codes and error messages are **never** passed on. The client receives our own
  code and our own short message, in the API's existing error shape, for example:

  ```json
  {"error": "Triage is not available"}
  ```

- Raw model text is never returned, on success or on failure.
- **422 is an exception to the reasoning above.** An invalid AI answer is not the client's fault, so a
  5xx such as 502 would arguably fit better. The assignment requires 422, so we use 422.

## What we log

The real cause goes to our logs, because we are the ones who have to fix it.

- **Usage log** (`logs/usage.jsonl`), one line per call, also for failed calls: the time, the prompt version, the model, the
  tokens, the duration, whether it was a repair, and the result (for a failure, the kind of error).
- **Never log:** the API key, or request headers that contain it.
- **The user's message is not in the usage log.** It may contain sensitive text.
- **Quarantine log** (`logs/quarantine.jsonl`, only when the repaired answer also fails): the assignment
  requires the raw model output **with the input**, the validation error and the prompt version. This
  is the one place where input is stored. It is acceptable for this project because only invented test
  data is used. The `logs/` folder is git-ignored. In Docker it is a
  volume, so the log survives when the container is replaced.
  Real customer data would need redaction and a deletion policy first.

## Repair and retry together

A retry handles **no answer**; a repair handles a **wrong answer**. Both can happen in one request.

Without a total limit, 4 calls of 30 seconds each would add up to about 120 seconds, plus the waits. The 60-second limit
stops that.

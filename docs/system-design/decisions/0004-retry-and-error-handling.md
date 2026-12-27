# ADR 0004: Retry and error handling for provider calls

- **Status:** Accepted
- **Implemented:** Partly. Repair, quarantine and the 422 were built in Stage 3. Timeout, retry and the kill switch are
  planned for Stage 4.
- **Not covered here:** the details listed under "Still open", and input validation
  ([ADR 0003](0003-input-validation.md)).

## Context and problem

`/triage` depends on OpenRouter, a service we do not control. A call can time out, fail to connect,
or be rejected (401, 429, 5xx). An answer can also arrive and be unusable. For each case we must
decide whether to try again and what the client is told.

Constraints: the endpoint is synchronous, so the client waits during every retry. The free tier allows
50 requests a day, and we assume that failed requests count ([ADR 0002](0002-provider-openrouter.md)).

## Decision

1. **Retry only transient failures:** timeouts, connection failures, 5xx and temporary (per-minute)
   429s. Everything else is not retried, including 400, 401, 403 and unexpected codes.
2. **At most one retry per AI operation.** The first call and the repair call are separate operations.
3. **Never expose OpenRouter's status codes or messages to the client.** Return our own response:
   504 for a timeout, 503 for other provider failures. The cause goes to our logs, without the API key.
4. **Invalid AI answer:** one repair attempt. If it still fails validation, write to the quarantine log
   and return 422.
5. **LLM disabled** (`LLM_ENABLED=false`): return 503 without calling the model.

## Options considered

### How many retries

| | 0 retries | **1 retry (chosen)** | 2 or more |
|---|---|---|---|
| Survives a short glitch | No | Yes | Yes, slightly more often |
| Calls per operation | 1 | At most 2 | 3 or more |
| Client's wait | Shortest | Up to about twice as long | Longest |

### What the client receives when OpenRouter fails

| | Pass on OpenRouter's code | **Our own 503/504 (chosen)** |
|---|---|---|
| Simplicity | Simplest | Needs a small mapping |
| Meaning for the client | Misleading: a 401 says "you are not logged in", a 429 says "you sent too many" | Correct: the problem is on the server side |
| Provider details | Leak out | Stay in our logs |

### When the LLM is disabled

| | Fixed fallback answer | **503 (chosen)** |
|---|---|---|
| Client gets a result | Yes, but not a real triage | No |
| Risk | An urgent message is marked "normal" and overlooked | Messages must be sorted by hand while it is off |
| Visibility | Failure can go unnoticed | Failure is obvious |

## Reasons

- One retry covers brief problems while limiting the client's wait and the quota used.
- An allow-list fails safely: an error nobody planned for stops at once.
- A visible 503 is safer for triage than an answer that looks real but is not.

## Consequences and limitations

- If OpenRouter is down for several minutes, one retry is not enough and requests fail.
- One request can make up to 4 calls (first call, its retry, repair, its retry), which uses quota
  and time. A total time budget is needed.
- The SDK has its own default, separate from this policy: `openai` 3.76.1 retries twice, so one call can become
  3 requests. It must be set explicitly, or its retries would add to ours. See
  [failure-handling.md](../failure-handling.md#the-sdks-default-is-not-our-policy).
- `Retry-After` is respected when present: it can delay or cancel the one retry, never add another. It is
  the provider's instruction, not a guarantee of success. Whether OpenRouter's free tier sends it is **not verified**.
- 422 blames the client for something that is not its fault. It is used because the assignment requires it.
- **Kill switch wording:** the assignment's Stage 4 text allows "a safe, deterministic fallback (or a clean
  503)", but its final checklist mentions only the fallback. We chose 503 and will explain it in the README.
- The quarantine log stores the user's message, as the assignment requires. Acceptable only because all data
  is invented; the file must be git-ignored.
- Retrying connection failures is our addition; the assignment lists only timeouts, 429 and 5xx.

## Still open

- Retry delay, exponential backoff and jitter
- How to tell a temporary 429 from a used-up daily quota
- Timeout per call and total request time budget, including the repair call

These will be decided in Stage 4 and added here or in a new ADR.

# Architecture Decision Records (ADRs)

An ADR is a short record of one design decision: the problem, the options, the choice, why,
and what it costs. A decision is marked **Accepted** only once it has been approved.

| ADR | Title | Status | Implemented |
|---|---|---|---|
| [0001](0001-project-structure.md) | Project structure: `llm/` package; `/triage` inside the existing app | Accepted | Partly |
| [0002](0002-provider-openrouter.md) | LLM provider: OpenRouter | Accepted | Yes |
| [0003](0003-input-validation.md) | Input validation: field-specific HTTP 400, checked inside `/triage` | Accepted | Yes |
| [0004](0004-retry-and-error-handling.md) | Retry and error handling for provider calls | Accepted (some details open) | Partly |

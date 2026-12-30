# Implementation details

## Response envelope

Every dispatched fixture call returns the same top-level contract:

```json
{
  "ok": true,
  "data": {"ticket_id": "T-104", "owner": "Mina Chen"},
  "error": null,
  "meta": {"source": "deterministic-local-fixture", "duration_ms": 0.02}
}
```

Failures use `ok: false`, `data: null`, and a typed error object. `ToolError.category` is restricted to `transient`, `fatal`, or `user_fixable`. The public helper is `envelope()` in `backend/app/core.py`.
The envelope redacts credential-like values recursively across `data`, `error`, and `meta`, preserving non-sensitive measurement fields.

## Planner and input validation

`PlannedToolCall` validates a registered tool name and argument object; tool-specific Pydantic schemas then enforce required keys, value lengths, and reject extras before dispatch. Invalid planner output produces an `INVALID_MODEL_OUTPUT` envelope, a `model.quarantine` trace, and no tool dispatch. Direct runner calls apply the same tool argument schemas. At the HTTP boundary, `RunRequest` also rejects unknown fields and constrains scenario, goal, budget, and steps.

## Observation shaping and token budgets

`shape()` first redacts sensitive-key values, serializes data deterministically, and estimates tokens as:

```text
ceil(UTF-8 byte length / 4)
```

The estimate is explicitly labeled `utf8-bytes-div-4-v1`. If a structured object exceeds budget, the shaper first retains its scalar fields (discarding arrays and nested values) when that compact summary fits; otherwise it returns a bounded JSON-text preview. Both transformations set `truncated: true`, and scalar-field compaction also sets `summarized: true`. Content within budget retains the original redacted structure. The shaper rejects non-positive or non-integer budgets. API budgets are constrained to 4–2000; the dashboard currently exposes 4–160.

Truncated observations produce `budget.truncated` trace events with the tool, budget, and estimated token count. Trace redaction preserves measurement fields such as `token_count` and `tokenizer` while redacting credential-like keys such as `api_key`, `access_token`, and `password`.

## Error behavior

| Case | Result and action |
|---|---|
| Retryable transient fixture error | Two failures are recorded; the runner retries with 100 ms then 200 ms delay and succeeds on the third attempt. Failed results are not cached. |
| Timeout fixture | The call returns `TOOL_TIMEOUT` after the 250 ms wait and records `tool.timeout`. Automatic retry is disabled because the operation may still be running, so the error is marked non-retryable. |
| Fatal fixture error | Returns `TOOL_UNAVAILABLE` with category `fatal`; it is not retried. |
| Invalid planner output | Rejected by the Pydantic tool-call schema, quarantined, and returned as `INVALID_MODEL_OUTPUT` with category `user_fixable`; no tool runs. |
| Unknown fixture argument | Returns `INVALID_ARGUMENT` with category `user_fixable`. |

The retry, timeout, and invalid-output paths are deterministic guardrail fixtures. They test the implemented policy without depending on external services.

## Step cap and cache

The API limits `max_steps` to 1–12; the runner also caps it at 12 and rejects non-positive or non-integer limits. Runner mode, scenario, and budget are validated as well. The guardrail plan contains five entries, allowing tests to distinguish a real cap from normal plan completion.

Cache keys are SHA-256 hashes of canonical JSON containing the tool name and sorted arguments, prefixed with the run ID. The cache exists on each `Runner`; only successful envelopes are cached. Cache hits and misses are trace events. This prevents a result from one run being reused in another.

The SQLite store serializes use of its shared connection across threads. SQLite is still a single-process demo store; this lock does not provide multi-process or multi-replica coordination.

## Raw versus shaped ablation

`run_ablation()` executes all ten fixed goals once in raw mode and once in shaped mode, using the same fixture data. The shaped mode has a 20-token budget. Each mode's success is computed from its actual observation, not from the unshaped source data. Per-goal results contain observations, token counts, success outcomes, run IDs, and truncation state; each run's traces are persisted.

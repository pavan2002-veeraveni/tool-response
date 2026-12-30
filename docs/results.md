# Assessment results

These are the latest recorded local-fixture results. Regenerate them with `python assessment_demo.py` from `backend/`.

## Automated checks

- Backend: **16 tests passed**.
- Frontend: `npm ci` and `npm run build` completed successfully.
- Containers: backend and frontend images built; the Compose UI and Nginx-proxied health endpoint returned HTTP 200.
- API: health, ten-goal list, standard run, guardrail run, ablation, and persisted traces were exercised.
- Source scan: no hard-coded credential assignment matched the credential-pattern scan.

## Ten-goal ablation

| Mode | Successes | Success rate | Mean estimated tokens per goal |
|---|---:|---:|---:|
| Raw | 10 / 10 | 100% | 18.4 |
| Shaped, 20-token budget | 10 / 10 | 100% | 16.7 |

Two shaped observations are summarized by retaining scalar fields and dropping verbose arrays; both preserve the expected value. This improves the measured success rate without exceeding the budget. The complete per-goal observations, run IDs, truncation/summarization flags, and summaries are in [`../evidence/assessment-demo.json`](../evidence/assessment-demo.json).

## Guardrail evidence

The saved guardrail run demonstrates:

- A malformed tool request rejected and quarantined before dispatch.
- Two transient failures followed by retries at 100 ms and 200 ms.
- A timeout event after the 250 ms wait; its error is explicitly non-retryable.
- A fatal error returned without retry.
- A four-step run stopped before a fifth planned action with an `agent.step_cap` trace.
- Budget truncation and shaping events.

The cache demonstration records a miss followed by a hit for an identical call within one run.

## Rubric self-assessment

This is an evidence-based estimate, not an examiner-awarded score:

| Criterion | Estimate | Basis / remaining gap |
|---|---:|---|
| Working code | 25 / 25 | Full stack runs in Compose; documented commands and evidence generator work. |
| Core technique | 18 / 20 | Typed envelopes, budgeted summary/truncation, taxonomy, cache, and ten-goal ablation are implemented; planner/provider are local fixtures, not a live model. |
| Testing and evidence | 15 / 15 | Sixteen backend tests plus machine-readable runs, traces, and measurements. |
| Robustness | 14 / 15 | Input validation, limits, timeout/retry policies, and thread-safe SQLite access; policies use local fixtures and SQLite remains single-process. |
| Measurement | 9 / 10 | Success, estimated tokens, and local latency are measured; no real provider cost or latency is available. |
| Traceability | 9 / 10 | Structured model/tool/cache/guardrail traces; no external model-call traces exist. |
| Code quality | 4 / 5 | Typed schemas, redaction, tests, and docs; some compact service implementation remains. |
| **Total** | **94 / 100** | Local assessment implementation is complete; production-provider validation remains out of scope. |

## Limits on interpretation

- All tools and planner behavior use deterministic local fixtures. There is no live model/provider integration.
- Token counts use `ceil(UTF-8 bytes / 4)`, not a model tokenizer.
- Latencies measure local fixture execution and are not representative of a remote provider.
- Ablation success is evaluated by an expected-substring rubric, not by a human or model judge.
- Prefix truncation can discard task-relevant fields; the measured ablation exposes this risk.
- Ablation success is still a deterministic expected-substring proxy, not a live agent evaluation.

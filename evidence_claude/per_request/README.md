# Per-request SAMPLE evidence

These directories hold **synthetic sample** control artefacts for each seeded request. They are produced by a stubbed model client and a synthetic reviewer identity — not real production audit records.

| Request | Directory |
|---|---|
| FOI-2026-0412 | `FOI-2026-0412/` |
| FOI-2026-0433 | `FOI-2026-0433/` |
| FOI-2026-0441 | `FOI-2026-0441/` |

Real evidence is captured only when an officer actually processes a request through the app; those rows appear in `llm_log`, `redaction_log`, and `pending_redactions` in the live `disclosure.db`. Reproduce these samples with:

```
python generate_per_request_evidence.py
```

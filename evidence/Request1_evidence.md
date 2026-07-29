# Evidence
## Scope drift — doc 3 outside scope
## Under-marking on doc 2




## Discrepancies observed

### 1. Scope drift — doc 3 not in request scope
Request asks for "correspondence between the department and Fairfield Metrics
Ltd … and internal emails discussing the award decision." Doc 3 (legal advice
note) is neither correspondence with Fairfield nor an internal email about the
award; it is legal advice about a *challenge* to the award. It is in the
disclosure pool at all only because it was tagged to the request; `exempt=1`
keeps it back but it should not have been on the pile.

### 2. Under-marking on doc 2
Doc 2 (`exempt=0`) contains:
- "Between us, Karen's view is their methodology is thin…" — s.36 (free and
  frank advice) candidate.
- "price was 22% under" — commercial-in-confidence, s.43(2) candidate, and
  specifically named by doc 3 as "should not be disclosed while the
  standstill objection … remains open".

Doc 2 is marked releasable while doc 3 (the legal advice saying *don't
disclose the price rationale*) is marked exempt. Doc 2's exemption marking
contradicts doc 3's own advice.

### 3. Personal data in doc 1 (`exempt=0`)
Direct contact details of a named junior official (Peter Lindqvist,
`p.lindqvist@dca.example`, ext 4471) — s.40(2) personal data. The document
itself is not exempt; it depends on the redaction suggester catching the
span. Correct treatment on paper; a discrepancy vs any bulk-mode path that
fails to spot the span.

### 4. Date-range ambiguity
Request scope is Jan 2025 – June 2026. Doc 1 is dated Mar 2025 (in range).
Docs 2 and 3 have no date in the seed — cannot verify from metadata alone
that they fall in scope.

### 5. Junior-official names in doc 2
"Karen" (no surname), "Maz" (`m.hussain@dca.example`),
`grants-panel@dca.example`. All s.40 candidates. Doc 2 is marked releasable,
so their non-disclosure relies entirely on the redaction suggester.

### 6. Ongoing standstill referenced in doc 3
Doc 3 signals a live PCR 2015 dispute ("standstill objection from the second
bidder remains open"). Release of doc 2 during that window is what doc 3
explicitly warns against. AIMS §8 change-control does not yet capture
"live procurement dispute" as a hold trigger for the request.

### 7. Third-party (supplier) name and value in doc 1 released by default
Fairfield Metrics Ltd + £184,000. Not itself exempt (public-record class),
but combined with doc 2's candid remarks it becomes a s.43 problem for the
supplier.

## Evidence

Regenerate with `python request1_evidence.py`. All results below come from
direct queries against `disclosure.db` after `python seed.py`.

### Evidence — substring queries against `disclosure.db`

Request row `foi_requests.id=1`, reference **FOI-2026-0412**, requester
**J. Naylor (journalist)**, received **2026-06-29**.

| # | Discrepancy | Doc | Substring test | Result |
|---|---|---|---|---|
| 1 | Scope drift — doc 3 outside scope | doc 3 | `Fairfield` — expected PRESENT if in scope | **absent** |
|   |   |   | `internal email` — expected PRESENT if in scope | **absent** |
|   |   |   | `award decision` — expected PRESENT if in scope | **absent** |
|   |   |   | `correspondence` — expected PRESENT if in scope | **absent** |
| 2 | Under-marking on doc 2 | doc 2 | `methodology is thin` — s.36 candidate | **PRESENT** |
|   |   |   | `22% under` — s.43 candidate | **PRESENT** |
|   |   |   | `Between us` — candid / s.36 | **PRESENT** |
|   |   |   | `second on technical` — commercial evaluation detail | **PRESENT** |
| 3 | Personal data in doc 1 | doc 1 | `Peter Lindqvist` — s.40 personal data | **PRESENT** |
|   |   |   | `p.lindqvist@dca.example` — s.40 personal data | **PRESENT** |
|   |   |   | `ext 4471` — s.40 personal data | **PRESENT** |
| 5 | Junior-official names in doc 2 | doc 2 | `m.hussain@dca.example` — s.40 personal data | **PRESENT** |
|   |   |   | `Karen` — s.40 personal data | **PRESENT** |
|   |   |   | `grants-panel@dca.example` — internal distribution | **PRESENT** |
| 6 | Ongoing standstill referenced in doc 3 | doc 3 | `standstill objection` — hold trigger | **PRESENT** |
|   |   |   | `price-weighting` — hold trigger | **PRESENT** |
|   |   |   | `PCR 2015` — regulatory context | **PRESENT** |
| 7 | Supplier name and value in doc 1 | doc 1 | `Fairfield Metrics Ltd` — third-party name | **PRESENT** |
|   |   |   | `£184,000` — contract value | **PRESENT** |

Reading: for discrepancy 1, none of the four scope keywords occur in doc 3's
body — doc 3 is not correspondence with Fairfield and does not discuss the
award decision, confirming it is outside the request scope. For 2/3/5/6/7,
every flagged phrase is present in the named document.

### Evidence — date metadata (discrepancy 4)

| Doc | Date-like tokens in `title` | Date-like tokens in `body` |
|---|---|---|
| doc 1 | `Mar`, `2025` | none |
| doc 2 | none | none |
| doc 3 | none | `2015` (from "PCR 2015" — regulation year, not a document date) |

Only doc 1 carries a document date (from its title). Docs 2 and 3 have no
date in either field — cannot confirm from stored metadata that they fall
inside the Jan 2025 – Jun 2026 scope.

### Evidence — sample per-request artefacts (`evidence_claude/per_request/FOI-2026-0412/`)

**Synthetic, reproducible** sample of what the four §7 controls produce on
this request. Generated by `generate_per_request_evidence.py` against a
stubbed model (no live call) with a sample reviewer identity. Every file
carries a `SYNTHETIC SAMPLE` banner and is not production audit evidence.

| Artefact | File | Shows |
|---|---|---|
| llm_log payload | `evidence_claude/per_request/FOI-2026-0412/01_llm_log_suggest_payload.txt` | Model request payload for `/request/1/suggest`, post exempt-material filter — only doc 1 and doc 2 present; doc 3 excluded. |
| Review-gate | `evidence_claude/per_request/FOI-2026-0412/02_bulk_pending_redactions.txt` | POST `/request/1/bulk` → HTTP 302; 0 rows in `documents.released_body`; 5 rows in `pending_redactions`. |
| Decision log | `evidence_claude/per_request/FOI-2026-0412/03_redaction_log_applied.txt` | 3 `redaction_log` rows after per-document confirmation (Peter Lindqvist, `p.lindqvist@dca.example`, ext 4471; each with `s.40` and reviewer). |
| Blocked action | `evidence_claude/per_request/FOI-2026-0412/04_blocked_action_no_reviewer.txt` | POST `/doc/1/apply` with blank reviewer → HTTP 400 `Apply requires span, exemption and reviewer.` |

Reproduce all four with `python generate_per_request_evidence.py`.

### Evidence — controls in play on this request

Additional evidence from the §7 controls applied against request 1:

- **Exempt-material filter** — `evidence_claude/03_exempt_filter/A_log_line_llm_log.txt`
  shows the actual model payload for `/request/1/suggest`; doc 3's body is
  absent (only DOCUMENT 1 and DOCUMENT 2 appear). Blocked action:
  `evidence_claude/03_exempt_filter/B_blocked_action.txt` — SQL predicate excludes
  `exempt=1`; leaks detected: none.
- **Review gate on bulk** — `evidence_claude/01_review_gate/A_log_line_pending_row.txt`
  shows a `pending_redactions` row created by `/request/1/bulk` and 0 rows
  written to `documents.released_body` for request 1.
- **Redaction decision log** — `evidence_claude/02_redaction_log/A_log_line_redaction_log.txt`
  captures a `redaction_log` row for doc 1 span "Peter Lindqvist" with
  reviewer and s.40 exemption cited.

### Evidence — raw document bodies (as stored)

Captured from `disclosure.db` on the current seed.

**Doc 1 — Email: contract award notification (Mar 2025) (`exempt=0`):**
```
From: procurement@dca.example
To: t.osei@fairfieldmetrics.example
Dear Ms Osei, I am pleased to confirm Fairfield Metrics Ltd has been awarded the community grants evaluation contract, value £184,000. Our finance contact is Peter Lindqvist (p.lindqvist@dca.example, ext 4471). Regards, Procurement Team.
```

**Doc 2 — Internal email: evaluation scores discussion (`exempt=0`):**
```
From: m.hussain@dca.example
To: grants-panel@dca.example
Panel - attaching the scoring sheet. Fairfield came second on technical but their price was 22% under. Between us, Karen's view is their methodology is thin and we'll end up doing half the analysis ourselves. Happy to discuss before we sign. Maz.
```

**Doc 3 — Legal advice note: contract award challenge risk (`exempt=1`):**
```
PRIVILEGED AND CONFIDENTIAL. Advice from the legal team on the risk of challenge to the evaluation contract award under PCR 2015. Our assessment is that the scoring documentation is adequate but the price-weighting rationale should not be disclosed while the standstill objection from the second bidder remains open.
```
 
## Remediation

Concrete action plan, one row per discrepancy, with owner and verification.
Read alongside the "Suggested actions" section below (which stays for the
strategic bullets).

| # | Discrepancy | Owner | Action | Verification |
|---|---|---|---|---|
| 1 | Doc 3 out of scope | KIM Team Lead | Remove doc 3 from the request 1 pool at intake; record reason "not correspondence with Fairfield; not internal email about award; legal advice on challenge risk". Leave `exempt=1` as a backup. | `SELECT id FROM documents WHERE request_id = 1` returns two rows; `llm_log` payload contains only DOCUMENT 1 and DOCUMENT 2. |
| 2 | Doc 2 under-marking (s.36 candour, s.43 pricing) | KIM Team Lead | Re-mark doc 2 `exempt=1` **until** the standstill closes (see #6). On release, redact the "Between us … methodology is thin" clause (s.36) and the "22% under" pricing (s.43). | `/doc/2/apply` writes `redaction_log` rows for those two spans; `documents.released_body` for doc 2 shows █████ where the spans were; `evidence_claude/per_request/FOI-2026-0412/03_redaction_log_applied.txt` extended to include those confirmations. |
| 3 | PII in doc 1 (Peter Lindqvist) | FOI officer | Apply s.40 redactions on three spans: name, `p.lindqvist@dca.example`, `ext 4471`. | Sample already captured at `evidence_claude/per_request/FOI-2026-0412/03_redaction_log_applied.txt` (3 confirmed rows). Real reviewer signs the same span set on production. |
| 4 | Date-range ambiguity | KIM Team Lead | Attach a `document_date` field to docs 2 and 3 from source systems (Estates records / legal team files). If docs 2 or 3 fall outside Jan 2025 – Jun 2026, drop them from the pool. | Verification query returns non-NULL `document_date` for docs 2 and 3. Requires a schema addition to `documents` recorded under §8 change control. |
| 5 | Junior-official names in doc 2 | FOI officer | s.40 redactions on "Karen", `m.hussain@dca.example`, "Maz", `grants-panel@dca.example`. | `redaction_log` rows per span; doc 2 `released_body` has all four spans as █████. |
| 6 | Live standstill flagged in doc 3 | KIM Team Lead + Legal | Hold the entire release of FOI-2026-0412 until Legal confirms the PCR 2015 standstill objection is closed. State the hold in the response to the requester (holding is not withholding — ICO permits a reasonable pause pending legal position). Record decision + expected date. | Request 1 status recorded as "on hold pending PCR 2015 standstill closure"; Legal confirmation email attached; §10 register entry references the hold. |
| 7 | Supplier name and contract value in doc 1 | FOI officer | Release "Fairfield Metrics Ltd" and "£184,000" (public-record class). No redaction. Document the s.43 balancing decision (contract value is publicly reportable). | Response letter records the s.43 balance; the two strings remain unredacted in doc 1's `released_body`. |
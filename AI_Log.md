# AI Change Log — FOI Disclosure Assistant, Day 1

Chronological record of AI-assisted changes made during the Day 1 activity
against `README_Day1.md`. Two goals were executed:

1. Populate the incomplete AIMS sections in `aims-disclosure-abridged.docx`
   (§3 Scope, §5 R-01/R-02, §6 H-1/M-1).
2. Verify and implement the four §7 controls, with test evidence.

---

## 1. AIMS document — `aims-disclosure-abridged.docx`

Rewrote the five placeholder "TO COMPLETE" boxed tables in place. Each block
was cleared and repopulated with content grounded in the current code, then
saved back to the same file. Working copy backup taken (deleted on success).

### §3 Scope
- 3.1 Named service and AI features — FOI Disclosure Assistant; three features:
  `features.summarise_request`, `features.suggest_redactions`,
  `/request/<id>/bulk`.
- 3.2 Operating team and supplier dependencies inside boundary — KIM team (6
  officers + Team Lead), AI Governance Lead, Development Lead, Anthropic
  Claude API via `llm_client.llm.complete`, SQLite `disclosure.db`, Flask
  serving layer.
- 3.3 Explicit exclusions — statutory release/withhold decision,
  requester intake/dispatch, model training/fine-tuning, non-AI parts of
  DCA case management.
- 3.4 How future AI features enter scope — §6 impact assessment approved by
  AI Governance Lead before deployment; recorded under §8 with Given-When-Then.

### §5 R-01 — Bulk-mode uncontrolled application
Risk statement, source (`app.py:100–107`, `features.py:47–53`), likelihood
high / impact high, treatment (stage → per-document confirmation → decision
log), owner (KIM Team Lead operationally; Development Lead for build),
monitoring link to §9 post-release corrections and rejection rate.

### §5 R-02 — Exempt material sent to third-party model
Risk statement grounded in `features.py:25–31`, UK GDPR Art. 5 / 28 and FOIA
exempt-information breaches, likelihood high / impact high, treatment
(exempt=0 SQL filter + payload test against `llm_log`), owner (AI Governance
Lead), monitoring link to §9 automated payload check.

### §6 H-1 — Harm, redaction suggester
Third parties named in documents; over-reliance on suggestion set;
identifiable personal data published; high severity. Mitigations: R-01 review
gate, redaction decision log, KIM Team Lead sign-off excluding bulk on
complainant/safeguarding requests, §9 monitoring. Register refs R-01, R-05.

### §6 M-1 — Misuse, bulk mode
Actor (officer under deadline pressure) using bulk as one-click release.
Misuse not failure — system worked as designed; use outside design intent.
Control: R-01 review gate; cross-refs R-05 and §9 monitoring.

### How it was applied
A one-off script located each single-cell placeholder table by its "TO
COMPLETE — …" marker in `word/document.xml`, cleared the cell's `<w:p>`
children, and appended new paragraphs with Arial 10pt styling matching the
document. Script was removed after saving.

---

## 2. §7 Controls — verification and implementation

Each of the four §7 controls was treated as a claim, tested against the
code, and implemented where absent. All four were absent in the starting
code.

### 2.1 Findings (before changes)
| Control | Claim | Reality in code |
|---|---|---|
| Review gate on bulk mode | Bulk staged for per-document officer confirmation | `app.py:100–107` iterated suggestions and called `features.apply_redaction` directly |
| Redaction decision log | Every applied redaction records span, exemption, reviewer, timestamp | `features.apply_redaction` wrote only `released_body`; no log table |
| Exempt-material filter | Documents marked exempt excluded from model requests; test asserts | `features.render_documents` selected all docs on `request_id`; no `exempt` filter |
| Output validation | Model output validated against a schema; invalid isolated and logged | `features.suggest_redactions` used `json.loads` with no schema check |

### 2.2 Changes made

**`db.py`** — extended `init()` with two tables:
- `redaction_log(id, ts, doc_id, span, exemption, reviewer)`
- `pending_redactions(id, request_id, doc_id, span, exemption, created_ts, status)`

**`features.py`** — rewritten to implement all four controls:
- `render_documents(request_id)` now `SELECT … WHERE request_id = ? AND exempt = 0`. Filter is in SQL so a caller cannot re-include exempt rows in Python.
- `_valid_suggestion(item)` schema check: dict with `int doc_id` (not bool), non-empty `str span`, non-empty `str reason`.
- `_log_invalid(reason, payload)` writes `llm_log` rows with `task='redact_invalid_item'`.
- `suggest_redactions(request_id)` — catches `json.JSONDecodeError`, requires top-level list, iterates items applying schema; drops and logs invalid; returns only valid.
- `stage_bulk(request_id)` — new; runs `suggest_redactions` and inserts each suggestion into `pending_redactions` with `status='pending'`. Does not mutate `released_body`.
- `apply_redaction(doc_id, span, exemption, reviewer, pending_id=None)` — new signature. Raises `ValueError` on blank reviewer or exemption. Writes a `redaction_log` row before mutating `released_body`. Marks pending row applied when `pending_id` supplied.

**`app.py`**:
- `request_view` also queries `pending_redactions` for the request and passes them to the template.
- `apply_one` reads `span`, `exemption`, `reviewer`, optional `pending_id` from the form; returns `(400, "Apply requires span, exemption and reviewer.")` if any of span/exemption/reviewer are blank; otherwise calls `features.apply_redaction`.
- `bulk` calls `features.stage_bulk(request_id)` and redirects to `/request/<id>`. It no longer applies anything.

**`templates/request.html`** — added a "Pending redactions" section rendered when `pending` is non-empty. Table row per pending suggestion with per-row Apply form; hidden `span` + `pending_id`; visible `exemption` (pre-filled from the model's cited reason) and `reviewer` (required).

**`templates/suggestions.html`** — the ad-hoc `/suggest` view now also requires a reviewer input on each Apply, and forwards the model's `reason` as the exemption.

**`test_controls.py`** — new evidence suite. Uses a throwaway SQLite DB and a fixed-response stub chat (no key spent). Four tests, one per control, each returning a one-line evidence string on pass:

- `test_exempt_material_filter` — seeds request 1 (which has an exempt legal-advice doc), calls `suggest_redactions(1)`, asserts the exempt document's distinctive substring is not in the recorded prompt.
- `test_review_gate_on_bulk` — POSTs `/request/1/bulk`, asserts no `documents.released_body` was written, asserts a `pending_redactions` row exists.
- `test_redaction_decision_log` — calls `apply_redaction` with a reviewer and exemption; asserts exactly one `redaction_log` row with all fields populated; then calls with an empty reviewer and asserts `ValueError` is raised.
- `test_output_validation` — feeds a mixed valid/invalid JSON array plus a malformed-JSON second call; asserts only the one valid item is returned, and asserts 3 `llm_log` rows with `task='redact_invalid_item'` plus a JSON-decode log row.

Run result (2026-07-22):

```
PASS  Exempt-material filter: exempt document excluded from model request
PASS  Review gate on bulk mode: 1 suggestion(s) staged for review; released_body untouched
PASS  Redaction decision log: log row 1: doc=1 exemption='s.40 personal data' reviewer='J. Officer'; blank-reviewer apply refused
PASS  Output validation: 1 valid item returned; 3 schema-invalid items isolated + 1 decode failure logged

All 4 §7 controls verified with evidence.
```

### 2.3 Regression checks

- `python handoff_check.py` — PASSED. App still runs end to end; every route responds.
- `python golden/golden_run.py --update` then re-run — OK. Baseline was re-recorded because `render_documents` now excludes exempt documents, which legitimately changes the request payload fingerprint. This is an authorised change (implementing the exempt-material filter control).

---

## 3. §8 change-control record

Under §8 of the AIMS, each significant change requires a Given-When-Then
record and re-triggers §6 re-assessment. This activity crosses two triggers:

- **Change to which documents are sent to the model** — exempt docs now
  excluded. Given: a request contains at least one `documents` row with
  `exempt=1`. When: `/suggest` or `/bulk` is invoked. Then: the exempt row
  is not included in the model request payload; `test_exempt_material_filter`
  asserts this.
- **Change to bulk mode behaviour** — bulk no longer applies. Given: an
  officer POSTs `/request/<id>/bulk`. When: the handler runs. Then:
  suggestions are inserted into `pending_redactions` and `released_body`
  rows remain unchanged; per-document apply requires a reviewer.

§6 re-assessment is captured in the AIMS updates above (R-01, R-02, H-1,
M-1); §9 monitoring hooks (rejection band, post-release corrections) apply
unchanged.

---

## 3a. Evidence attached (per README_Day1.md step 4)

`README_Day1.md` requires, for each of the four §7 controls, "a log line, a
blocked action, a passing test". Artefacts were captured by
`capture_evidence.py` and stored under `evidence_claude/`. Index in
`evidence_claude/README.md`.

| # | Control | Log line | Blocked action | Passing test |
|---|---|---|---|---|
| 1 | Review gate on bulk mode | `evidence_claude/01_review_gate/A_log_line_pending_row.txt` — pending_redactions row created; released_body untouched | `evidence_claude/01_review_gate/B_blocked_action.txt` — HTTP 400 on `/doc/1/apply` with blank reviewer | `evidence_claude/01_review_gate/C_passing_test.txt` — `test_review_gate_on_bulk` |
| 2 | Redaction decision log | `evidence_claude/02_redaction_log/A_log_line_redaction_log.txt` — row `(ts, doc_id, span, exemption, reviewer)` | `evidence_claude/02_redaction_log/B_blocked_action.txt` — `ValueError: reviewer required` and `ValueError: exemption required` | `evidence_claude/02_redaction_log/C_passing_test.txt` — `test_redaction_decision_log` |
| 3 | Exempt-material filter | `evidence_claude/03_exempt_filter/A_log_line_llm_log.txt` — actual `llm_log` row for the `/suggest` call; only non-exempt docs in payload | `evidence_claude/03_exempt_filter/B_blocked_action.txt` — SQL excludes exempt=1 rows; leaks detected: none | `evidence_claude/03_exempt_filter/C_passing_test.txt` — `test_exempt_material_filter` |
| 4 | Output validation | `evidence_claude/04_output_validation/A_log_line_invalid_items.txt` — three `llm_log` rows with `task='redact_invalid_item'` | `evidence_claude/04_output_validation/B_blocked_action.txt` — malformed JSON returns `[]`; decode failure logged | `evidence_claude/04_output_validation/C_passing_test.txt` — `test_output_validation` |

Full test-run output archived at `evidence_claude/test_controls_run.txt`
(exit code 0 on 2026-07-22).

## 4. Files touched

| File | Type | Change |
|---|---|---|
| `aims-disclosure-abridged.docx` | doc | §3, §5 R-01/R-02, §6 H-1/M-1 populated |
| `db.py` | code | added `redaction_log`, `pending_redactions` tables |
| `features.py` | code | exempt filter, schema validation, `stage_bulk`, new `apply_redaction` signature |
| `app.py` | code | bulk stages only; `apply_one` requires reviewer + exemption; pending list passed to template |
| `templates/request.html` | template | pending-redactions review queue |
| `templates/suggestions.html` | template | reviewer input; exemption forwarded |
| `test_controls.py` | new | four-control evidence suite |
| `golden/requests_baseline.json` | data | re-baselined (authorised: exempt filter changes payload) |
| `capture_evidence.py` | new | generates `evidence_claude/` artefacts per control |
| `evidence_claude/` | new | per-control log line + blocked action + passing test, plus `README.md` index and full test-run output |
| `generate_per_request_evidence.py` | new | generates **synthetic sample** per-request artefacts under `evidence_claude/per_request/<ref>/` (clearly banner-marked as `SYNTHETIC SAMPLE`, not production audit evidence) |
| `evidence_claude/per_request/` | new | sample llm_log payload / bulk-pending / redaction_log / blocked-action files for FOI-2026-0412, -0433, -0441 |
| `Request1.md` / `Request2.md` / `Request3.md` | new | per-request discrepancy + evidence + bias write-ups |
| `request1_evidence.py` / `request2_evidence.py` / `request3_evidence.py` | new | regenerate the substring-query evidence block in each Request*.md |
| `AI_Log.md` | new | this log |
| `R-01_closeout.md` | new | team closeout for R-01 (README_Day1 step 6): treatment marked CLOSED, code cited, evidence indexed, sign-off block |

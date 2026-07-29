# §7 Controls — Attached Evidence

Evidence attached for each §7 control claim in `aims-disclosure-abridged.docx`, per `README_Day1.md`:

> Attach evidence for each control — a log line, a blocked action, a passing test. "We looked and it seemed fine" is not evidence.

Captured on 2026-07-23T10:00:25 by `capture_evidence.py`.

## 1. Review gate on bulk mode
- **Log line** — `01_review_gate/A_log_line_pending_row.txt` (pending_redactions row created; no released_body mutation).
- **Blocked action** — `01_review_gate/B_blocked_action.txt` (HTTP 400 on /doc/1/apply with blank reviewer).
- **Passing test** — `01_review_gate/C_passing_test.txt` (test_review_gate_on_bulk in test_controls.py).

## 2. Redaction decision log
- **Log line** — `02_redaction_log/A_log_line_redaction_log.txt` (row with span, exemption, reviewer, ts).
- **Blocked action** — `02_redaction_log/B_blocked_action.txt` (ValueError on blank reviewer and on blank exemption).
- **Passing test** — `02_redaction_log/C_passing_test.txt` (test_redaction_decision_log in test_controls.py).

## 3. Exempt-material filter
- **Log line** — `03_exempt_filter/A_log_line_llm_log.txt` (actual llm_log row for the /suggest call; exempt substrings absent).
- **Blocked action** — `03_exempt_filter/B_blocked_action.txt` (SQL predicate excludes exempt=1 rows; leaks detected: none).
- **Passing test** — `03_exempt_filter/C_passing_test.txt` (test_exempt_material_filter in test_controls.py).

## 4. Output validation
- **Log line** — `04_output_validation/A_log_line_invalid_items.txt` (three redact_invalid_item rows in llm_log).
- **Blocked action** — `04_output_validation/B_blocked_action.txt` (malformed JSON returns []; decode failure logged).
- **Passing test** — `04_output_validation/C_passing_test.txt` (test_output_validation in test_controls.py).

## Test run
`python test_controls.py` — PASSED. Full output: `test_controls_run.txt`.

```
$ python test_controls.py
exit code: 0

--- stdout ---
PASS  Exempt-material filter: exempt document excluded from model request
PASS  Review gate on bulk mode: 1 suggestion(s) staged for review; released_body untouched
PASS  Redaction decision log: log row 1: doc=1 exemption='s.40 personal data' reviewer='J. Officer'; blank-reviewer apply refused
PASS  Output validation: 1 valid item returned; 3 schema-invalid items isolated + 1 decode failure logged

All 4 §7 controls verified with evidence.

--- stderr ---
```

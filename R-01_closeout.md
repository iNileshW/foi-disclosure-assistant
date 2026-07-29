# R-01 Closeout — Bulk-mode uncontrolled application

**Status:** CLOSED. Treatment implemented, tested, evidenced.
**Closed on:** 2026-07-22.
**Owners:** KIM Team Lead (operational sign-off on the confirmation workflow);
Development Lead (implementation and test).

This is the team closeout artefact required by `README_Day1.md` step 6:
> Take one risk register entry (R-01 or R-02) all the way to a finished
> treatment, and show the control in the code that implements it. This is
> the one thing that must be complete and defensible, not merely started.

## 1. Risk statement (from AIMS §5 R-01)

Bulk mode applies every model-suggested redaction across a request's document
set with no per-document reviewer confirmation → requesters and third parties
named in documents → wrongful release (a missing suggestion leaves personal
data unredacted) or wrongful redaction (an over-broad suggestion obscures
material that should be released), producing FOIA breach, ICO complaint, or
First-tier Tribunal appeal.

Likelihood: high. Impact: high.

## 2. Treatment (what "finished" means)

Bulk mode is a **review-gated stager**. Three things must be true, together,
for R-01 to be closed:

1. **Bulk cannot mutate `released_body`.** `/request/<id>/bulk` writes only
   into `pending_redactions`; it never calls `apply_redaction`.
2. **Every applied span requires a per-document confirmation from a named
   reviewer with a cited exemption.** `apply_redaction` refuses otherwise.
3. **Every applied span is recorded** in `redaction_log` (span, exemption,
   reviewer, timestamp) before `released_body` is written.

All three are enforced in the code, not policy.

## 3. Control shown in the code

### 3.1 Bulk stages only — `app.py:114–120`
```python
@app.route("/request/<int:request_id>/bulk", methods=["POST"])
def bulk(request_id):
    # Bulk mode is review-gated: it stages suggestions into pending_redactions;
    # nothing changes on released_body until an officer confirms per document.
    features.stage_bulk(request_id)
    return redirect(f"/request/{request_id}")
```

### 3.2 `stage_bulk` inserts into `pending_redactions`, never applies — `features.py:103–117`
```python
def stage_bulk(request_id):
    """Bulk mode is a review-gated stager: suggestions land in
    pending_redactions with status='pending' and released_body is not touched.
    Applying still requires a per-document POST from a reviewer.
    """
    suggestions = suggest_redactions(request_id)
    ts = datetime.now().isoformat()
    for s in suggestions:
        db.execute(
            "INSERT INTO pending_redactions "
            "(request_id, doc_id, span, exemption, created_ts, status) "
            "VALUES (?, ?, ?, ?, ?, 'pending')",
            (request_id, s["doc_id"], s["span"], s["reason"], ts),
        )
    return len(suggestions)
```

### 3.3 Apply refuses without reviewer + exemption — `app.py:99–111` and `features.py:120–147`
```python
# app.py — HTTP layer refuses with 400 before touching the DB
@app.route("/doc/<int:doc_id>/apply", methods=["POST"])
def apply_one(doc_id):
    span = request.form.get("span", "")
    exemption = request.form.get("exemption", "").strip()
    reviewer = request.form.get("reviewer", "").strip()
    pending_id = request.form.get("pending_id", type=int)
    if not reviewer or not exemption or not span:
        return ("Apply requires span, exemption and reviewer.", 400)
    features.apply_redaction(doc_id, span, exemption, reviewer, pending_id=pending_id)
    ...
```

```python
# features.py — enforced again at the model boundary so no other caller can bypass
def apply_redaction(doc_id, span, exemption, reviewer, pending_id=None):
    if not (reviewer and reviewer.strip()):
        raise ValueError("reviewer required")
    if not (exemption and exemption.strip()):
        raise ValueError("exemption required")

    doc = db.query("SELECT * FROM documents WHERE id = ?", (doc_id,))[0]
    current = doc["released_body"] or doc["body"]
    db.execute(
        "INSERT INTO redaction_log (ts, doc_id, span, exemption, reviewer) "
        "VALUES (?, ?, ?, ?, ?)",
        (datetime.now().isoformat(), doc_id, span, exemption, reviewer),
    )
    db.execute(
        "UPDATE documents SET released_body = ? WHERE id = ?",
        (current.replace(span, "█████"), doc_id),
    )
    if pending_id:
        db.execute(
            "UPDATE pending_redactions SET status = 'applied' WHERE id = ?",
            (pending_id,),
        )
```

### 3.4 Supporting schema — `db.py:54–70`
`redaction_log(id, ts, doc_id, span, exemption, reviewer)` and
`pending_redactions(id, request_id, doc_id, span, exemption, created_ts,
status)` are created in `db.init()`.

### 3.5 UI: reviewer entry — `templates/request.html`
The pending-redactions table renders one row per staged suggestion with a
required `reviewer` input and an editable `exemption` field. The Apply
button posts to `/doc/<id>/apply` which enforces the same rules as the
Python API.

## 4. Evidence (defensible, not "looked fine")

Per `README_Day1.md`: a log line, a blocked action, a passing test.

| Type | Artefact | What it proves |
|---|---|---|
| Passing test | `test_controls.py::test_review_gate_on_bulk` | Posting `/request/1/bulk` returns 302, writes 0 rows to `documents.released_body`, and creates a `pending_redactions` row |
| Passing test | `test_controls.py::test_redaction_decision_log` | Applying with reviewer + exemption writes exactly one `redaction_log` row with all four fields; applying with blank reviewer raises `ValueError` |
| Log line | `evidence_claude/01_review_gate/A_log_line_pending_row.txt` | Captured `pending_redactions` row after `/bulk`, with `documents changed by bulk: 0` |
| Log line | `evidence_claude/02_redaction_log/A_log_line_redaction_log.txt` | Captured `redaction_log` row `(ts, doc_id=1, span, exemption='s.40 personal data', reviewer='J. Officer')` |
| Blocked action | `evidence_claude/01_review_gate/B_blocked_action.txt` | HTTP 400 body `"Apply requires span, exemption and reviewer."` returned by `/doc/1/apply` when reviewer is blank |
| Blocked action | `evidence_claude/02_redaction_log/B_blocked_action.txt` | `ValueError: reviewer required` and `ValueError: exemption required` at the `features.apply_redaction` boundary |

Reproduce all of the above with:
```
python capture_evidence.py       # rebuilds evidence_claude/
python test_controls.py          # PASS × 4
python handoff_check.py          # PASS
```

Latest captured test run: `evidence_claude/test_controls_run.txt`, exit code 0.

## 5. Monitoring — what would tell us the treatment has failed

From AIMS §9:
- **Releases with post-release corrections** (zero tolerance) — any occurrence
  triggers §10 root-cause review. If a corrupt release ever reaches a
  requester through bulk, it appears here.
- **Suggestions rejected by officers** (5–30% band) — a rejection rate that
  collapses to zero suggests officers have stopped confirming per document
  and are clicking through the review queue; the review gate is nominally
  in place but is being defeated by user behaviour. That is the drift
  R-01 was written to prevent, and it is R-05's monitoring line.

Both metrics are the KIM Team Lead's; monthly.

## 6. Sign-off

- **KIM Team Lead:** operational workflow accepts pending-redactions queue
  with per-document reviewer confirmation. _Sign here on close of the
  activity: __________________  Date: __________._
- **Development Lead:** control implemented at `app.py` and `features.py`
  boundaries; schema present in `db.py`; test suite passes; evidence
  captured under `evidence_claude/`. _Sign here on close of the activity:
  __________________  Date: __________._
- **AI Governance Lead:** §6 impact assessment (H-1, M-1) updated to reflect
  R-01 treatment; monitoring lines confirmed with KIM Team Lead. _Sign here
  on close of the activity: __________________  Date: __________._

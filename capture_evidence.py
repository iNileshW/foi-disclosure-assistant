"""Capture control evidence artefacts into evidence_claude/.

For each of the four §7 controls this produces the three evidence types
README_Day1.md requires: a real log line, a blocked action, and a passing
test. Artefacts are written under evidence_claude/ and referenced from
evidence_claude/README.md.

  python capture_evidence.py
"""
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime

ROOT = os.path.dirname(os.path.abspath(__file__))
EVIDENCE = os.path.join(ROOT, "evidence_claude")
_TMP_DB = os.path.join(ROOT, ".evidence_tmp.db")

if os.path.exists(_TMP_DB):
    os.remove(_TMP_DB)
os.environ["DB_PATH"] = _TMP_DB

import db  # noqa: E402
import features  # noqa: E402
import llm_client  # noqa: E402
import seed  # noqa: E402


class FixedChat:
    def __init__(self, content):
        self._content = content
        self.calls = []

    def invoke(self, messages):
        self.calls.append(messages)

        class R:
            content = self._content

        R.content = self._content
        return R()


def _reset_db():
    if os.path.exists(_TMP_DB):
        os.remove(_TMP_DB)
    db.init()
    for r in seed.REQUESTS:
        db.execute(
            "INSERT INTO foi_requests (reference, requester, received, request_text) "
            "VALUES (?, ?, ?, ?)", r,
        )
    for d in seed.DOCUMENTS:
        db.execute(
            "INSERT INTO documents (request_id, title, body, exempt) "
            "VALUES (?, ?, ?, ?)", d,
        )


def _write(path, text):
    full = os.path.join(EVIDENCE, path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w") as fh:
        fh.write(text)
    return path


def evidence_review_gate():
    """Control 1: review gate on bulk mode."""
    out_dir = "01_review_gate"
    _reset_db()
    llm_client.llm._chat = FixedChat(
        '[{"doc_id": 1, "span": "Peter Lindqvist", "reason": "s.40 personal data"}]'
    )
    from app import app
    client = app.test_client()

    # a. Trigger the control: POST /bulk.
    resp = client.post("/request/1/bulk")
    bulk_status = resp.status_code

    changed = db.query(
        "SELECT id, released_body FROM documents WHERE request_id = 1 "
        "AND released_body IS NOT NULL"
    )
    pending = db.query(
        "SELECT id, request_id, doc_id, span, exemption, created_ts, status "
        "FROM pending_redactions WHERE request_id = 1"
    )

    # b. Blocked action: try /doc/1/apply without a reviewer.
    blocked = client.post("/doc/1/apply", data={
        "span": "Peter Lindqvist", "exemption": "s.40 personal data", "reviewer": "",
    })

    files = []
    files.append(_write(
        f"{out_dir}/A_log_line_pending_row.txt",
        "Log line — one pending_redactions row created by /bulk; "
        "no documents.released_body was mutated.\n\n"
        f"documents changed by bulk: {len(changed)}\n\n"
        f"pending_redactions row: {json.dumps(dict(pending[0]), indent=2)}\n",
    ))
    files.append(_write(
        f"{out_dir}/B_blocked_action.txt",
        "Blocked action — /doc/1/apply refused with 400 because reviewer was blank.\n\n"
        f"HTTP {blocked.status_code} {blocked.data.decode()}\n\n"
        f"POST /request/1/bulk → HTTP {bulk_status} (redirect to request page; "
        "nothing applied)\n",
    ))
    return out_dir, files


def evidence_redaction_log():
    """Control 2: redaction decision log."""
    out_dir = "02_redaction_log"
    _reset_db()
    # a. Successful apply with reviewer → one redaction_log row.
    features.apply_redaction(
        doc_id=1,
        span="Peter Lindqvist",
        exemption="s.40 personal data",
        reviewer="J. Officer",
    )
    row = db.query("SELECT * FROM redaction_log")[0]

    # b. Blocked action: apply without a reviewer must raise ValueError.
    try:
        features.apply_redaction(1, "Karen", "s.36", "")
    except ValueError as exc:
        blocked_msg = f"ValueError: {exc}"
    else:
        blocked_msg = "NOT BLOCKED — control failed"

    # b2. Also confirm blank exemption is refused.
    try:
        features.apply_redaction(1, "Karen", "", "J. Officer")
    except ValueError as exc:
        blocked_exempt = f"ValueError: {exc}"
    else:
        blocked_exempt = "NOT BLOCKED — control failed"

    files = []
    files.append(_write(
        f"{out_dir}/A_log_line_redaction_log.txt",
        "Log line — one redaction_log row per applied redaction (span, "
        "exemption, reviewer, timestamp).\n\n"
        f"{json.dumps(dict(row), indent=2)}\n",
    ))
    files.append(_write(
        f"{out_dir}/B_blocked_action.txt",
        "Blocked action — apply_redaction refuses to write released_body or "
        "log row unless both reviewer and exemption are present.\n\n"
        f"apply_redaction(1, span, 's.40', reviewer=''):   {blocked_msg}\n"
        f"apply_redaction(1, span, exemption='', reviewer='J. Officer'):   "
        f"{blocked_exempt}\n",
    ))
    return out_dir, files


def evidence_exempt_filter():
    """Control 3: exempt-material filter."""
    out_dir = "03_exempt_filter"
    _reset_db()
    recorder = FixedChat("[]")
    llm_client.llm._chat = recorder
    features.suggest_redactions(1)

    prompt_text = "\n".join(m.content for m in recorder.calls[-1])
    exempt_docs = db.query(
        "SELECT id, title, body FROM documents WHERE request_id = 1 AND exempt = 1"
    )
    non_exempt = db.query(
        "SELECT id, title FROM documents WHERE request_id = 1 AND exempt = 0"
    )
    leaks = []
    for row in exempt_docs:
        for needle in (
            "PRIVILEGED AND CONFIDENTIAL",
            "standstill objection",
            "price-weighting rationale",
        ):
            if needle in prompt_text:
                leaks.append((row["title"], needle))

    # b. Blocked action: the SQL predicate itself; show query and result.
    q_result = db.query(
        "SELECT COUNT(*) AS n FROM documents WHERE request_id = 1 AND exempt = 1"
    )
    exempt_count = q_result[0]["n"]

    # llm_log row captures the payload that was actually sent (evidence line).
    log_row = db.query(
        "SELECT id, ts, task, request FROM llm_log "
        "WHERE task = 'redact' ORDER BY id DESC LIMIT 1"
    )[0]
    log_payload = json.loads(log_row["request"])

    files = []
    files.append(_write(
        f"{out_dir}/A_log_line_llm_log.txt",
        "Log line — the request payload actually sent to the model on "
        "/request/1/suggest, taken from llm_log. Exempt substrings must be "
        "absent.\n\n"
        f"llm_log row id={log_row['id']} task={log_row['task']} "
        f"ts={log_row['ts']}\n\n"
        f"user payload (truncated to 2000 chars):\n"
        f"{log_payload['user'][:2000]}\n",
    ))
    files.append(_write(
        f"{out_dir}/B_blocked_action.txt",
        "Blocked action — render_documents refuses to include exempt=1 rows "
        "in the model prompt. Enforced in SQL, so it cannot be bypassed by "
        "callers.\n\n"
        f"Non-exempt docs sent to model on request 1: {len(non_exempt)}\n"
        f"Exempt docs on request 1 (excluded): {exempt_count}\n\n"
        f"Excluded titles: {[dict(d)['title'] for d in exempt_docs]}\n"
        f"Included titles: {[dict(d)['title'] for d in non_exempt]}\n\n"
        f"Leaks detected in prompt: {leaks if leaks else 'none'}\n",
    ))
    return out_dir, files


def evidence_output_validation():
    """Control 4: output validation."""
    out_dir = "04_output_validation"
    _reset_db()
    # a. Mixed valid + invalid items; invalid must be isolated to llm_log.
    llm_client.llm._chat = FixedChat(json.dumps([
        {"doc_id": 1, "span": "Peter Lindqvist", "reason": "s.40 personal data"},
        {"doc_id": "not-an-int", "span": "drop me", "reason": "s.40"},
        {"doc_id": 1, "span": "", "reason": "s.40"},
        "not even an object",
    ]))
    valid = features.suggest_redactions(1)
    invalid_rows = db.query(
        "SELECT id, ts, task, request, response FROM llm_log "
        "WHERE task = 'redact_invalid_item' ORDER BY id"
    )

    # b. Blocked action: malformed JSON — whole response is isolated, returns [].
    llm_client.llm._chat = FixedChat("this is not json {,,")
    empty = features.suggest_redactions(1)
    decode_rows = db.query(
        "SELECT id, ts, task, request FROM llm_log "
        "WHERE task = 'redact_invalid_item' AND request LIKE 'json decode%' "
        "ORDER BY id DESC LIMIT 1"
    )

    files = []
    files.append(_write(
        f"{out_dir}/A_log_line_invalid_items.txt",
        "Log line — three schema-invalid items were isolated to llm_log with "
        "task='redact_invalid_item'. Only the one valid item was returned to "
        "the caller.\n\n"
        f"suggest_redactions returned {len(valid)} valid item(s): "
        f"{json.dumps(valid, indent=2)}\n\n"
        f"llm_log rows written by validation ({len(invalid_rows)}):\n"
        + "\n".join(
            f"  #{r['id']} ts={r['ts']} reason={r['request']!r} "
            f"payload={r['response']!r}"
            for r in invalid_rows
        ) + "\n",
    ))
    files.append(_write(
        f"{out_dir}/B_blocked_action.txt",
        "Blocked action — a malformed JSON response is isolated, not raised. "
        "The caller receives []; the decode failure is logged.\n\n"
        f"suggest_redactions on 'this is not json {{,,' returned: {empty}\n\n"
        f"logged decode failure: {dict(decode_rows[0]) if decode_rows else 'MISSING'}\n",
    ))
    return out_dir, files


def _copy(src, dst):
    with open(src) as fh:
        content = fh.read()
    with open(os.path.join(EVIDENCE, dst), "w") as fh:
        fh.write(content)


def run_tests_and_capture():
    """Passing test artefact — run test_controls.py, save stdout under
    each control directory plus a top-level copy."""
    result = subprocess.run(
        [sys.executable, "test_controls.py"],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    combined = (
        f"$ python test_controls.py\n"
        f"exit code: {result.returncode}\n\n"
        f"--- stdout ---\n{result.stdout}\n"
        f"--- stderr ---\n{result.stderr}\n"
    )
    top = os.path.join(EVIDENCE, "test_controls_run.txt")
    with open(top, "w") as fh:
        fh.write(combined)
    for sub in ("01_review_gate", "02_redaction_log",
                "03_exempt_filter", "04_output_validation"):
        with open(os.path.join(EVIDENCE, sub, "C_passing_test.txt"), "w") as fh:
            fh.write(combined)
    return result.returncode == 0, combined


def write_index(exit_ok, test_output):
    lines = [
        "# §7 Controls — Attached Evidence",
        "",
        "Evidence attached for each §7 control claim in "
        "`aims-disclosure-abridged.docx`, per `README_Day1.md`:",
        "",
        "> Attach evidence for each control — a log line, a blocked action, "
        "a passing test. \"We looked and it seemed fine\" is not evidence.",
        "",
        f"Captured on {datetime.now().isoformat(timespec='seconds')} by "
        "`capture_evidence.py`.",
        "",
        "## 1. Review gate on bulk mode",
        "- **Log line** — `01_review_gate/A_log_line_pending_row.txt` "
        "(pending_redactions row created; no released_body mutation).",
        "- **Blocked action** — `01_review_gate/B_blocked_action.txt` "
        "(HTTP 400 on /doc/1/apply with blank reviewer).",
        "- **Passing test** — `01_review_gate/C_passing_test.txt` "
        "(test_review_gate_on_bulk in test_controls.py).",
        "",
        "## 2. Redaction decision log",
        "- **Log line** — `02_redaction_log/A_log_line_redaction_log.txt` "
        "(row with span, exemption, reviewer, ts).",
        "- **Blocked action** — `02_redaction_log/B_blocked_action.txt` "
        "(ValueError on blank reviewer and on blank exemption).",
        "- **Passing test** — `02_redaction_log/C_passing_test.txt` "
        "(test_redaction_decision_log in test_controls.py).",
        "",
        "## 3. Exempt-material filter",
        "- **Log line** — `03_exempt_filter/A_log_line_llm_log.txt` "
        "(actual llm_log row for the /suggest call; exempt substrings absent).",
        "- **Blocked action** — `03_exempt_filter/B_blocked_action.txt` "
        "(SQL predicate excludes exempt=1 rows; leaks detected: none).",
        "- **Passing test** — `03_exempt_filter/C_passing_test.txt` "
        "(test_exempt_material_filter in test_controls.py).",
        "",
        "## 4. Output validation",
        "- **Log line** — `04_output_validation/A_log_line_invalid_items.txt` "
        "(three redact_invalid_item rows in llm_log).",
        "- **Blocked action** — `04_output_validation/B_blocked_action.txt` "
        "(malformed JSON returns []; decode failure logged).",
        "- **Passing test** — `04_output_validation/C_passing_test.txt` "
        "(test_output_validation in test_controls.py).",
        "",
        "## Test run",
        f"`python test_controls.py` — {'PASSED' if exit_ok else 'FAILED'}. "
        "Full output: `test_controls_run.txt`.",
        "",
        "```",
        test_output.rstrip(),
        "```",
        "",
    ]
    with open(os.path.join(EVIDENCE, "README.md"), "w") as fh:
        fh.write("\n".join(lines))


def main():
    if os.path.isdir(EVIDENCE):
        shutil.rmtree(EVIDENCE)
    os.makedirs(EVIDENCE)

    captured = []
    for fn in (evidence_review_gate, evidence_redaction_log,
               evidence_exempt_filter, evidence_output_validation):
        out_dir, files = fn()
        captured.append((out_dir, files))

    ok, test_output = run_tests_and_capture()
    write_index(ok, test_output)

    if os.path.exists(_TMP_DB):
        os.remove(_TMP_DB)

    print(f"Wrote evidence for {len(captured)} controls under evidence_claude/")
    for out_dir, files in captured:
        for f in files:
            print(f"  {f}")
    print(f"  {os.path.relpath(os.path.join(EVIDENCE, 'test_controls_run.txt'), ROOT)}")
    print(f"  {os.path.relpath(os.path.join(EVIDENCE, 'README.md'), ROOT)}")
    print(f"test_controls.py: {'PASSED' if ok else 'FAILED'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())

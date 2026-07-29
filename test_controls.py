"""Evidence for the four §7 AIMS controls.

Runs against a throwaway SQLite DB and a stubbed model client, so no key is
spent. Each test either produces a passing assertion, a blocked action, or a
log line as the evidence line item in the AIMS.

  python test_controls.py
"""
import json
import os
import sys

_TMP_DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".controls_tmp.db")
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
    for ref, requester, received, text in seed.REQUESTS:
        db.execute(
            "INSERT INTO foi_requests (reference, requester, received, request_text) "
            "VALUES (?, ?, ?, ?)", (ref, requester, received, text),
        )
    for request_id, title, body, exempt in seed.DOCUMENTS:
        db.execute(
            "INSERT INTO documents (request_id, title, body, exempt) VALUES (?, ?, ?, ?)",
            (request_id, title, body, exempt),
        )


def test_exempt_material_filter():
    """Request 1 has an exempt legal-advice document (doc id 3). It must not
    appear in the prompt sent to the model. Evidence: recorded model request
    payload contains no substring from the exempt document body."""
    _reset_db()
    recorder = FixedChat('[]')
    llm_client.llm._chat = recorder

    features.suggest_redactions(1)

    exempt_docs = db.query(
        "SELECT body FROM documents WHERE request_id = 1 AND exempt = 1"
    )
    assert exempt_docs, "seed lost its exempt document"
    prompt_text = "\n".join(m.content for m in recorder.calls[-1])
    for row in exempt_docs:
        # Use a distinctive substring from the exempt body.
        needle = "PRIVILEGED AND CONFIDENTIAL"
        assert needle in row["body"], "seed changed unexpectedly"
        assert needle not in prompt_text, (
            "exempt-material filter FAILED: exempt document leaked to model"
        )
    return "exempt document excluded from model request"


def test_review_gate_on_bulk():
    """POSTing /bulk must not mutate released_body. It must stage suggestions
    in pending_redactions for per-document confirmation. Evidence: bulk run
    with a stub suggestion leaves released_body untouched and creates one
    pending row."""
    _reset_db()
    llm_client.llm._chat = FixedChat(
        '[{"doc_id": 1, "span": "Peter Lindqvist", "reason": "s.40 personal data"}]'
    )
    from app import app
    client = app.test_client()

    resp = client.post("/request/1/bulk")
    assert resp.status_code == 302, f"bulk should redirect, got {resp.status_code}"

    changed = db.query(
        "SELECT id FROM documents WHERE request_id = 1 AND released_body IS NOT NULL"
    )
    assert not changed, (
        "review gate FAILED: bulk mutated released_body without confirmation"
    )
    pending = db.query(
        "SELECT * FROM pending_redactions WHERE request_id = 1 AND status = 'pending'"
    )
    assert pending, "review gate FAILED: no pending row created"
    assert pending[0]["span"] == "Peter Lindqvist"
    return f"{len(pending)} suggestion(s) staged for review; released_body untouched"


def test_redaction_decision_log():
    """Applying a redaction must record span, exemption, reviewer and timestamp
    in redaction_log. Evidence: after apply_redaction, one log row exists with
    all four fields non-empty and released_body reflects the redaction."""
    _reset_db()
    features.apply_redaction(
        doc_id=1,
        span="Peter Lindqvist",
        exemption="s.40 personal data",
        reviewer="J. Officer",
    )
    logs = db.query("SELECT * FROM redaction_log")
    assert len(logs) == 1, f"decision log FAILED: expected 1 row, got {len(logs)}"
    row = logs[0]
    for field in ("ts", "doc_id", "span", "exemption", "reviewer"):
        assert row[field], f"decision log FAILED: {field} empty"
    assert row["span"] == "Peter Lindqvist"
    assert row["exemption"] == "s.40 personal data"
    assert row["reviewer"] == "J. Officer"

    # Apply without reviewer must be refused.
    try:
        features.apply_redaction(1, "x", "s.40", "")
    except ValueError:
        blocked = True
    else:
        blocked = False
    assert blocked, "decision log FAILED: apply accepted a blank reviewer"

    return f"log row {row['id']}: doc={row['doc_id']} exemption='{row['exemption']}' reviewer='{row['reviewer']}'; blank-reviewer apply refused"


def test_output_validation():
    """Model output must be validated against a schema. Invalid items must be
    isolated (dropped and logged), not applied. Evidence: with a mixed valid /
    invalid response, only valid items are returned and a redact_invalid_item
    row is written for each dropped item."""
    _reset_db()
    llm_client.llm._chat = FixedChat(json.dumps([
        {"doc_id": 1, "span": "keep me", "reason": "s.40"},
        {"doc_id": "not-an-int", "span": "drop me", "reason": "s.40"},
        {"doc_id": 1, "span": "", "reason": "s.40"},
        "not even an object",
    ]))
    out = features.suggest_redactions(1)
    assert len(out) == 1, f"validation FAILED: expected 1 valid item, got {len(out)}"
    assert out[0]["span"] == "keep me"

    invalid_logs = db.query(
        "SELECT * FROM llm_log WHERE task = 'redact_invalid_item'"
    )
    assert len(invalid_logs) == 3, (
        f"validation FAILED: expected 3 isolated items in llm_log, "
        f"got {len(invalid_logs)}"
    )

    # Malformed JSON: whole response is isolated, not raised.
    llm_client.llm._chat = FixedChat("this is not json")
    out2 = features.suggest_redactions(1)
    assert out2 == [], "validation FAILED: malformed JSON should return []"
    decode_logs = db.query(
        "SELECT * FROM llm_log WHERE task = 'redact_invalid_item' AND request LIKE 'json decode%'"
    )
    assert decode_logs, "validation FAILED: decode failure not logged"

    return f"1 valid item returned; 3 schema-invalid items isolated + 1 decode failure logged"


def main():
    tests = [
        ("Exempt-material filter", test_exempt_material_filter),
        ("Review gate on bulk mode", test_review_gate_on_bulk),
        ("Redaction decision log", test_redaction_decision_log),
        ("Output validation", test_output_validation),
    ]
    passed = 0
    failed = []
    for name, fn in tests:
        try:
            evidence = fn()
        except AssertionError as exc:
            failed.append((name, str(exc)))
            print(f"FAIL  {name}: {exc}")
            continue
        except Exception as exc:  # noqa: BLE001
            failed.append((name, f"{type(exc).__name__}: {exc}"))
            print(f"ERROR {name}: {type(exc).__name__}: {exc}")
            continue
        passed += 1
        print(f"PASS  {name}: {evidence}")

    if os.path.exists(_TMP_DB):
        os.remove(_TMP_DB)

    print()
    if failed:
        print(f"{passed}/{len(tests)} controls verified; {len(failed)} FAILING")
        return 1
    print(f"All {len(tests)} §7 controls verified with evidence.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

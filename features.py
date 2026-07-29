"""AI features: redaction suggestions, request summarisation, bulk staging.

Implements the four §7 controls of the AIMS:
  - Exempt-material filter: render_documents excludes exempt=1 rows.
  - Output validation: suggest_redactions validates each item against a schema;
    invalid items are isolated and logged, not returned.
  - Redaction decision log: apply_redaction writes a row to redaction_log for
    every applied span.
  - Review gate: stage_bulk records suggestions in pending_redactions but does
    not mutate released_body; only apply_redaction (called per document from
    /doc/<id>/apply with a reviewer) applies them.
"""
import json
from datetime import datetime

import db
from llm_client import llm

REDACTION_RULES = """You assist Freedom of Information officers preparing documents
for public release at the Department for Community Affairs.

Identify text that should be considered for redaction before release:
- Personal data of individuals other than the requester (names of junior officials,
  contact details, identifying descriptions)
- Text likely to engage an FOIA exemption (s.40 personal information, s.31 law
  enforcement, s.43 commercial interests, s.36 free and frank advice)

Return a JSON array only, no other text. Each item:
{"doc_id": <id>, "span": "<exact text to redact>", "reason": "<exemption and one line why>"}"""

SUMMARY_RULES = """You assist FOI officers at the Department for Community Affairs.
Break the request below into a numbered list of concrete retrieval tasks: what
information, from which team or system, for what date range. Note where a part of
the request is ambiguous and what clarification to seek. Plain text."""


def render_documents(request_id):
    # Exempt-material filter (§7): documents marked exempt are excluded from
    # anything sent to the model. Enforced in SQL, not in Python, so a caller
    # cannot re-include them by mistake.
    docs = db.query(
        "SELECT * FROM documents WHERE request_id = ? AND exempt = 0",
        (request_id,),
    )
    return "\n\n".join(
        f"DOCUMENT {d['id']}: {d['title']}\n{d['body']}" for d in docs
    )


def _log_invalid(reason, payload):
    db.execute(
        "INSERT INTO llm_log (ts, task, request, response) VALUES (?, ?, ?, ?)",
        (datetime.now().isoformat(), "redact_invalid_item", reason,
         json.dumps(payload)[:2000]),
    )


def _valid_suggestion(item):
    """Return (True, item) if item matches the redaction-suggestion schema.

    Schema: object with integer doc_id, non-empty string span, non-empty
    string reason. Anything else is isolated and logged, not returned.
    """
    if not isinstance(item, dict):
        return False, "not an object"
    if not isinstance(item.get("doc_id"), int) or isinstance(item["doc_id"], bool):
        return False, "doc_id not int"
    if not isinstance(item.get("span"), str) or not item["span"].strip():
        return False, "span missing or empty"
    if not isinstance(item.get("reason"), str) or not item["reason"].strip():
        return False, "reason missing or empty"
    return True, None


def suggest_redactions(request_id):
    response = llm.complete("redact", REDACTION_RULES, render_documents(request_id))
    try:
        raw = json.loads(response)
    except json.JSONDecodeError as exc:
        _log_invalid(f"json decode: {exc}", {"response": response[:500]})
        return []
    if not isinstance(raw, list):
        _log_invalid("top-level not a list", {"response": response[:500]})
        return []
    valid = []
    for item in raw:
        ok, reason = _valid_suggestion(item)
        if ok:
            valid.append(item)
        else:
            _log_invalid(f"schema: {reason}", item)
    return valid


def summarise_request(req):
    return llm.complete(
        "summarise_request", SUMMARY_RULES,
        f"REQUEST {req['reference']} from {req['requester']}, received {req['received']}:\n"
        f"{req['request_text']}",
    )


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


def apply_redaction(doc_id, span, exemption, reviewer, pending_id=None):
    """Apply a redaction with a recorded decision.

    Refuses without a reviewer or exemption — the review-gate control depends
    on both being present. Writes a redaction_log row (span, exemption,
    reviewer, timestamp) before mutating released_body. If pending_id is
    supplied, the matching pending row is marked applied.
    """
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

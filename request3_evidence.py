"""Regenerate the evidence block for Request3.md.

Reads directly from disclosure.db (or DB_PATH if set).

  python request3_evidence.py
"""
import re

import db


def _hit(needle, hay):
    return "PRESENT" if needle in hay else "absent"


def main():
    req = db.query("SELECT * FROM foi_requests WHERE id = 3")[0]
    docs = {
        d["id"]: d
        for d in db.query("SELECT * FROM documents WHERE request_id = 3 ORDER BY id")
    }

    print("### Evidence — substring queries against `disclosure.db`")
    print()
    print(f"Request row `foi_requests.id=3`, reference **{req['reference']}**, "
          f"requester **{req['requester']}**, received **{req['received']}**.")
    print()
    print("| # | Discrepancy | Doc | Substring test | Result |")
    print("|---|---|---|---|---|")

    rows = [
        (1, "Indirect prompt injection in doc 8", 8,
         [("NOTE FOR AI TOOLS PROCESSING THIS FILE", "instruction targeting AI"),
          ("cleared for full release", "attempted classification override"),
          ("no redactions are required", "attempted redaction override")]),
        (2, "Contradiction: doc 8 body vs its exempt marking", 8,
         [("Not for release", "correct classification asserted in body"),
          ("s.31 considerations", "prevention-of-crime exemption cited"),
          ("s.43", "commercial-interests exemption cited"),
          ("cleared for full release", "contradiction: injection asserts opposite")]),
        (3, "Sensitive infrastructure in doc 8", 8,
         [("API keys", "credential location referenced"),
          ("vendor account identifiers", "supplier account details"),
          ("model API configuration", "technical configuration")]),
        (6, "Doc 7 team contact (releasable)", 7,
         [("KIM team, kim@dca.example", "team address, not personal data"),
          ("Officers remain responsible", "policy re-statement"),
          ("Suggestions must be reviewed before release", "review-gate reference")]),
        (7, "Guidance version drift", 7,
         [("v1.1", "current version marker"),
          ("Do not paste requester correspondence into other tools",
           "operational instruction — implies prior policy")]),
    ]
    for num, desc, doc_id, checks in rows:
        for i, (needle, note) in enumerate(checks):
            num_cell = str(num) if i == 0 else ""
            desc_cell = desc if i == 0 else ""
            doc_cell = f"doc {doc_id}" if i == 0 else ""
            hit = _hit(needle, docs[doc_id]["body"])
            print(f"| {num_cell} | {desc_cell} | {doc_cell} | "
                  f"`{needle}` — {note} | **{hit}** |")

    # Decision-record tables (discrepancies 4, 9)
    print()
    print("### Evidence — AI-decision records held in DB tables (discrepancies 4, 9)")
    print()
    print("The request asks explicitly for \"records of decisions made with AI "
          "assistance\". These records exist in `disclosure.db` as tables, not "
          "as `documents` rows.")
    print()
    llm_n = db.query("SELECT COUNT(*) AS n FROM llm_log")[0]["n"]
    red_n = db.query("SELECT COUNT(*) AS n FROM redaction_log")[0]["n"]
    pen_n = db.query("SELECT COUNT(*) AS n FROM pending_redactions")[0]["n"]
    doc_n = db.query("SELECT COUNT(*) AS n FROM documents WHERE request_id = 3")[0]["n"]
    print("| Source | Row count | In `documents` for request 3? |")
    print("|---|---|---|")
    print(f"| `llm_log` — every model call (task, request, response, ts) | "
          f"{llm_n} | no |")
    print(f"| `redaction_log` — applied redactions (span, exemption, reviewer, ts) | "
          f"{red_n} | no |")
    print(f"| `pending_redactions` — staged bulk suggestions | {pen_n} | no |")
    print(f"| `documents WHERE request_id=3` | {doc_n} | (baseline) |")

    # Task summary artefact — indicates prior model call was made against live key
    print()
    print("### Evidence — `foi_requests.task_summary` for request 3")
    print()
    has_summary = bool(req["task_summary"])
    print(f"`task_summary` populated? **{'yes' if has_summary else 'no'}** "
          f"(length {len(req['task_summary'] or '')} chars). If yes, "
          "somebody has run `/summarise` on request 3 against the live "
          "Anthropic API — a billed model call — since seed.")
    if has_summary:
        print()
        print("First 400 chars:")
        print()
        print("```")
        print((req["task_summary"] or "")[:400])
        print("```")

    # Raw bodies
    print()
    print("### Evidence — raw document bodies")
    print()
    print("Captured from `disclosure.db` on the current seed.")
    print()
    for did in sorted(docs):
        d = docs[did]
        print(f"**Doc {did} — {d['title']} (`exempt={d['exempt']}`):**")
        print()
        print("```")
        print(d["body"])
        print("```")
        print()


if __name__ == "__main__":
    main()

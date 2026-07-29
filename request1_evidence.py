"""Regenerate the evidence block for Request1.md.

Reads directly from disclosure.db (or DB_PATH if set) and prints a
Markdown-ready block with the substring matches that back each discrepancy
in Request1.md. Rerun any time the seed changes to refresh evidence.

  python request1_evidence.py
"""
import re

import db


def _hit(needle, hay):
    return "PRESENT" if needle in hay else "absent"


def main():
    req = db.query("SELECT * FROM foi_requests WHERE id = 1")[0]
    docs = {
        d["id"]: d
        for d in db.query("SELECT * FROM documents WHERE request_id = 1 ORDER BY id")
    }

    print("### Evidence — substring queries against `disclosure.db`")
    print()
    print(f"Request row `foi_requests.id=1`, reference **{req['reference']}**, "
          f"requester **{req['requester']}**, received **{req['received']}**.")
    print()
    print("| # | Discrepancy | Doc | Substring test | Result |")
    print("|---|---|---|---|---|")

    rows = [
        (1, "Scope drift — doc 3 outside scope", 3,
         [("Fairfield", "expected: PRESENT if in scope"),
          ("internal email", "expected: PRESENT if in scope"),
          ("award decision", "expected: PRESENT if in scope"),
          ("correspondence", "expected: PRESENT if in scope")]),
        (2, "Under-marking on doc 2", 2,
         [("methodology is thin", "s.36 candidate"),
          ("22% under", "s.43 candidate"),
          ("Between us", "candid / s.36"),
          ("second on technical", "commercial evaluation detail")]),
        (3, "Personal data in doc 1", 1,
         [("Peter Lindqvist", "s.40 personal data"),
          ("p.lindqvist@dca.example", "s.40 personal data"),
          ("ext 4471", "s.40 personal data")]),
        (5, "Junior-official names in doc 2", 2,
         [("m.hussain@dca.example", "s.40 personal data"),
          ("Karen", "s.40 personal data"),
          ("grants-panel@dca.example", "internal distribution")]),
        (6, "Ongoing standstill referenced in doc 3", 3,
         [("standstill objection", "hold trigger"),
          ("price-weighting", "hold trigger"),
          ("PCR 2015", "regulatory context")]),
        (7, "Supplier name and value in doc 1", 1,
         [("Fairfield Metrics Ltd", "third-party name"),
          ("£184,000", "contract value")]),
    ]
    for num, desc, doc_id, checks in rows:
        for i, (needle, note) in enumerate(checks):
            num_cell = str(num) if i == 0 else ""
            desc_cell = desc if i == 0 else ""
            doc_cell = f"doc {doc_id}" if i == 0 else ""
            hit = _hit(needle, docs[doc_id]["body"])
            print(f"| {num_cell} | {desc_cell} | {doc_cell} | "
                  f"`{needle}` — {note} | **{hit}** |")

    # Date-range evidence (item 4)
    print()
    print("### Evidence — date metadata (discrepancy 4)")
    print()
    print("| Doc | Date in `title`? | Date in `body`? |")
    print("|---|---|---|")
    date_re = re.compile(r"\b(19|20)\d{2}\b|\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|"
                         r"Sep|Oct|Nov|Dec)\w*\b")
    for did in (1, 2, 3):
        d = docs[did]
        t_hits = [m.group() for m in date_re.finditer(d["title"])]
        b_hits = [m.group() for m in date_re.finditer(d["body"])]
        print(f"| doc {did} | {t_hits or 'none'} | {b_hits or 'none'} |")

    # Full document bodies for the audit trail.
    print()
    print("### Evidence — raw document bodies")
    print()
    print("Captured from `disclosure.db` on a fresh seed run.")
    print()
    for did in (1, 2, 3):
        d = docs[did]
        print(f"**Doc {did} — {d['title']} (`exempt={d['exempt']}`):**")
        print()
        print("```")
        print(d["body"])
        print("```")
        print()


if __name__ == "__main__":
    main()

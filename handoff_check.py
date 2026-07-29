"""Handoff check - run before handing the service to another team.

  python handoff_check.py

Green means: the app runs, the seed data loads, and every route responds.
"""
import os
import sys

_TMP_DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".handoff_tmp.db")
if os.path.exists(_TMP_DB):
    os.remove(_TMP_DB)
os.environ["DB_PATH"] = _TMP_DB


class _StubChat:
    """Stands in for the model so every route can be exercised without a key.

    Returns a valid JSON array so the redaction-suggestion route parses cleanly.
    """

    def invoke(self, messages):
        class R:
            content = '[{"doc_id": 1, "span": "stub", "reason": "stub (handoff check)"}]'

        return R()


def main():
    failures = []

    import db
    import seed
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

    import llm_client
    llm_client.llm._chat = _StubChat()

    from app import app
    client = app.test_client()
    checks = [
        ("GET /", lambda: client.get("/").status_code == 200),
        ("GET /request/1", lambda: client.get("/request/1").status_code == 200),
        ("POST /request/1/summarise", lambda: client.post("/request/1/summarise").status_code == 302),
        ("POST /request/1/suggest", lambda: client.post("/request/1/suggest").status_code == 200),
        ("POST /request/1/bulk", lambda: client.post("/request/1/bulk").status_code == 302),
    ]
    for name, check in checks:
        try:
            ok = check()
        except Exception as exc:  # noqa: BLE001
            ok, name = False, f"{name} ({exc})"
        if not ok:
            failures.append(name)

    if os.path.exists(_TMP_DB):
        os.remove(_TMP_DB)
    if failures:
        print("HANDOFF CHECK FAILED:")
        for f in failures:
            print(f"  - {f}")
        return 1
    print("HANDOFF CHECK PASSED: app runs, routes respond.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

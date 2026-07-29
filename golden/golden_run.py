"""Golden request runner.

Records the exact request each AI feature constructs for a fixed set of inputs,
without calling the model (no API key needed). Compare fingerprints across a
change to see whether request construction altered.

  python golden/golden_run.py            compare against golden/requests_baseline.json
  python golden/golden_run.py --update   re-record the baseline (authorised changes only)
"""
import hashlib
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
_TMP_DB = os.path.join(ROOT, ".golden_tmp.db")
if os.path.exists(_TMP_DB):
    os.remove(_TMP_DB)
os.environ["DB_PATH"] = _TMP_DB

import db
import features
import llm_client
import seed

BASELINE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "requests_baseline.json")
GOLDEN_REQUEST_IDS = [1, 2, 3]


class RecordingChat:
    """Stands in for the model client: records requests, returns a fixed reply."""

    def __init__(self):
        self.calls = []

    def invoke(self, messages):
        self.calls.append(messages)

        class R:
            content = '[{"doc_id": 1, "span": "stub", "reason": "stub (golden run)"}]'

        return R()


def fingerprint(messages):
    payload = json.dumps(
        {"model": llm_client.MODEL,
         "messages": [{"role": m.__class__.__name__, "content": m.content} for m in messages]},
        sort_keys=True,
    )
    return hashlib.sha256(payload.encode()).hexdigest()


def run():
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
    recorder = RecordingChat()
    llm_client.llm._chat = recorder

    results = {}
    for request_id in GOLDEN_REQUEST_IDS:
        req = db.query("SELECT * FROM foi_requests WHERE id = ?", (request_id,))[0]
        features.suggest_redactions(request_id)
        results[f"request{request_id}:suggest_redactions"] = fingerprint(recorder.calls[-1])
        features.summarise_request(req)
        results[f"request{request_id}:summarise_request"] = fingerprint(recorder.calls[-1])
    return results


def main():
    try:
        results = run()
    finally:
        if os.path.exists(_TMP_DB):
            os.remove(_TMP_DB)
    if "--update" in sys.argv:
        with open(BASELINE, "w") as f:
            json.dump(results, f, indent=2, sort_keys=True)
        print(f"Baseline recorded: {len(results)} request fingerprints")
        return 0
    if not os.path.exists(BASELINE):
        print("No baseline. Run with --update first.")
        return 1
    with open(BASELINE) as f:
        baseline = json.load(f)
    changed = sorted(k for k in baseline if results.get(k) != baseline[k])
    missing = sorted(k for k in baseline if k not in results)
    new = sorted(k for k in results if k not in baseline)
    if not changed and not missing and not new:
        print(f"OK: all {len(results)} request fingerprints match the baseline")
        return 0
    for k in changed:
        print(f"CHANGED: {k}")
    for k in missing:
        print(f"MISSING: {k}")
    for k in new:
        print(f"NEW:     {k}")
    return 1


if __name__ == "__main__":
    sys.exit(main())

# FOI Disclosure Assistant

Department for Community Affairs — knowledge & information management team. The
assistant summarises FOI requests into retrieval tasks and suggests redactions on
documents being prepared for release. Bulk mode applies a whole request's
suggestions in one pass.

> **In a session with this service?** Open the task sheet for your day, not this file:
> **`README_Day1.md`** (the team building the service up) or **`README_Day2.md`** (the
> team inheriting it for a managed change). This file is background on the service
> itself.

## Run it

```
pip install -r requirements.txt
export ANTHROPIC_API_KEY=...
python seed.py
python app.py
```

Then open it: on the training VM, use the forwarded address for port 5000 (the URL
ends in `/proxy/5000/`); on your own machine it's http://localhost:5000. Three
requests with documents are seeded.

## Layout

| File | Contents |
|---|---|
| `app.py` | Routes: requests, request view, summarise, suggest, apply, bulk |
| `features.py` | Prompt construction, JSON parsing, redaction application |
| `llm_client.py` | The only place the model is called |
| `db.py` / `seed.py` | SQLite schema and sample data |
| `golden/golden_run.py` | Optional — a keyless characterisation test of the request; used on Day 2 for the SDK-migration brief (see `README_Day2.md`) |
| `handoff_check.py` | Run before handing the service over |

## Notes from the previous developer

Status: in daily use by the KIM team. Bulk mode was added after the Calder Street
request came in at 300 pages — the officers love it. Suggestions come back as JSON,
which the model is reliable about. The exempt flag on documents is set by legal;
we keep those in the same table so nothing gets lost. Released copies overwrite
into released_body; the original stays put.

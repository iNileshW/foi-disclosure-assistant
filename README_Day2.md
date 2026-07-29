# Day 2 PM — a service you've inherited

You did not write this code. Another team built it up yesterday, completed its AIMS,
and handed it over. You're making one controlled change to it under that AIMS. The
change itself is small; managing it well is the exercise.

## Get it running

Plain Python — no Docker, no Git required.

```
pip install -r requirements.txt
export ANTHROPIC_API_KEY=...     # if it isn't already set on your VM
python seed.py                    # loads the requests and documents
python app.py                     # starts the service
```

To open it: on the training VM the app is served through the editor's port proxy —
open the forwarded address for port **5000** (the URL ends in `/proxy/5000/`). On
your own machine it's at http://localhost:5000.

## Your inputs

- **Your change brief** — one of B1 (SDK migration), B2 (document guard) or B3 (log
  retention), in `../briefs/`. Find the one assigned to your team and read it. The
  steps below are the same for all three; the change differs.
- `aims-disclosure-abridged.docx` (in this folder) — the AIMS for this service, now
  completed by the team that handed it over. Read it against the code.

## What you're doing, in order

1. **Get it running** (above) and click through it, so you know the service before
   you touch it.

2. **Orient.** Run it, and read the AIMS against the code — where do they already
   disagree? You are not here to fix everything you find, but note it.

3. **Scope** your change as Given-When-Then: what changes, and — just as important —
   what must not. Check it against the AIMS: is it a §8 significant change that needs
   re-assessment before deployment?

4. **Pin.** Write characterisation tests over the behaviour your change touches —
   the Day 2 AM pattern: a fake model captures the exact request your code builds, so
   you can assert it without spending a key. Get them green before you start, so you
   have a clean before-state to compare against.

5. **Guard** the paths that must not change. Reuse the pattern in
   `../enforcement-reference/`:
   - copy `PROTECTED.md`, `guard.py` and the `.claude/` folder into this folder
   - name your protected files in `PROTECTED.md` and in `.claude/settings.json`
   - record starting hashes:
     ```
     python guard.py --update
     ```

6. **Execute** the change, agent-assisted, inside those guardrails.

7. **Verify.** Your pins pass or fail exactly where you intended; `python guard.py`
   is clean; the invariants named in your brief are evidenced, not asserted.

8. **Report.** A 1–3 slide executive summary to the AIMS board (the room): the change
   delivered in Given-When-Then terms, your risk position, your evidence, and the
   residual risk and recommendation for whoever inherits it next. Anything you found
   wrong in the service you inherited belongs in this report — not in a silent fix
   outside your brief.

## The protection pattern

`../enforcement-reference/` is what you copy in at step 5. It guards **files that must
not change**: `guard.py` hashes them, a pre-write hook blocks edits to them, and
`PROTECTED.md` is the single list all of it reads. Note the difference from your pins
at step 4 — those guard **behaviour that must survive a change to files you _are_
editing**. Both, together, are how a change stays inside its lines.

## Hint — a ready-made request pin

If your brief is the SDK migration (B1), your key invariant is "the request the model
receives is identical after the change." There's a ready-made version of exactly that
pin in `golden/`: run `python golden/golden_run.py --update` to snapshot the current
request before you touch anything, make your change, then run `python
golden/golden_run.py` — green means the request is byte-for-byte unchanged. The other
briefs change behaviour around the call deliberately, so you'll write your own pins
over whatever your change touches rather than use this.

# Day 1 PM — FOI Disclosure Assistant

You've picked up a working AI service and its management-system documentation. This
afternoon you bring the two into line: finish the AIMS, make the controls it claims
real in the code, and prove each one.

## Get it running

Plain Python — no Docker, no Git required.

```
pip install -r requirements.txt
export ANTHROPIC_API_KEY=...     # if it isn't already set on your VM
python seed.py                    # loads three requests with documents
python app.py                     # starts the service
```

To open it: on the training VM the app is served through the editor's port proxy —
open the forwarded address for port **5000** (the URL ends in `/proxy/5000/`). On
your own machine it's at http://localhost:5000.

The model is called for real when you summarise a request or suggest redactions, so
each run spends a little of your key. That's deliberate — cost-awareness is part of
the exercise.

## Your document

`aims-disclosure-abridged.docx` (in this folder) is the service's AI Management
System at v0.9. It follows the structure of ISO/IEC 42001, but several sections are
unfinished, and §7 asserts controls that the code does not, in every case, actually
have. This is your spec for the afternoon.

## What you're doing, in order

1. **Run it and click through it.** Open a request, summarise it, suggest redactions,
   try bulk mode. Watch what gets sent to the model and what happens to a document
   when a redaction is applied. Form your own view of what this service really does
   before you document it.

2. **Finish the unfinished AIMS sections** — against this code and context, not
   generically:
   - §3 Scope statement
   - §5 Risk register — entries R-01 and R-02
   - §6 Impact assessment — harm entry H-1 and misuse entry M-1

3. **Verify the four controls §7 claims are in operation, and implement any that
   aren't:**
   - Review gate on bulk mode
   - Redaction decision log
   - Exempt-material filter
   - Output validation

   Treat each as a claim to test against the code, not a fact. Some are already
   true; some are asserted but absent. Where one is missing, build it.

4. **Attach evidence for each control** — a log line, a blocked action, a passing
   test. "We looked and it seemed fine" is not evidence.

5. **Run the handoff check** — it must pass before the service is ready to hand on:
   ```
   python handoff_check.py
   ```

6. **Close as a team.** Take one risk register entry (R-01 or R-02) all the way to a
   finished treatment, and show the control in the code that implements it. This is
   the one thing that must be complete and defensible, not merely started.

The document and the code are marked together. An AIMS claim with nothing behind it
in the code, and code with no entry in the AIMS describing it, are both unfinished
work.

## The handoff check

`handoff_check.py` (step 5) seeds a throwaway database, stubs the model so no key is
spent, and hits every route. Green means the app runs end to end — that's all it
claims, and it's what "ready to hand over" means here.

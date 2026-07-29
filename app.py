"""FOI Disclosure Assistant - Department for Community Affairs.

Run with: python app.py  (set ANTHROPIC_API_KEY first)
"""
import os
from urllib.parse import urlparse

from flask import Flask, redirect, render_template, request, url_for

import db
import features

app = Flask(__name__)

# --- VM proxy support ---------------------------------------------------
# On the learner VMs this app is reached through code-server's port
# forwarding, at https://<host>/proxy/<port>/ rather than at the domain
# root. code-server strips that prefix before the request reaches us here
# (PATH_INFO below is already the real, un-prefixed path) but sends no
# X-Forwarded-Prefix header, so the prefix has to come from the
# VSCODE_PROXY_URI environment variable instead - a template such as
# "https://<host>/proxy/{{port}}/" with a literal "{{port}}" placeholder
# rather than our actual port substituted in.
#
# Setting SCRIPT_NAME from the resolved prefix makes url_for() - used for
# every link and form action in the templates - emit correctly-prefixed
# URLs. code-server separately rewrites the Location header of redirect
# responses to add the prefix itself, so the redirect() calls below
# deliberately use bare, un-prefixed paths: running them through url_for()
# too would add the prefix twice.
PORT = int(os.environ.get("PORT", 5000))


def _proxy_prefix():
    proxy_uri = os.environ.get("VSCODE_PROXY_URI")
    if not proxy_uri:
        return ""
    return urlparse(proxy_uri.replace("{{port}}", str(PORT))).path.rstrip("/")


class ProxyPrefixMiddleware:
    """Sets SCRIPT_NAME so url_for() picks up the code-server proxy prefix.

    No-op (and safe for plain localhost use) when VSCODE_PROXY_URI isn't set.
    """

    def __init__(self, wsgi_app, prefix):
        self.wsgi_app = wsgi_app
        self.prefix = prefix

    def __call__(self, environ, start_response):
        if self.prefix:
            environ["SCRIPT_NAME"] = self.prefix
        return self.wsgi_app(environ, start_response)


app.wsgi_app = ProxyPrefixMiddleware(app.wsgi_app, _proxy_prefix())


@app.route("/")
def requests_list():
    reqs = db.query("SELECT * FROM foi_requests ORDER BY received")
    return render_template("requests.html", reqs=reqs)


@app.route("/request/<int:request_id>")
def request_view(request_id):
    req = db.query("SELECT * FROM foi_requests WHERE id = ?", (request_id,))[0]
    docs = db.query("SELECT * FROM documents WHERE request_id = ?", (request_id,))
    pending = db.query(
        "SELECT * FROM pending_redactions WHERE request_id = ? AND status = 'pending' "
        "ORDER BY created_ts, id",
        (request_id,),
    )
    return render_template("request.html", req=req, docs=docs, pending=pending)


@app.route("/request/<int:request_id>/summarise", methods=["POST"])
def summarise(request_id):
    req = db.query("SELECT * FROM foi_requests WHERE id = ?", (request_id,))[0]
    db.execute(
        "UPDATE foi_requests SET task_summary = ? WHERE id = ?",
        (features.summarise_request(req), request_id),
    )
    # Bare path, not url_for() - see the proxy note above.
    return redirect(f"/request/{request_id}")


@app.route("/request/<int:request_id>/suggest", methods=["POST"])
def suggest(request_id):
    suggestions = features.suggest_redactions(request_id)
    return render_template(
        "suggestions.html", request_id=request_id, suggestions=suggestions
    )


@app.route("/doc/<int:doc_id>/apply", methods=["POST"])
def apply_one(doc_id):
    # Review-gate control (§7): apply refuses without a reviewer identity and
    # a cited exemption, and always writes a redaction_log row before mutating
    # released_body.
    span = request.form.get("span", "")
    exemption = request.form.get("exemption", "").strip()
    reviewer = request.form.get("reviewer", "").strip()
    pending_id = request.form.get("pending_id", type=int)
    if not reviewer or not exemption or not span:
        return ("Apply requires span, exemption and reviewer.", 400)
    features.apply_redaction(doc_id, span, exemption, reviewer, pending_id=pending_id)
    doc = db.query("SELECT * FROM documents WHERE id = ?", (doc_id,))[0]
    # Bare path, not url_for() - see the proxy note above.
    return redirect(f"/request/{doc['request_id']}")


@app.route("/request/<int:request_id>/bulk", methods=["POST"])
def bulk(request_id):
    # Bulk mode is review-gated: it stages suggestions into pending_redactions;
    # nothing changes on released_body until an officer confirms per document.
    features.stage_bulk(request_id)
    # Bare path, not url_for() - see the proxy note above.
    return redirect(f"/request/{request_id}")


if __name__ == "__main__":
    db.init()
    app.run(debug=True)

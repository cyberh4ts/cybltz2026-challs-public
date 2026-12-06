import os
import secrets

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature
from flask import (
    Flask,
    abort,
    flash,
    redirect,
    render_template,
    request,
    send_file,
    url_for,
)
from markupsafe import Markup

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
HOSTED_DIR = os.path.join(BASE_DIR, "hosted-pages")
KEY_PATH = os.path.join(BASE_DIR, "keys", "public_key.pem")

app = Flask(__name__, template_folder=BASE_DIR)
app.secret_key = secrets.token_hex(32)

with open(KEY_PATH, "rb") as f:
    PUBLIC_KEY = serialization.load_pem_public_key(f.read())


def verify(data, signature):
    candidates = [signature]
    if len(signature) == 64:
        r = int.from_bytes(signature[:32], "big")
        s = int.from_bytes(signature[32:], "big")
        candidates.append(encode_dss_signature(r, s))
    for sig in candidates:
        try:
            PUBLIC_KEY.verify(sig, data, ec.ECDSA(hashes.SHA256()))
            return True
        except (InvalidSignature, ValueError):
            continue
    return False


@app.get("/")
def index():
    return render_template("index.html")


@app.get("/public_key.pem")
def public_key():
    return send_file(KEY_PATH, mimetype="text/plain")


@app.post("/submit")
def submit():
    html = request.form.get("html", "").replace("\r\n", "\n")
    sig_file = request.files.get("signature")
    if not html or sig_file is None:
        flash("HTML and signature are both required.")
        return redirect(url_for("index"))
    data = html.encode()
    if not verify(data, sig_file.read()):
        flash("Invalid signature.")
        return redirect(url_for("index"))
    name = secrets.token_hex(16)
    with open(os.path.join(HOSTED_DIR, f"{name}.html"), "wb") as f:
        f.write(data)
        print(f"written to {name=}")
    link = url_for("view", name=name)
    flash(Markup("Your page is live for one view: <a href='{0}'>{0}</a>").format(link))
    return redirect(url_for("index"))


@app.get("/hosted-pages/<name>")
def view(name):
    if len(name) != 32 or any(c not in "0123456789abcdef" for c in name):
        print("aborting")
        abort(404)
    path = os.path.join(HOSTED_DIR, f"{name}.html")
    if not os.path.isfile(path):
        abort(404)
    try:
        return render_template(f"hosted-pages/{name}.html")
    finally:
        os.remove(path)


if __name__ == "__main__":
    os.makedirs(HOSTED_DIR, exist_ok=True)
    app.run(host="0.0.0.0", port=5000, debug=True)

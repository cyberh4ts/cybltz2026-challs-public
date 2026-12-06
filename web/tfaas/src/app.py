import os
import uuid
import time
import threading
import subprocess
from flask import Flask, request, render_template, flash, redirect, url_for

app = Flask(__name__)
app.secret_key = os.urandom(32)


def genrand():
    filename = str(uuid.uuid4())
    file_path = os.path.join("/tmp", filename)
    return file_path


def delete(file_path, delay=5):
    time.sleep(delay)
    os.remove(file_path)


@app.route("/", methods=["GET", "POST"])
def upload():
    if request.method == "POST":
        file = request.files.get("file")
        if file is None or file.filename == "":
            return redirect(url_for("upload"))
        file_path = genrand()
        file.save(file_path)
        threading.Thread(target=delete, args=(file_path, 5), daemon=True).start()
        flash("File uploaded successfully!")
        return redirect(url_for("upload"))
    return render_template("index.html")


@app.route("/load", methods=["GET"])
def load():
    cmd = request.args.get("cmd")
    if not cmd:
        return render_template("load.html", output="ERR")
    try:
        fp = genrand()
        subprocess.run(
            ["cp", cmd, fp],
            shell=False,
            timeout=0.2,
        )
        os.system(f"chmod +x {fp}")
        result = subprocess.run(
            [fp],
            shell=False,
            capture_output=True,
            timeout=0.2,
        )
        os.unlink(fp)
        return render_template("load.html", output=result.stdout)
    except Exception:
        return render_template("load.html", output="ERR")


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)

import os
import posixpath
import re
import threading
import time
from email.utils import formatdate
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from archive import Archive

FLAG = os.environ.get("FLAG", "CYBLTZ2026{test_flag}")
RATE = int(os.environ.get("RATE_BYTES_PER_SEC", 512 * 1024))
MAX_ACTIVE = int(os.environ.get("MAX_ACTIVE_REQUESTS", 48))
MAX_SMALL = int(os.environ.get("MAX_SMALL_REQUESTS", 64))
SMALL_RANGE_BYTES = 1 << 20
MAX_RESPONSE_SECONDS = int(os.environ.get("MAX_RESPONSE_SECONDS", 120))
TICK = 0.1

ARCHIVE_PATH = "/pub/firmware/pablo-eldo-firmware-archive-2009-2026.zip"
README_PATH = "/pub/firmware/README.txt"
MTIME = 1793502720  # 2026-11-01 03:12 UTC
LAST_MODIFIED = formatdate(MTIME, usegmt=True)
ETAG = '"3b8a-kfa-20261101"'

# Small ranges (what the intended solve and remotezip send) get their own pool,
# so bulk downloaders holding every large slot cannot lock solvers out.
BULK_SLOTS = threading.BoundedSemaphore(MAX_ACTIVE)
SMALL_SLOTS = threading.BoundedSemaphore(MAX_SMALL)


def render_readme(archive):
    return f"""Pablo Eldo Networks -- complete firmware archive, 2009-2026
===========================================================

Every public firmware build for every Pablo Eldo router, in one zip, organised as <year>/<model>/<version>/.

Size:   {archive.size} bytes
Files:  {len(archive.members)}

This mirror is donated bandwidth. Downloads are limited to {RATE // 1024} KB/s per connection. Please be patient.
""".encode()


def _human(n):
    for unit in "BKMGT":
        if n < 1024:
            return f"{n:.0f}{unit}" if unit == "B" else f"{n:.1f}{unit}"
        n /= 1024
    return f"{n:.1f}P"


def render_index(archive, readme):
    stamp = time.strftime("%Y-%m-%d %H:%M", time.gmtime(MTIME))
    rows = "".join(
        f'<a href="{name}">{name}</a>{" " * (45 - len(name))}{stamp}  {_human(size):>5}\n'
        for name, size in (
            (posixpath.basename(README_PATH), len(readme)),
            (posixpath.basename(ARCHIVE_PATH), archive.size),
        )
    )
    return f"""<!DOCTYPE HTML PUBLIC "-//W3C//DTD HTML 3.2 Final//EN">
<html>
 <head>
  <title>Index of /pub/firmware</title>
 </head>
 <body>
<h1>Index of /pub/firmware</h1>
<pre>Name                                         Last modified      Size
<hr><a href="/pub/">Parent Directory</a>                                                   -
{rows}<hr></pre>
<address>Pablo Eldo Networks community mirror</address>
</body></html>
""".encode()


def parse_range(header, size):
    """Return (start, end) inclusive for a single satisfiable byte range.

    Returns None to serve the whole body (header absent, malformed or a
    multi-range request, which RFC 9110 lets a server ignore), or "unsatisfiable"
    for a well-formed range that lies outside the file.
    """
    if header is None:
        return None
    m = re.fullmatch(r"\s*bytes\s*=\s*(\d*)\s*-\s*(\d*)\s*", header)
    if not m or (m[1] == "" and m[2] == ""):
        return None
    if m[1] == "":
        suffix = int(m[2])
        if suffix == 0:
            return "unsatisfiable"
        return max(0, size - suffix), size - 1
    start = int(m[1])
    if m[2] and int(m[2]) < start:
        return None
    if start >= size:
        return "unsatisfiable"
    return start, min(int(m[2]), size - 1) if m[2] else size - 1


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    timeout = 20

    def version_string(self):
        return "Apache/2.4.58"

    def log_message(self, fmt, *args):
        pass

    def do_HEAD(self):
        self._dispatch(send_body=False)

    def do_GET(self):
        self._dispatch(send_body=True)

    def _dispatch(self, send_body):
        path = self.path.split("?", 1)[0]
        if path in ("/", "/pub", "/pub/", "/pub/firmware"):
            self._empty(301, ("Location", "/pub/firmware/"))
        elif path == "/pub/firmware/":
            self._small(self.server.index, "text/html;charset=UTF-8", send_body)
        elif path == README_PATH:
            self._small(self.server.readme, "text/plain", send_body)
        elif path == ARCHIVE_PATH:
            self._archive(send_body)
        else:
            self._small(b"Not Found\n", "text/plain", send_body, status=404)

    def _empty(self, status, *headers):
        self.send_response(status)
        for name, value in headers:
            self.send_header(name, value)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _small(self, body, content_type, send_body, status=200):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if send_body:
            self.wfile.write(body)

    def _archive(self, send_body):
        size = self.server.archive.size
        rng = parse_range(self.headers.get("Range"), size)
        if rng is not None and self.headers.get("If-Range") not in (
            None,
            ETAG,
            LAST_MODIFIED,
        ):
            rng = None
        if rng == "unsatisfiable":
            self._empty(416, ("Content-Range", f"bytes */{size}"))
            return
        start, end = rng or (0, size - 1)

        slots = BULK_SLOTS if end - start + 1 > SMALL_RANGE_BYTES else SMALL_SLOTS
        if send_body and not slots.acquire(blocking=False):
            self._empty(503, ("Retry-After", "5"))
            return
        try:
            self.send_response(206 if rng else 200)
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Type", "application/zip")
            self.send_header("Last-Modified", LAST_MODIFIED)
            self.send_header("ETag", ETAG)
            self.send_header("Content-Length", str(end - start + 1))
            if rng:
                self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
            self.end_headers()
            if send_body:
                self._stream(start, end)
        finally:
            if send_body:
                slots.release()

    def _stream(self, pos, end):
        chunk = max(1, int(RATE * TICK))
        deadline = time.monotonic() + MAX_RESPONSE_SECONDS
        try:
            while pos <= end:
                if time.monotonic() > deadline:
                    # The mirror drops long transfers so a few full downloads
                    # cannot hold every slot; the client sees a short body.
                    self.close_connection = True
                    return
                n = min(chunk, end - pos + 1)
                # Each chunk waits out its own airtime before it is sent, so even a
                # one-chunk response costs n / RATE and idle time is never banked.
                time.sleep(n / RATE)
                self.wfile.write(self.server.archive.read(pos, n))
                pos += n
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            self.close_connection = True


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 128

    def __init__(self, address, archive):
        super().__init__(address, Handler)
        self.archive = archive
        self.readme = render_readme(archive)
        self.index = render_index(archive, self.readme)


if __name__ == "__main__":
    archive = Archive(FLAG)
    print(f"archive: {archive.size} bytes, {len(archive.members)} files", flush=True)
    Server(("0.0.0.0", 8080), archive).serve_forever()

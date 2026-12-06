"""Mock C2 for recording the handout capture.

Answers the first check-in with 503 and later ones with 200, like an operator
who was not ready yet. The Date header is this machine's real clock.

python3 c2.py <bind address>
"""

import sys
from http.server import BaseHTTPRequestHandler, HTTPServer


class Handler(BaseHTTPRequestHandler):
    # Same banner as the v1 C2 in the DEF CON capture.
    server_version = "BaseHTTP/0.6"
    sys_version = "Python/3.13.5"
    seen = 0

    def do_POST(self):
        self.rfile.read(int(self.headers.get("Content-Length", 0)))
        Handler.seen += 1
        if Handler.seen == 1:
            self.send_response(503)
            body = b"not ready\n"
        else:
            self.send_response(200)
            body = b"ok\n"
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    # The port is fixed by the endpoint compiled into the encryptor.
    HTTPServer((sys.argv[1], 8080), Handler).serve_forever()

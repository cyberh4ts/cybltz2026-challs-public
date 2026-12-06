"""One bounded production WSGI process; browser sessions remain client-local."""

import os

from waitress import serve


def serve_app(app, port: int) -> None:
    app.config["MAX_CONTENT_LENGTH"] = 65536
    app.config["MAX_FORM_MEMORY_SIZE"] = 65536
    app.config["MAX_FORM_PARTS"] = 32
    app.config["SESSION_COOKIE_HTTPONLY"] = True
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
    serve(
        app,
        host="0.0.0.0",
        port=port,
        threads=max(1, min(64, int(os.environ.get("MAX_HTTP_WORKERS", "32")))),
        connection_limit=128,
        backlog=128,
        channel_timeout=10,
        cleanup_interval=1,
        max_request_header_size=16384,
        max_request_body_size=65536,
        inbuf_overflow=65536,
        outbuf_overflow=65536,
        outbuf_high_watermark=262144,
        expose_tracebacks=False,
    )

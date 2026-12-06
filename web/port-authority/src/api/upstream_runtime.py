"""Short-lived, size-bounded HTTP fetches; no shared cookie/session state."""

import time

import requests
from urllib3.exceptions import HTTPError


def fetch_bounded(url: str, limit: int, deadline_seconds: float = 3.0):
    deadline = time.monotonic() + deadline_seconds
    try:
        with requests.Session() as session:
            session.trust_env = False
            with session.get(
                url,
                timeout=(min(1.5, deadline_seconds), min(1.0, deadline_seconds)),
                allow_redirects=False,
                stream=True,
                headers={"Accept-Encoding": "identity"},
            ) as response:
                # Do not inflate arbitrary upstream compression in RAM.
                if response.headers.get("Content-Encoding", "identity").lower() not in {
                    "",
                    "identity",
                }:
                    raise requests.RequestException(
                        "compressed preview resources are not supported"
                    )
                chunks = []
                remaining = limit
                while remaining:
                    if time.monotonic() >= deadline:
                        raise requests.Timeout(
                            "upstream response exceeded its deadline"
                        )
                    part = response.raw.read1(
                        min(4096, remaining), decode_content=False
                    )
                    if not part:
                        break
                    chunks.append(part)
                    remaining -= len(part)
                return response.status_code, dict(response.headers), b"".join(chunks)
    except HTTPError as error:
        raise requests.RequestException(str(error)) from error

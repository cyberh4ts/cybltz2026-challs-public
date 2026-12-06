# Prims Revenge

Exploit the binary in `distrib/`.

Deploy with `docker compose up -d --build` from this directory. The service listens on localhost port 22020 by default. To remap it locally, use a Compose override file.

For local testing, use `nc localhost 22020`. The challenge description uses `nc <CHALLENGE_HOST> 22020`; replace the placeholder with the available public hosts in CTFd before publishing.

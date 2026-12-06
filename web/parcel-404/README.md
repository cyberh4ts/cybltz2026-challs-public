# ByteExpress (Parcel 404)

ByteExpress is a parcel-tracking service with customer accounts, carrier integrations, and an internal dispatch console.

## Challenge Description

Category: Web

ByteExpress has lost parcel `CYB-404`, but its manifest is restricted to staff. Investigate the application, understand how its authentication and carrier integrations work, and find a way to access the restricted dispatch data.

The challenge is hosted by the organizers. No participant files are required from `distrib/`.

## Flag Configuration

The flag is set in `compose.yaml` (`FLAG`); keep it in sync with `challenge.yml`. Before deployment, publish the instance URLs in the challenge description in CTFd, replacing `<CHALLENGE_HOST>` with the available public hosts. Keep the challenge hidden until then. To run it:

```sh
docker compose up --build
```

## Running the Service

Local Compose runs use `http://localhost:22005`. Set `CHALLENGE_BIND_IP` externally to change the bind address; see the root `PORTS.md` for allocations.

Named Docker volumes keep accounts, carrier signing secrets, and authentication keys across container restarts and rebuilds. Keep the Compose project name stable, and do not use `docker compose down -v` or set `RESET_ON_BOOT=1` in production: both delete player state.

Gunicorn defaults to four workers with eight threads each; adjust `GUNICORN_WORKERS` and `GUNICORN_THREADS` to fit the host if needed. SQLite serializes writes; apply appropriate request-rate limits to prevent registration/login spam.

## Hints

- Inspect the client-side code used by the dispatch console.
- Carrier integrations create signing references and secrets. Consider where those values are used during authentication.
- The dispatch console lists every queue it can load, including ones the routine status dropdown never mentions.

## Author

@Xavierlamjunjie

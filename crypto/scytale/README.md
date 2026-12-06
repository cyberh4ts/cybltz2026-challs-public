# Scytale

## Challenge Description

Category: Crypto

An intercepted courier has vanished, leaving three unreadable message strips behind. The rods used to decipher them are hidden somewhere across two rooms. Search the scene, recover the missing pieces, and use the workbench to uncover the courier's secret before it disappears for good.

## Author

@unablebagel

## Changing the Flag

For the Docker deployment:

1. Replace the contents of `src/flag.txt` with the release flag.
2. Rebuild and restart the challenge with `docker compose up --build -d`.

For Compose deployments the flag is set in `compose.yaml` (`FLAG`), which takes precedence over `src/flag.txt`; keep it in sync with `challenge.yml` and redeploy after changing it.

## Local Deployment

Run the challenge with Docker Compose:

```sh
docker compose up --build
```

The challenge will be available at `http://localhost:22000`.

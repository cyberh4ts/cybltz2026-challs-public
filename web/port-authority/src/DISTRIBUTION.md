# Participant Distribution

This challenge is hosted. Participants receive the contents of `distrib/` and the
public service URL. Do not distribute `src/`, `sol/`, `compose.yaml`, or organizer
deployment material during the event.

The hosted deployment must expose only the public web application. Its API and
worker remain on the internal Docker network. Confirm all three service health
checks before making the CTFd challenge visible.

The staging desk must receive the same `RELEASE_RECORD` value as Berth Control.
The Port Authority `FLAG`, signing key, job volume, and worker secret mount stay
organizer-controlled. A participant who owns a local Docker daemon can inspect
its containers and secrets; the downloadable handout must not include the Compose
stack or a runnable image. Local Compose is an organizer QA harness, not the
contestant security boundary.

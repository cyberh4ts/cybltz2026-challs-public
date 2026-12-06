# Gate Zero Writeup

## Overview

The challenge gives us a link to the Afterlight Airways departures kiosk and a story: a passenger was assigned to Terminal Zero, which the live kiosk claims doesn't exist. The description also nudges us towards "what the kiosk remembers when the network disappears", which is a strong hint about offline caching.

## Looking around

The landing page is a departures board with nothing on it. No active flights, no gate changes, and a "No active disruptions" message. The only other page is Dispatch Control in the top navigation.

![The empty departures board](evidence/01-landing.png)

The footer mentions "service worker enabled", and the board says "Archived operational records may still be available to the offline service". Viewing the page source (Ctrl+U) shows the script at the bottom:

```html
<script>if('serviceWorker' in navigator){navigator.serviceWorker.register('/sw.js')}</script>
```

A service worker is a script the browser runs in the background to cache pages for offline use. You might expect to find it under DevTools → Application → Service workers, but browsers only register service workers over HTTPS or on `localhost`. On the plain-HTTP challenge URL that panel stays empty. That's fine, because we can read the script directly.

## Reading the service worker

Opening `/sw.js` in the browser shows what the kiosk caches when it installs:

```javascript
const CACHE = "gate-zero-v5";

self.addEventListener("install", (event) => {
	event.waitUntil(
		caches
			.open(CACHE)
			.then((cache) =>
				cache.addAll([
					"/archive/flight-prior.json",
					"/archive/flight.json",
					"/dispatch",
				]),
			),
	);
});
```

![The service worker's cache list](evidence/02-service-worker.png)

Two archived flight records the board never mentions, plus the Dispatch Control page.

## The archived flights

Both archive files describe flight AL2602 at a Terminal Zero gate:

```json
{
	"flight": "AL2602",
	"gate": "T0-08",
	"status": "retired",
	"superseded_by": "/archive/flight.json",
	"proof": "offline-cache-remembers-T0-08"
}
```

```json
{
	"flight": "AL2602",
	"gate": "T0-00",
	"status": "last-synced",
	"proof": "offline-cache-remembers-T0-00"
}
```

![flight-prior.json, the retired record](evidence/05-prior-archive.png)

![flight.json, the current record](evidence/03-current-flight.png)

The prior record is marked `retired` and points at `/archive/flight.json` as its replacement, so the one we want is `flight.json` with proof `offline-cache-remembers-T0-00`. Submitting the retired T0-08 proof gets `{"error": "dispatch proof rejected"}`.

## Dispatch Control

The Dispatch Control page explains what to do with the proof: send it as JSON in a `POST` to `/dispatch`.

![Dispatch Control describing the expected request](evidence/04-dispatch-control.png)

```http
POST /dispatch HTTP/1.1
Content-Type: application/json

{"proof":"<archived proof>"}
```

## Getting the flag

The easiest way to send that is from the browser console (F12 → Console) on the challenge page:

```javascript
fetch("/dispatch", {
	method: "POST",
	headers: { "Content-Type": "application/json" },
	body: JSON.stringify({ proof: "offline-cache-remembers-T0-00" }),
})
	.then((response) => response.json())
	.then(console.log);
```

Or with curl:

```sh
curl -X POST -H 'Content-Type: application/json' \
  -d '{"proof":"offline-cache-remembers-T0-00"}' \
  http://<CHALLENGE_HOST>:22006/dispatch
```

Either way, the server replies with the flag:

```json
{ "flag": "CYBLTZ2026{0ffL1n3_b04rd_n3v3r_f0rg07}" }
```

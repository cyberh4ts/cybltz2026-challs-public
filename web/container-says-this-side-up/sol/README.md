# Container Says This Side Up Writeup

## Overview

The Afterlight port desk shows a container manifest for AF-2602 and a form to "release" the
container, but releasing it needs a sealed _booking reference_ that the page never shows. The desk
serves that manifest at `/manifest`, and the same URL is content-negotiated: browsers get a trimmed
HTML card, while `Accept: application/json` returns the full record — including the field the card
omits. Read the JSON, copy the sealed reference, and submit it to `/release` for the flag.

## Looking around

The landing page has two cards: a read-only view of container AF-2602 with an `Open manifest
preview` link, and a `Release this container` form that POSTs a `booking_ref` to `/release`. The
release route is in plain sight; only the reference is missing.

Clicking `Open manifest preview` goes to `/manifest`, which in the browser is still an HTML card
showing only destination and cargo — no booking reference. The page itself says "This resource also
has a JSON representation", and the response advertises it in the headers:

```
$ curl -si http://127.0.0.1:22010/manifest -H 'Accept: text/html' | grep -i -E 'vary|link'
Vary: Accept
Link: </manifest>; rel="alternate"; type="application/json"
```

`Vary: Accept` and the `Link: …; type="application/json"` alternate both say the same URL answers
differently depending on the `Accept` header.

## Asking for JSON

Request `/manifest` again with `Accept: application/json`:

```
$ curl -s http://127.0.0.1:22010/manifest -H 'Accept: application/json'
{"container": "AF-2602", "destination": "Meridian Quay", "cargo": "lighting spares", "release_endpoint": "/release", "_sealed_booking_ref": "BK-2602-1CBE3B57FA44037077A75FEF"}
```

The JSON carries the same container, destination and cargo as the card, plus two fields the HTML
hid: `release_endpoint: /release` and `_sealed_booking_ref: BK-2602-1CBE3B57FA44037077A75FEF`. The
24-hex-character reference is opaque — it can't be guessed from `AF-2602` or the theme.

The same thing works from the browser console on the port desk:

```js
fetch("/manifest", { headers: { Accept: "application/json" } })
	.then((r) => r.json())
	.then(console.log);
```

Note the training sample in the player download (`distrib/sample_manifest.json`) carries a
different, decoy reference `BK-DEMO-2602` marked `training sample — not sealed`; posting it returns
`403 {"error": "sealed reference mismatch"}`. Only the live JSON representation has the sealed one.

## Releasing the container

Submit the exact sealed reference to `/release` — either by pasting it into the form on the port
desk, or directly:

```
$ curl -s http://127.0.0.1:22010/release \
    -H 'Content-Type: application/json' \
    -d '{"booking_ref":"BK-2602-1CBE3B57FA44037077A75FEF"}'
{"flag": "CYBLTZ2026{534L3d_f13ld5_571ll_5h1p}", "routing_hint": {"service": "berth-api", "berth": 42, "port": 8080}}
```

The form posts the same field as `application/x-www-form-urlencoded`, which the server accepts too.
The response also returns a `routing_hint` (service `berth-api`, berth 42, port 8080) — keep it, it
is the starting point for the follow-up Berth Control challenge.

## Flag

```
CYBLTZ2026{534L3d_f13ld5_571ll_5h1p}
```

## Why it works

The HTML renderer and the JSON serializer draw from the same manifest object but disclose different
fields: the card drops `_sealed_booking_ref`, the JSON keeps it. The release endpoint was never
hidden — it is named in the form and repeated in the JSON — so the bug is the _disclosure_ of the
reference through an alternate representation, not a hidden route. The fix would be to serialize only
the public fields in every representation.

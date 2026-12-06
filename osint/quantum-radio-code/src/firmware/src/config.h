// Everything an organiser might want to change lives here.
// If you change a value, update the log page (src/site/public/index.html),
// challenge.yml (flag), sol/README.md and sol/solve.py to match. DEVICE_NAME is
// also the old Bluesky handle's subdomain: setup.py OLD_HANDLE, site/wrangler.jsonc.
#pragma once

// The flag. Only ever sent to a connection that answered correctly.
#define FLAG "CYBLTZ2026{sh1tp0st1nG_0n_M41n}"

// The device's name: what it advertises, the old handle's subdomain, and the answer.
// At most ADV_NAME_MAX (8) characters, so it fits the advertisement whole (checked
// at build time).
#define DEVICE_NAME "relay-67"

// One custom service with one read/write characteristic.
#define SERVICE_UUID "d1bff1b6-dfe9-4580-9718-5fc323f7e9a2"
#define CHAR_UUID "d74dff66-49eb-441d-acd6-f81d79ce4fc2"

// The prebuilt Arduino BLE stack allows only 3 connections at once, so hang up
// on a connection after this long without a read or write, and after this long
// in total, so teams can't hog the badge. A solve by hand takes ~20-40 s.
#define IDLE_TIMEOUT_MS 30000
#define MAX_SESSION_MS 60000

// Wrong answers allowed per connection before we hang up.
#define MAX_WRONG 5

// Transmit power in dBm. The ESP32-C3 tops out around +20.
#define TX_POWER_DBM 20

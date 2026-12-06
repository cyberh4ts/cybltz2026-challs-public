# Certified Leak

**Category:** OSINT

Northwind Logistics keeps telling everyone how buttoned-up they are. An anonymous
tip says otherwise: _"They're not as careful as they claim. Check what they forgot
to take down."_

**Entry point given to players:** `northwind-logistics.xyz` (the public site only)

## Hints

1. The public site is clean, but every HTTPS certificate a company has ever
   requested is a matter of public record.
2. crt.sh (or Censys / crt spotter). Read _every_ name in the list, not just the
   obvious `www` / `mail` ones.
3. The interesting host is offline now, but offline doesn't mean it's gone.

## Notes for organisers (flag handling)

This challenge's flag is **hardcoded into a static HTML page** (the leak page), and
that page is served from external infrastructure and **archived in the Wayback
Machine**, which is where players actually read it. Because of that:

- The **real flag** is in [`sol/README.md`](sol/README.md)
- **The real flag cannot be silently rotated after go-live** — it is frozen in a
  public Wayback snapshot and in the Certificate Transparency logs. Rotating it
  requires re-deploying the page with a new flag and capturing a _fresh_ Wayback
  snapshot, then pointing players at the new snapshot. Please coordinate with the
  author before changing it.

See [`sol/README.md`](sol/README.md) for the full solve path.

## Author

@unablebagel

# Certified Leak Writeup

## Overview

All we get is the public site `northwind-logistics.xyz`. The site itself is clean and links to nothing interesting, so the leak has to come from somewhere else. Every TLS certificate a public CA issues is logged in Certificate Transparency (CT), including certificates for hosts that were never meant to be public. The CT logs reveal a forgotten internal hostname, and the Wayback Machine still has a copy of the page it served.

## Searching the CT logs

Any CT search works: [crt.sh](https://crt.sh/?q=%25.northwind-logistics.xyz), Censys, or SSLMate's CertSpotter. CertSpotter has a simple API that lists the names on every certificate for the domain and its subdomains:

```sh
$ curl -s 'https://api.certspotter.com/v1/issuances?domain=northwind-logistics.xyz&include_subdomains=true&expand=dns_names' \
    | python3 -c "import json,sys; print(sorted({n for e in json.load(sys.stdin) for n in e['dns_names']}))"
['*.northwind-logistics.xyz', 'northwind-logistics.xyz', 'q3-leak-review.northwind-logistics.xyz']
```

Besides the apex and wildcard, there's one specific name: `q3-leak-review.northwind-logistics.xyz`. That sounds a lot like an internal page.

## The host is gone

Visiting it now just gets a 404:

```sh
$ curl -s -o /dev/null -w '%{http_code}\n' https://q3-leak-review.northwind-logistics.xyz/
404
```

That fits the tip in the description: "Check what they forgot to take down." The page was taken down, but maybe not before someone archived it.

## The Wayback Machine

Searching the Wayback Machine for the hostname finds a capture:

```text
https://web.archive.org/web/*/q3-leak-review.northwind-logistics.xyz
```

The CDX API shows the same thing from the command line:

```sh
$ curl -s 'https://web.archive.org/cdx/search/cdx?url=q3-leak-review.northwind-logistics.xyz'
xyz,northwind-logistics,q3-leak-review)/ 20260928065514 https://q3-leak-review.northwind-logistics.xyz/ text/html 200 L73N2GVBHEB55JSU5ZWBKTBYB72RZY7Q 3513
```

The snapshot is an internal "Q4 settlement review queue" page. The flag is on the visible "Export reference" line under the heading, and again in an HTML comment at the top of the source:

```html
<!--
  ┌──────────────────────────────────────────────────────────────┐
  │  NWL CLAIMS-OPS — INTERNAL STAGING BUILD. NOT FOR PRODUCTION.  │
  │  TODO(devops): this host was meant to be IP-allowlisted.       │
  │  CYBLTZ2026{ct_l0gs_n3ver_forget}                                  │
  └──────────────────────────────────────────────────────────────┘
-->
```

## Flag

```text
CYBLTZ2026{ct_l0gs_n3ver_forget}
```

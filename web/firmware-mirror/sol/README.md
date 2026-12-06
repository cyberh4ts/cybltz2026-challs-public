# Firmware Mirror Writeup

## Overview

The link opens an old-school directory listing with two files: a `README.txt` and `pablo-eldo-firmware-archive-2009-2026.zip`, listed at 238.2G. The README says downloads are limited to 512 KB/s per connection. That works out to almost six days, and the CTF lasts one afternoon.

We don't want 238 GiB of router firmware anyway. We want the one file the description hints at, the factory config with the support password. So the question is whether we can read one file out of a zip without downloading the zip.

## The server lets us choose which bytes we get

Asking for the headers only shows two useful things:

```sh
$ curl -I http://<CHALLENGE_HOST>:22022/pub/firmware/pablo-eldo-firmware-archive-2009-2026.zip
HTTP/1.1 200 OK
Accept-Ranges: bytes
Content-Length: 255712634560
...
```

`Accept-Ranges: bytes` means the server honours the HTTP `Range` header: we can ask for any slice of the file, such as `Range: bytes=1000-1999`, and get back just those bytes with a `206 Partial Content`. Download managers use this to resume broken downloads, and video players use it to seek.

So we can read any part of the file cheaply. We just need to know which part.

## A zip's table of contents is at the end

Most formats put their header first. Zip puts its index, the **central directory**, at the very end, followed by a small **end of central directory** record (EOCD) that says where the central directory starts and how big it is. The central directory lists every file in the archive with its compressed size and the offset of its data.

That's why tools can list a zip instantly, and why tools like `partialzip` (used to pull single files out of multi-gigabyte iPhone firmware downloads) can grab one file over HTTP.

The archive is bigger than 4 GiB, so it uses ZIP64: the classic EOCD fields are set to `0xFFFFFFFF`, and a ZIP64 locator just before the EOCD points to a ZIP64 EOCD record holding the real 64-bit offset and size.

## Reading the archive remotely

1. Fetch the last 1 KB and find the EOCD (`PK\x05\x06`). Its central-directory offset is `0xFFFFFFFF`, so follow the ZIP64 locator (`PK\x06\x07`) to the ZIP64 EOCD, which gives a central directory of about 650 KB starting about 238 GiB into the file.
2. Fetch the central directory and walk its entries (`PK\x01\x02`). There are 6,913 of them, all `<year>/<model>/<version>/<image>.bin` or `RELEASE_NOTES.txt`, except one:

   ```
   2017/PE-3200/3.1.0/provisioning/factory.cfg
   ```

3. Its central-directory entry gives the offset of its local header, more than 100 GiB into the file. Fetch the 30-byte local header to learn the name and extra-field lengths (the data starts right after them), then fetch the compressed bytes. The compression method is 8 (deflate), so inflate them with `zlib.decompress(data, -15)`:

   ```
   [support]
   admin_user=pe_support
   admin_password=CYBLTZ2026{j4iLbr34k1ng_mY_r0ut3r}
   ```

   The full extracted file is in [`factory.cfg`](factory.cfg).

## The one-liner

Once you know it's possible, ready-made tools do it:

```sh
pip install remotezip
remotezip -l http://<CHALLENGE_HOST>:22022/pub/firmware/pablo-eldo-firmware-archive-2009-2026.zip | grep -v -e '\.bin$' -e RELEASE_NOTES
remotezip http://<CHALLENGE_HOST>:22022/pub/firmware/pablo-eldo-firmware-archive-2009-2026.zip 2017/PE-3200/3.1.0/provisioning/factory.cfg
```

## Why the obvious shortcuts fail

- **Grabbing the end of the file** (`Range: bytes=-1000000`) only gets the central directory, which holds names and offsets, not file contents. The config sits about 134 GiB from the end.
- **Searching raw bytes for the flag** finds nothing: the config is stored deflated, so the flag never appears as plain text in the archive.
- **Downloading and extracting as it streams** would still have to get through about 104 GiB of firmware before reaching the config.

## Flag

```text
CYBLTZ2026{j4iLbr34k1ng_mY_r0ut3r}
```

## Solve Script

[`solve.py`](solve.py) does exactly the steps in "Reading the archive remotely" with the Python standard library, in about a second and under 1 MB of traffic:

```sh
python3 solve.py http://<CHALLENGE_HOST>:22022
```

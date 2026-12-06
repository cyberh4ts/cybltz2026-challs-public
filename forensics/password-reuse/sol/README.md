# password-reuse Writeup

The flag lives in `Users/blitz/Documents/flag_database.kdbx`, a password-protected KeePass database. blitz "never reused a password" — except they did, and recovering it means following that reused password out of Chrome and down through every layer Windows and Chrome wrap it in.

## 1. Open the image

`chal.E01` is an EnCase/EWF image. Mount it and it's a single NTFS volume named `Windows`:

```sh
ewfmount chal.E01 /mnt/ewf
fls -r -p /mnt/ewf/ewf1        # browse the filesystem
```

Poking around `Users/blitz`, two things stand out: `Documents/flag_database.kdbx` (the flag, KeePass KDBX4, password only — confirmed by `AppData/Roaming/KeePass/KeePass.config.xml`), and a Chrome profile with saved logins. The DB's master password isn't written anywhere, so it must be a reused password recoverable from elsewhere on the disk.

## 2. Crack the Windows login (layer 1: NT hash)

The registry hives are under `Windows/System32/config/`. Dump the local hashes and crack blitz's:

```sh
secretsdump.py -sam SAM -system SYSTEM LOCAL
# blitz:1000:...:d6fbf193b8585ab4016bec03fcc9dd68:::
echo d6fbf193b8585ab4016bec03fcc9dd68 > nt.hash
john --format=NT --wordlist=rockyou.txt nt.hash      # -> bluenotes171
```

`bluenotes171` is blitz's Windows password. But it does **not** open the KeePass DB — it's just the key to the next layer.

## 3. Unlock the DPAPI master keys (layer 2)

`bluenotes171` unlocks blitz's user DPAPI master key (`AppData/Roaming/Microsoft/Protect/<SID>/<GUID>`). The machine (SYSTEM) DPAPI master keys come from the registry secrets:

```sh
pypykatz dpapi prekey password <SID> bluenotes171 -o userprekeys
pypykatz dpapi masterkey <user-mk-file> userprekeys -o user.json
pypykatz dpapi prekey registry SYSTEM SAM SECURITY -o sysprekeys
pypykatz dpapi masterkey Windows/System32/Microsoft/Protect/S-1-5-18/<GUID> sysprekeys -o sys.json
```

## 4. Peel Chrome's v20 app-bound encryption (layers 3-5)

Chrome's saved logins (`.../Chrome/User Data/Default/Login Data`) are tagged `v20` — App-Bound Encryption. The AES key that decrypts them is in `Local State → os_crypt.app_bound_encrypted_key`, wrapped like an onion:

1. base64-decode, strip the `APPB` prefix → a **SYSTEM-DPAPI** blob.
2. decrypt it → a **user-DPAPI** blob; decrypt that → an inner structure of `[path-header][key blob]`.
3. the key blob's first byte is a flag selecting the final unwrap. This image uses **flag 3**, the elevation-service path: `flag | encrypted_aes_key(32) | iv(12) | ciphertext(32) | tag(16)`.

For flag 3 the 32-byte `encrypted_aes_key` is decrypted with the NCrypt key **`Google Chromekey1`**. That CNG key is a key file under `ProgramData/Microsoft/Crypto/SystemKeys` (identify it by the `Google Chromekey1` name stored inside it as UTF-16); it is itself a DPAPI blob under SYSTEM, with the fixed NCrypt entropy `xT5rZW5qVVbrvpuA\0`, wrapping a `BCRYPT_KEY_DATA_BLOB` (`KDBM` magic; the 32-byte AES key starts at offset 12). Then:

```
key1 = AES-CBC(ksp_key, iv=0).decrypt(encrypted_aes_key)
key2 = key1 XOR CCF8A1CEC56605B8517552BA1A2D061C03A29E90274FB2FCF59BA4B75C392390
v20_browser_key = AES-256-GCM(key2, iv).decrypt(ciphertext + tag)
```

The public tool `xaitax/Chrome-App-Bound-Encryption-Decryption` (and the offline Python port `runassu/chrome_v20_decryption`) implement exactly this chain; `sol/solve.py` reproduces it offline from the image.

## 5. Recover the reused password (the one gotcha)

With `v20_browser_key`, every saved login decrypts to the **same** passphrase (the reuse): across lichess, notepad, an anime site and a SIT portal, blitz used one password everywhere.

The one trap: Chrome prepends a 32-byte SHA-256 of the origin to **cookie** plaintexts, but **not** to **password** plaintexts. If you reflexively strip 32 bytes (as you would for cookies), you cut the password in half and it won't open the DB. The full decrypted plaintext is the password:

```
L3tt1ngTh3D4ysG0ByL3tt1ngTh3W4t3rH0ldMED0WN
```

— "Letting the days go by / letting the water hold me down" (Talking Heads, _Once in a Lifetime_).

## 6. Open the KeePass DB

```sh
keepassxc-cli ls flag_database.kdbx      # password: the string above
```

The single entry's password field is the flag:

```
CYBLTZ2026{wow_why_are_th3r3_s0_many_encrypt10n_l4yerz}
```

## Running the solver

```sh
python3 sol/solve.py distrib/chal.E01
```

It mounts the image, cracks the NT hash, unlocks every DPAPI master key, derives the v20 key through the flag-3 KSP path, recovers the reused password, and opens the KeePass DB — printing each stage and the flag.

## Challenge boundary

The flag can't be read without the KeePass master, and the master can only come from the reused Chrome password, which can only come from the full v20 app-bound chain. Cracking the SAM alone (a common first instinct) gives a password that deliberately does **not** open the DB, so the challenge forces the whole credential-protection stack.

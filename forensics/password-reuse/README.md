# password-reuse

A disk-image forensics challenge. Players get `chal.E01`, an EnCase/EWF image of a Windows workstation (user `blitz`), and must recover the flag, which lives in a password-protected KeePass database on the desktop user's Documents folder. The intended path chains a handful of Windows credential-protection layers — hence the flag, "wow why are there so many encryption layers".

## Challenge Description

- Category: Forensics
- Difficulty: Hard
- Author: @cane
- Files: `distrib/chal.E01` (an EnCase/EWF image of a pruned Windows install, user `blitz`)

> i've never reused a password in my life bro.
>
> This challenge involves password brute-force that is designed to complete in under a minute.

## How It Works

The image is a pruned Windows install. The flag is stored in `Users/blitz/Documents/flag_database.kdbx` (KeePass KDBX4, password only). The master password is never written down — it has to be recovered by following blitz's reused password out of Chrome's saved logins, which requires peeling Chrome's v20 app-bound encryption all the way down.

## Intended Solve

1. **SAM + SYSTEM → crack blitz's NT hash.** The registry hives are at `Windows/System32/config/`. `blitz`'s hash cracks against rockyou to `bluenotes171`.
2. **Unlock DPAPI master keys.** `bluenotes171` unlocks blitz's user DPAPI master key; the machine (SYSTEM) DPAPI master keys come from the registry secrets (SYSTEM + SAM + SECURITY).
3. **Peel Chrome v20 app-bound encryption.** Chrome's saved logins (`AppData/Local/Google/Chrome/User Data/Default/Login Data`) are `v20`. The app-bound key (`Local State → os_crypt.app_bound_encrypted_key`) is wrapped by SYSTEM DPAPI, then user DPAPI, then — this image's `flag 3` path — by the elevation service's NCrypt key `Google Chromekey1` (a CNG key file under `ProgramData/Microsoft/Crypto/SystemKeys`, plus an XOR constant and an AES-GCM step).
4. **Recover the reused password.** Decrypting any saved login yields the same passphrase for every account — a leetspeak Talking Heads lyric. Note Chrome prepends a 32-byte site hash to **cookies**, not to passwords, so the whole decrypted plaintext is the password.
5. **Open the KeePass DB** with that passphrase → the flag.

Full writeup: [sol/README.md](sol/README.md).

## Rebuilding the Handout

The flag is inside the KeePass DB inside the image, so to change it you rebuild `distrib/chal.E01`:

```sh
# E01 -> raw
ewfexport -u -f raw -t chalraw path/to/chal.E01
# mount read-write, replace the kdbx (keep the SAME master password), unmount
sudo ntfs-3g -o rw,offset=0 chalraw.raw /mnt/x
#   ... edit /mnt/x/Users/blitz/Documents/flag_database.kdbx ...
sudo umount /mnt/x
# raw -> E01 (EnCase 6)
ewfacquire -u -t chal_new -f encase6 -c deflate:best -m fixed -M physical -b 64 -S 2GiB chalraw.raw
```

The KeePass master password is `L3tt1ngTh3D4ysG0ByL3tt1ngTh3W4t3rH0ldMED0WN`.

## Layout

- `distrib/chal.E01`: the handout disk image
- `sol/solve.py`: the solver; runs the whole chain against the image and prints the flag
- `sol/requirements.txt`: Python packages the solver needs
- `sol/README.md`: the writeup

## Deployment

Nothing to deploy; the handout `distrib/chal.E01` is the whole challenge.

To verify the handout, `sol/solve.py` runs the whole chain against the image and prints the flag in about 15 seconds:

```sh
python3 sol/solve.py distrib/chal.E01
```

It needs `ewf-tools`, `sleuthkit`, `john`, and the Python packages in `sol/requirements.txt`, plus rockyou at `/usr/share/dict/rockyou.txt` or `/usr/share/wordlists/rockyou.txt`.

## Flag Configuration

The flag is the `password` field of the single `flag` entry inside `flag_database.kdbx` on the image: `CYBLTZ2026{wow_why_are_th3r3_s0_many_encrypt10n_l4yerz}`. It is baked into the handout image, so changing it means rebuilding `distrib/chal.E01` (see Rebuilding the Handout); keep it in sync with `challenge.yml`.

# Free RAM Cleaner

A memory forensics challenge on a Linux memory dump. The victim ran a fake "RAM cleaner" that encrypted their home folder with AES-128-CBC and wiped the key with `explicit_bzero`. OpenSSL had already expanded the key into its round keys inside the cipher context, and the process is still running when the dump is taken, so `aeskeyfind` recovers the key from the process's heap. The encrypted files and the deleted program only survive in the page cache, so players get both out of RAM with Volatility 3. A quick look at the small, unstripped binary gives the file format.

## Challenge Description

- Category: Forensics
- Difficulty: Medium
- Author: @commit2main
- Files: `distrib/free-ram-cleaner.tar.xz` (55 MB, unpacks to about 1 GB): `memory.lime`, a LiME dump of a Debian 13 VM with 1 GB of RAM, kernel `6.12.118+deb13-cloud-amd64`, and `symbols/linux/debian-6.12.118+deb13-cloud-amd64.json.xz`, the matching Volatility 3 symbol table, built with dwarf2json. There is no disk image.

> my friend downloaded a "free RAM cleaner" from some telegram channel and now all his files end in `.lockd` 💀 IT unplugged the network cable and took a memory dump before shutting it down. the program literally says it wipes the key the moment it's done using it, so the files are gone forever... right?
>
> NOTE: the Volatility 3 symbol table for the dump's kernel is included, so pass `-s symbols` and you won't need to download anything else.

The archive is committed in `distrib/` and uploaded to CTFd through `files:` in `challenge.yml`.

## How It Works

`src/ramclean.c` deletes its own binary from `/tmp` (a tmpfs, so the binary stays in the page cache), generates a random 16-byte key with `RAND_bytes`, calls `EVP_EncryptInit_ex` with AES-128-CBC, then wipes the key with `explicit_bzero`. It walks `$HOME`, and for each file writes `<name>.lockd` containing a random 16-byte IV followed by the CBC ciphertext, and deletes the original. It then drops `README_LOCKD.txt` and waits forever, so the cipher context, which still holds the expanded AES key schedule, is never freed. The first round key of AES-128 is the key itself.

## Intended Solve

1. List processes with `linux.pstree` and find `.ramclean` still running under the user's shell; `linux.bash` shows it was downloaded with `curl` and run.
2. Find the `.lockd` files, the ransom note and `/tmp/.ramclean` with `linux.pagecache.Files`, and dump them with `linux.pagecache.InodePages`.
3. Decompile the unstripped binary to learn the format: IV in the first 16 bytes, then AES-128-CBC ciphertext.
4. Dump the process's memory with `linux.proc.Maps --dump` and run `aeskeyfind` over it; the only 128-bit key is the one.
5. Decrypt `Pictures/flag.png.lockd` with `openssl` and read the flag from the image.

Full writeup: [sol/README.md](sol/README.md).

## Rebuilding the Handout

`src/vm/build.sh <flag>` writes the handout to `distrib/free-ram-cleaner.tar.xz` and its work files to `build/` (ignored by git). It takes about 6 minutes:

1. Compiles `ramclean` in a Debian 13 container, unstripped, so it links against the same OpenSSL as the VM.
2. Boots the Debian 13 cloud image under QEMU/KVM with cloud-init, which installs tmux and builds LiME, unpacks the victim's files into `/home/admin`, then powers off.
3. Boots again, so nothing from setup is left in RAM. As the user `admin`, it types the session into an interactive bash inside tmux, so `linux.bash` can recover the history. The session is `free -h`, reading the Telegram message, `curl`, `chmod`, and running `/tmp/.ramclean`. A local web server answers for `cdn.freeramcleaner.xyz`.
4. Once `ramclean` reports its first pass done, the "incident responder" overwrites free RAM, reads the home folder again, and dumps memory with LiME over TCP to the host. The overwrite stops the deleted plaintext files from surviving in freed pages. It also pushes the kernel to evict the freshly written `.lockd` pages, which is why the folder is read again: that puts them back in the page cache.
5. Downloads Debian's `linux-image-<version>-dbg` package and runs dwarf2json on its `vmlinux` and `System.map`.

The build needs `qemu-system-x86_64` with KVM, `qemu-img`, `xorriso`, Docker, Go, ImageMagick, Python 3, `xz`, `ssh` and passwordless `sudo` (the fake download server listens on port 80). It always uses the newest Debian 13 cloud image, so a rebuild gets whichever kernel is current, and its debug package has to still be on `deb.debian.org`.

## Layout

- `distrib/free-ram-cleaner.tar.xz`: the handout
- `src/ramclean.c`: the fake RAM cleaner
- `src/vm/build.sh`: builds the whole handout from scratch
- `src/vm/make_home.sh`: creates the victim's home folder, with the flag drawn into `Pictures/flag.png`
- `src/vm/fill_free_ram.py`: runs inside the VM before the dump to overwrite freed memory
- `sol/solve.py`: the solver
- `sol/README.md`: the writeup

## Deployment

Nothing to deploy: the handout is a static file served by CTFd.

At 55 MB, 15 teams downloading over the venue Wi-Fi at the same moment is a risk. CTFd serves it from `files:`, but also bring a few USB sticks to the crew desk.

To check the handout before the event, run the solver on the unpacked handout, on Kali or anywhere with Volatility 3 (`pipx install volatility3`), `aeskeyfind` and `openssl`:

```sh
mkdir handout && tar -xJf distrib/free-ram-cleaner.tar.xz -C handout
python sol/solve.py handout recovered
```

It takes about two minutes and decrypts all eleven files into `recovered/`. The flag is in `recovered/Pictures/flag.png`.

## Flag Configuration

The flag is only ever pixels in `Pictures/flag.png` inside the dump. To change it, rebuild and update `challenge.yml`:

```sh
src/vm/build.sh 'CYBLTZ2026{new_flag}'
```

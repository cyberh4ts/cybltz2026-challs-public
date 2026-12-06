import argparse
import glob
import os
import re
import subprocess
import zipfile

FLAG_RE = re.compile(r"CYBLTZ2026\{[^}]+\}")
MAX_UNCOMPRESSED_MB = (
    500  # skip anything that would extract larger than this, likely a zip bomb
)

parser = argparse.ArgumentParser(
    description="Recursively crack and search the nested-zip challenge."
)
parser.add_argument("--zip", required=True, help="Full path to chall.zip")
parser.add_argument(
    "--passwords", required=True, help="Full path to the password wordlist file"
)
parser.add_argument(
    "--out", required=True, help="Full path to a directory to extract into"
)
parser.add_argument(
    "--verbose",
    action="store_true",
    help="Show output from zip2john/john instead of suppressing it",
)
args = parser.parse_args()

run_kwargs = (
    {} if args.verbose else {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
)


def crack(zip_path, hash_path):
    subprocess.run(
        f"zip2john {zip_path} > {hash_path}", check=False, shell=True, **run_kwargs
    )
    subprocess.run(
        f"john --wordlist={args.passwords} {hash_path}",
        check=False,
        shell=True,
        **run_kwargs,
    )
    out = subprocess.run(
        f"john --show {hash_path}",
        check=False,
        shell=True,
        capture_output=True,
        text=True,
    ).stdout
    return out.split(":")[1]


def check_file(path):
    with open(path, errors="ignore") as f:
        content = f.read()
    for match in FLAG_RE.findall(content):
        print(f"{path}: {match}")


def is_safe_archive(zip_path):
    with zipfile.ZipFile(zip_path) as zf:
        total = sum(i.file_size for i in zf.infolist())
        if total > MAX_UNCOMPRESSED_MB * 1024 * 1024:
            print(
                f"[!] Skipping {zip_path} — extracts to {total // (1024 * 1024)}MB, likely a zip bomb"
            )
            return False
        return True


def safe_extract(zip_path, out_dir, password):
    if not is_safe_archive(zip_path):
        return False
    with zipfile.ZipFile(zip_path) as zf:
        zf.extractall(out_dir, pwd=password.encode())
        return True


def go(zip_path, out_dir):
    if not is_safe_archive(zip_path):
        return
    pw = crack(zip_path, os.path.join(args.out, "h.txt"))
    if not safe_extract(zip_path, out_dir, pw):
        return
    for f in glob.glob(f"{out_dir}/*"):
        if os.path.isfile(f) and f.endswith(".zip"):
            go(f, f[:-4])
        elif os.path.isdir(f):
            for sub in glob.glob(f"{f}/*"):
                check_file(sub)
        else:
            check_file(f)


os.makedirs(args.out, exist_ok=True)
go(args.zip, args.out)

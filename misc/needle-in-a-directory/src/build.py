import argparse
import os
import random
import shutil
import string
import subprocess

DECOY_FLAGS = [
    "CYBLTZ2026{N0T_TH3_FLAG!!!}",
    "CYBLTZ2026{fake_flag_here}",
    "CYBLTZ2026{keep_looking}",
    "CYBLTZ2026{almost_but_no}",
    "CYBLTZ2026{decoy_decoy_decoy}",
]

FLAG = "CYBLTZ2026{z1p_b0mbs_R_SC4ry}"


def random_name(n=8):
    return "".join(random.choices(string.ascii_lowercase, k=n))


def random_content(lines=4):
    content_lines = []
    for _ in range(lines):
        if random.random() < 0.15:
            content_lines.append(random.choice(DECOY_FLAGS))
        else:
            content_lines.append(
                "".join(
                    random.choices(
                        string.ascii_letters + string.digits + " ",
                        k=random.randint(20, 60),
                    )
                )
            )
    return "\n".join(content_lines)


def build_tree(path, depth, max_depth, files_per_dir=3, dirs_per_dir=2):
    os.makedirs(path, exist_ok=True)
    for _ in range(files_per_dir):
        with open(os.path.join(path, random_name() + ".txt"), "w") as f:
            f.write(random_content())
    if depth < max_depth:
        for _ in range(dirs_per_dir):
            build_tree(
                os.path.join(path, random_name()),
                depth + 1,
                max_depth,
                files_per_dir,
                dirs_per_dir,
            )


def plant_flag(root, max_depth):
    cur = root
    for _ in range(random.randint(1, max_depth)):
        subdirs = [d for d in os.listdir(cur) if os.path.isdir(os.path.join(cur, d))]
        if not subdirs:
            break
        cur = os.path.join(cur, random.choice(subdirs))
    with open(os.path.join(cur, "notes_" + random_name(4) + ".txt"), "w") as f:
        f.write(f"filler\n{FLAG}\nfiller\n")


def load_wordlist(passwords_path):
    with open(passwords_path, encoding="latin-1") as f:
        lines = [line.strip() for line in f]
    random.shuffle(lines)
    return lines


def zip_with_password(src, zip_path, password):
    if os.path.isdir(src):
        subprocess.run(
            ["zip", "-r", "-P", password, os.path.abspath(zip_path), "."],
            cwd=src,
            check=True,
            stdout=subprocess.DEVNULL,
        )
    else:
        subprocess.run(
            ["zip", "-j", "-P", password, zip_path, src],
            check=True,
            stdout=subprocess.DEVNULL,
        )


def encrypt_recursive(path, wordlist, log):
    for entry in list(os.listdir(path)):
        full = os.path.join(path, entry)
        if os.path.isdir(full):
            encrypt_recursive(full, wordlist, log)
        else:
            pw = wordlist.pop()
            zip_path = full + ".zip"
            zip_with_password(full, zip_path, pw)
            os.remove(full)
            log.append((zip_path, pw))

    pw = wordlist.pop()
    zip_path = path.rstrip("/") + ".zip"
    zip_with_password(path, zip_path, pw)
    shutil.rmtree(path)
    log.append((zip_path, pw))
    return zip_path


def create_zip_bomb(zip_path, password, expanded_size_mb=8192):
    """Creates a small zip that expands to `expanded_size_mb` MB of zeros."""
    raw_path = zip_path.replace(".zip", ".bin")
    with open(raw_path, "wb") as f:
        f.seek(expanded_size_mb * 1024 * 1024 - 1)
        f.write(b"\0")
    subprocess.run(
        ["zip", "-j", "-P", password, zip_path, raw_path],
        check=True,
        stdout=subprocess.DEVNULL,
    )
    os.remove(raw_path)


def build(
    passwords_path,
    output_path,
    work_dir="build/data",
    max_depth=2,
    files_per_dir=3,
    dirs_per_dir=2,
    include_bomb=True,
    bomb_size_mb=8192,
):
    build_tree(work_dir, 0, max_depth, files_per_dir, dirs_per_dir)
    plant_flag(work_dir, max_depth)

    wordlist = load_wordlist(passwords_path)
    log = []

    if include_bomb:
        bomb_pw = wordlist.pop()
        bomb_path = os.path.join(work_dir, "totally_normal_file.zip")
        create_zip_bomb(bomb_path, bomb_pw, expanded_size_mb=bomb_size_mb)
        log.append((bomb_path, bomb_pw))

    final_zip = encrypt_recursive(work_dir, wordlist, log)

    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    os.rename(final_zip, output_path)

    shutil.rmtree(work_dir.split("/")[0], ignore_errors=True)

    print(f"Distribute: {output_path}")
    print(f"Total encrypted archives: {len(log)}")
    return output_path, log


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Build the nested-encrypted-zip challenge."
    )
    parser.add_argument(
        "--passwords", required=True, help="Full path to the password wordlist file"
    )
    parser.add_argument(
        "--output",
        required=True,
        help="Full path to write the final challenge.zip (including filename)",
    )
    parser.add_argument("--max-depth", type=int, default=2, help="Maze depth")
    parser.add_argument(
        "--files-per-dir", type=int, default=3, help="Files per directory"
    )
    parser.add_argument(
        "--dirs-per-dir", type=int, default=2, help="Subdirectories per directory"
    )
    parser.add_argument(
        "--no-bomb", action="store_true", help="Skip planting the zip bomb"
    )
    parser.add_argument(
        "--bomb-size-mb",
        type=int,
        default=8192,
        help="Uncompressed size of the zip bomb in MB",
    )
    args = parser.parse_args()

    build(
        passwords_path=args.passwords,
        output_path=args.output,
        max_depth=args.max_depth,
        files_per_dir=args.files_per_dir,
        dirs_per_dir=args.dirs_per_dir,
        include_bomb=not args.no_bomb,
        bomb_size_mb=args.bomb_size_mb,
    )

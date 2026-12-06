"""End-to-end regression checks against the local Docker service on port 22013."""

from __future__ import annotations

import hashlib
import re
import socket
import struct
import subprocess
import unittest
from pathlib import Path

from solve import elf_symbol, solve


ROOT = Path(__file__).resolve().parents[1]
BINARY = ROOT / "distrib" / "mic_check"
FLAG = re.search(
    r"(?m)^[ \t]*-[ \t]+(CYBLTZ2026\{[^}\r\n]+\})[ \t]*$",
    (ROOT / "challenge.yml").read_text(encoding="utf-8"),
).group(1)


def exchange(*commands: bytes) -> str:
    with socket.create_connection(("127.0.0.1", 22013), timeout=5) as sock:
        sock.settimeout(5)
        banner = sock.recv(4096)
        for command in commands:
            sock.sendall(command + b"\n")
        sock.shutdown(socket.SHUT_WR)
        output = bytearray(banner)
        while True:
            try:
                chunk = sock.recv(4096)
            except ConnectionResetError:
                break  # A direct call through a freed pointer may kill its worker.
            if not chunk:
                break
            output.extend(chunk)
    return output.decode(errors="replace")


class MicCheckReleaseTests(unittest.TestCase):
    def test_release_elf_has_no_embedded_flag(self) -> None:
        blob = BINARY.read_bytes()
        self.assertNotIn(FLAG.encode(), blob)
        self.assertNotIn(b"CYBLTZ2026{", blob)
        self.assertEqual(elf_symbol(BINARY, "encore"), 0x401237)

    def test_hosted_binary_is_exact_public_binary(self) -> None:
        result = subprocess.run(
            [
                "docker",
                "compose",
                "exec",
                "-T",
                "chall",
                "sha256sum",
                "/home/ctf/mic_check",
            ],
            cwd=ROOT,
            check=True,
            text=True,
            capture_output=True,
        )
        self.assertEqual(
            result.stdout.split()[0], hashlib.sha256(BINARY.read_bytes()).hexdigest()
        )

    def test_normal_play_is_not_a_win(self) -> None:
        output = exchange(b"NEW warmup", b"SELECT 0", b"PLAY")
        self.assertIn("playing cue: warmup", output)
        self.assertNotIn(FLAG, output)
        self.assertNotIn("allocation=", output)
        self.assertNotIn("engine_anchor=", output)

    def test_rehearsal_card_plays_label_but_not_authorized_encore(self) -> None:
        output = exchange(b"NEW encore", b"SELECT 0", b"PLAY")
        self.assertIn("playing cue: encore", output)
        self.assertNotIn("Encore authorization accepted.", output)
        self.assertNotIn(FLAG, output)

    def test_free_then_direct_play_is_not_a_win(self) -> None:
        output = exchange(b"NEW warmup", b"SELECT 0", b"DROP 0", b"PLAY")
        self.assertIn("cue dropped", output)
        self.assertNotIn(FLAG, output)

    def test_malformed_label_payloads_do_not_allocate(self) -> None:
        output = exchange(
            b"NEW warmup",
            b"SELECT 0",
            b"DROP 0",
            b"LABEL 40 aa",
            b"LABEL 40 " + b"0" * 79 + b"z",
            b"LABEL 40 " + b"0" * 80 + b"x",
        )
        self.assertEqual(output.count("bad label request"), 3)
        self.assertNotIn(FLAG, output)

    def test_direct_menu_and_label_routes_do_not_win(self) -> None:
        output = exchange(
            b"ENCORE",
            b"NEW encore",
            b"LABEL 40 " + b"00" * 40,
            b"PLAY",
        )
        self.assertIn("unknown command", output)
        self.assertIn("nothing selected", output)
        self.assertNotIn(FLAG, output)

    def test_encore_reads_the_runtime_flag(self) -> None:
        image = subprocess.check_output(
            ["docker", "compose", "images", "-q", "chall"],
            cwd=ROOT,
            text=True,
        ).strip()
        self.assertTrue(image)
        payload = struct.pack("<Q", elf_symbol(BINARY, "encore")) + bytes(32)
        commands = (
            b"NEW warmup\nSELECT 0\nDROP 0\nLABEL 40 "
            + payload.hex().encode()
            + b"\nPLAY\n"
        )
        result = subprocess.run(
            [
                "docker",
                "run",
                "--rm",
                "-i",
                "-e",
                "FLAG=CYBLTZ2026{qa_runtime_only}",
                "--entrypoint",
                "/home/ctf/mic_check",
                image,
            ],
            input=commands,
            check=True,
            capture_output=True,
        )
        self.assertIn(b"CYBLTZ2026{qa_runtime_only}", result.stdout)
        self.assertNotIn(FLAG.encode(), result.stdout)

    def test_canonical_exploit_is_reliable_across_200_workers(self) -> None:
        for attempt in range(200):
            with self.subTest(attempt=attempt):
                self.assertEqual(solve("127.0.0.1", 22013, BINARY), FLAG)


if __name__ == "__main__":
    unittest.main()

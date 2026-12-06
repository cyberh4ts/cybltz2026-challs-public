#!/usr/bin/env python3
"""Infinite GPA Hack solver: decode the base64 blob hack.py would exec, without running it."""

import base64
import re
import sys

path = sys.argv[1] if len(sys.argv) > 1 else "distrib/hack.py"
source = open(path, encoding="utf-8").read()

blob = re.search(r'b64decode\(\s*b"([A-Za-z0-9+/=]+)"', source).group(1)
payload = base64.b64decode(blob).decode()
print(payload)
print(re.search(r"CYBLTZ2026\{[^}]+\}", payload).group())

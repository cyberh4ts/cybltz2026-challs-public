# Snake Writeup

## Overview

We get `snake.pyc`, a compiled Python file run through a custom bytecode obfuscator. The obfuscator pads the code with junk that confuses decompilers, but the real program underneath is small. It descrambles and decrypts a second Python script and `exec`s it. That second script is a flag checker that RC4-encrypts your input and compares it with a constant. RC4 is symmetric, so running the cipher on that constant gives back the flag.

## Which Python?

A `.pyc` only loads in the Python version that wrote it, and the first two bytes of the header give that version's magic number:

```text
$ od -A x -t x1 snake.pyc | head -1
000000 cb 0d 0d 0a 00 00 00 00 2a bc b6 6a 3f 06 00 00
```

`0x0dcb` is 3531, which is Python 3.12's magic number. Any 3.12 interpreter will do (`uv python install 3.12` is the quickest way to get one). After the 16-byte header comes a marshalled code object, which we can load and disassemble without running it:

```python
import dis, marshal, sys

with open(sys.argv[1], "rb") as f:
    f.read(16)  # skip the pyc header
    code = marshal.load(f)
dis.dis(code)
```

## The obfuscation

The disassembly is long, but the same two patterns repeat. Here are the first few lines:

```text
  1           8 LOAD_CONST               0 (0)
             10 LOAD_CONST               1 (None)
             12 IMPORT_NAME              0 (base64)
             14 STORE_NAME               0 (base64)
             16 LOAD_CONST               0 (0)
             18 POP_JUMP_IF_FALSE        7 (to 34)
             20 LOAD_CONST               0 (0)
             22 POP_JUMP_IF_TRUE         5 (to 34)
             24 CHECK_EXC_MATCH
             26 CHECK_EXC_MATCH
             28 UNARY_INVERT
             30 UNARY_INVERT
             32 JUMP_FORWARD             0 (to 34)

  3     >>   34 LOAD_CONST               2 ('RsemjzJxHJR1tOKuh+7B8/9uHa5moVk...')
```

- **Opaque predicates.** `LOAD_CONST 0; POP_JUMP_IF_FALSE` always jumps, so the four instructions after it never run. They're picked to be nonsense on an empty stack (`CHECK_EXC_MATCH`, `GET_AITER`, ...), which is what breaks decompilers. The whole 18-byte block, from the first `LOAD_CONST` to `JUMP_FORWARD 0`, does nothing.
- **Filler.** `NOP; LOAD_CONST 0; POP_TOP` pushes a value and drops it straight away. Sometimes an opaque-predicate block sits between the push and the pop.

The obfuscator inserts these blocks without changing any real instruction, so we can overwrite them with `NOP`s (opcode `0x09`) and the remaining instructions stay at the same offsets. In 3.12, `LOAD_CONST` is `0x64`, `POP_JUMP_IF_FALSE`/`TRUE` are `0x72`/`0x73`, `JUMP_FORWARD` is `0x6e` and `POP_TOP` is `0x01`, so a couple of byte regexes are enough:

```python
JUNK = re.compile(
    rb"\x64.\x72\x07\x64.\x73\x05.{8}\x6e\x00", re.S
)  # opaque-predicate block
FILLER = re.compile(rb"\x64.(?:\x09\x00)*\x01\x00", re.S)  # LOAD_CONST; POP_TOP


def clean(code):
    raw = code.co_code
    for pat in (JUNK, FILLER):
        raw = pat.sub(lambda m: b"\x09\x00" * (len(m.group()) // 2), raw)
    consts = tuple(clean(c) if hasattr(c, "co_code") else c for c in code.co_consts)
    return code.replace(co_code=raw, co_consts=consts)
```

Disassembling the cleaned code with the `NOP`s hidden leaves the real module. It's trimmed a little here (`PUSH_NULL`s and the code-object constants are left out):

```text
   12 IMPORT_NAME            base64
   14 STORE_NAME             base64
   34 LOAD_CONST             'RsemjzJxHJR1tOKuh+7B8/9uHa5moVkHAVu8xawIY09y3Cp3fllhKcc5M0+J...'
   54 STORE_NAME             s
   56 LOAD_CONST             'da39a3ee5e6b4b0d3255bfef95601890afd80709'
   76 STORE_NAME             q
   80 MAKE_FUNCTION          0
   88 STORE_NAME             _0x5f3759df_0x7c2a4b8e
   92 MAKE_FUNCTION          0
  112 STORE_NAME             _0x8b7c6a5d_0x4e3d2c1b
  134 LOAD_NAME              exec
  138 LOAD_NAME              _0x8b7c6a5d_0x4e3d2c1b
  142 LOAD_NAME              base64
  150 LOAD_ATTR              b64decode
  172 LOAD_NAME              _0x5f3759df_0x7c2a4b8e
  198 LOAD_NAME              s
  206 CALL                   1
  214 LOAD_ATTR              NULL|self + encode
  234 CALL                   0
  266 CALL                   1
  292 LOAD_NAME              bytes
  300 LOAD_ATTR              NULL|self + fromhex
  398 LOAD_NAME              q
  400 CALL                   1
  408 CALL                   2
  416 CALL                   1
```

You don't strictly need the cleaner. Reading the raw `dis` output and skipping every block that starts with `LOAD_CONST 0; POP_JUMP_IF_FALSE` works too. The cleaner just makes it shorter.

## Stage 1: the loader

Reading the stack from the calls back, the module does:

```python
exec(
    _0x8b7c6a5d_0x4e3d2c1b(
        base64.b64decode(_0x5f3759df_0x7c2a4b8e(s).encode()), bytes.fromhex(q)
    )
)
```

The two helpers are short after cleaning. `_0x5f3759df_0x7c2a4b8e` turns the string into a list, then for `i in range(0, len - 1, 2)` swaps items `i` and `i+1` (the `SWAP 2` / `STORE_SUBSCR` pair) and joins it back. It swaps adjacent characters, which explains why the blob ends in `=M` rather than `M=`. `_0x8b7c6a5d_0x4e3d2c1b` builds `bytearray(data[i] ^ key[i % len(key)] ...)`, a repeating-key XOR. The key `q` is `da39a3ee...`, the SHA-1 of the empty string, decoded from hex.

We can undo all of that ourselves and print the hidden script instead of `exec`ing it:

```python
chars = list(s)
for i in range(0, len(chars) - 1, 2):
    chars[i], chars[i + 1] = chars[i + 1], chars[i]
blob = base64.b64decode("".join(chars))
key = bytes.fromhex(q)
print(bytes(b ^ key[i % len(key)] for i, b in enumerate(blob)).decode())
```

## Stage 2: the flag checker

```python
k = b"opcodeopcodeopco"


def enc(key: bytes, data: bytes) -> bytes:
    S = list(range(256))
    j = 0
    for i in range(256):
        j = (j + S[i] + key[i % len(key)]) % 256
        S[i], S[j] = S[j], S[i]

    i = j = 0
    out = bytearray()
    for byte in data:
        i = (i + 1) % 256
        j = (j + S[i]) % 256
        S[i], S[j] = S[j], S[i]

        k = S[(S[i] + S[j]) % 256]
        out.append(byte ^ k)

    return bytes(out)


a = input("flag > ")
b = enc(k, a.encode())

if b.hex() == "6b71030aee4b9241454b681386778f3a615b660d0d2f47f4":
    print("correct!")
else:
    print("false!")
```

`enc` is plain RC4: the key schedule followed by the keystream generator. RC4 XORs the data with a keystream that depends only on the key, so encrypting the ciphertext again with the same key gives back the plaintext:

```python
>>> enc(b"opcodeopcodeopco", bytes.fromhex("6b71030aee4b9241454b681386778f3a615b660d0d2f47f4"))
b'CYBLTZ2026{s1mplyth000n}'
```

## Flag

```text
CYBLTZ2026{s1mplyth000n}
```

## Solve script

`solve.py` loads the code object, undoes stage 1, prints the stage 2 source, then RC4-decrypts the target. It needs Python 3.12 so `marshal` can read the file:

```sh
uv run --python 3.12 sol/solve.py distrib/snake.pyc
```

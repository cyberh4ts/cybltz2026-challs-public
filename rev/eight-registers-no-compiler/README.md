# Eight Registers, No Compiler

A tiny custom bytecode format (`EVMC`) with no interpreter supplied. Two sample images with documented behaviour let players recover the four-byte instruction layout and the five opcodes (load immediate, add modulo 256, xor, output, halt). Emulating `courier.vm` on eight byte-sized registers prints the flag; none of its immediates are printable and every output byte depends on both arithmetic opcodes, so the flag cannot be read off statically.

## Challenge Description

Category: Reverse Engineering

A compiler vanished, leaving an eight-register interpreter and a courier program. Work out what the program says.

The handout is three EVMC bytecode images: two samples with known behaviour and `courier.vm`.

- `hello.vm` output: `HI`
- `math.vm` final visible registers: `r0=250 r1=11 r2=5 r3=14`

## Files

- `distrib/hello.vm`: sample image that prints `HI`
- `distrib/math.vm`: sample image that only leaves values in registers
- `distrib/courier.vm`: the program to recover

No live service is required. The sample behaviours above are published in the CTFd challenge description.

## Flag Configuration

The flag is baked into `distrib/courier.vm`. To change it, regenerate the handout and update `challenge.yml` to match:

```sh
python src/generate.py --flag 'CYBLTZ2026{31gh7_r3G5_0n3_v01c3}'
python sol/solve.py
```

Generation is deterministic and needs only the Python standard library. Run the unit tests with `python -m unittest test_distraction` from `src/`.

## Hints

- Group `hello.vm` after its magic into four-byte instructions; use its known output to identify load and output opcodes.
- Use `math.vm` to confirm arithmetic, then emulate eight byte registers with modulo-256 results while running `courier.vm`.

## Author

Anonymous

# The Lift Only Goes Sideways

A lift controller's firmware hides its transition table as an XOR-encoded, CRC-checked `LIFTST8` table inside a small Windows PE image. The image is a per-frame handler, not a program that consumes the supplied log. Reverse the decoder and handler, then replay the CAN frames from the log yourself, carrying the controller state from one frame to the next. Other IDs and unmatched presses do not change the state. Translate accepted transition labels with the maintenance card to recover the flag.

## Challenge Description

Category: Reverse Engineering

The firmware image contains a per-frame CAN handler, not a player for the supplied log. Reverse its transition logic, replay the captured frames from the controller's zero-initialized state, and recover the maintenance message from the emitted labels.

## Files

- `distrib/controller_firmware.bin`: controller image (PE32+ x86-64) holding the `LIFTST8` state table
- `distrib/lift_can.log`: timestamped CAN trace (hex arbitration IDs, 8-byte payloads)
- `distrib/maintenance_card.txt`: label → character card for the `LIFTST8` table

No live service is required. The controller starts in state `0`; its current state is held in persistent zero-initialized storage between frame-handler calls. The PE entry routine demonstrates one frame callback, while the challenge requires replaying the separate trace.

## Flag Configuration

The flag is baked into the state table, CAN log and card. To change it (it must be exactly 34 ASCII characters), regenerate the handout and update `challenge.yml` to match:

```sh
python src/generate.py --flag 'CYBLTZ2026{51d3w4yS_57473_m4ch1n3}'
python sol/solve.py
```

Generation is deterministic. The firmware build needs LLVM `clang` and `lld-link` (on PATH, or set `LLVM_BIN`). Different LLVM versions emit slightly different code bytes and the `/brepro` timestamp around the same embedded table, so the committed `controller_firmware.bin` is only reproduced byte-for-byte by the same toolchain; the text handouts and the embedded table are always identical. Run the unit tests with `python -m unittest test_distraction` from `src/` (they do not need LLVM).

## Hints

- In Cutter, trace the current-state byte into the frame handler and find where an accepted next state is retained. The printed maintenance card does not reveal transition order.
- Treat the handler as one transition per frame. Start at state 0; replay log rows in order, processing only CAN ID `0x321` with payload byte 0 as the button mask. On a match, carry `next_state` forward and record its label; otherwise keep the state. Validate the table CRC, then translate the labels with the card.

## Author

Anonymous

# Mic Check, One, Two, Free

## Challenge Description

Category: Pwn

The rehearsal console has no encore menu option. Find a way to reach the encore using the supplied binary.

Connect: `nc <CHALLENGE_HOST> 22013`

Rehearsal protocol:

```
NEW <label>          Create a cue and print its numeric ID.
SELECT <id>          Select a cue for playback.
DROP <id>            Remove a cue from the active table.
LABEL <size> <hex>   Store <size> bytes of historical label data (exactly two hex digits per byte).
PLAY                 Play the selected cue.
QUIT                 End the rehearsal.
```

The supplied ELF is the same non-PIE build used by the service; symbols are retained. A rehearsal card beside the console reads `NEW encore`, `SELECT 0`, `PLAY` — an ordinary cue-label playback sequence. Console output, not the word printed on the card, determines whether encore authorization occurred.

## Files

- `distrib/mic_check`: the non-PIE, non-stripped x86-64 ELF the service runs

## Hints

- Trace the selected cue after `DROP`: does `SELECT` retain a pointer to storage that has already been freed?
- Compare `LABEL` allocation sizes with the freed cue structure, then arrange replacement bytes before invoking `PLAY`.

## Flag Configuration

The flag is set in `compose.yaml` (`FLAG`); keep it in sync with `challenge.yml`. The binary reads the flag only from the runtime `FLAG` environment variable; there is no flag in the source or the handout binary. To run it:

```sh
docker compose up --build -d
```

## Author

Anonymous

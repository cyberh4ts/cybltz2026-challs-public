# Heap Karaoke 2AM

## Challenge Description

Category: Pwn

The karaoke machine judges every uploaded WAV before it enters the midnight queue. Submit a track that earns an encore.

The service prints a `length> ` prompt: send the decimal byte length of your WAV, a newline, then exactly that many raw bytes.

Connect: `nc <CHALLENGE_HOST> 22014`

## Files

- `distrib/karaoke`: the stripped x86-64 ELF the service runs
- `distrib/sample_good.wav`: an accepted track (passes the score gate; carries a non-flag warmup canary)
- `distrib/sample_bad.wav`: audio that fails the score gate
- `distrib/sample_near_miss.wav`: good audio with a cue one sample off the beat grid
- `distrib/sample_false_encore.wav`: a scored track whose `enco` guard byte is wrong

## Flag Configuration

The flag is set in `compose.yaml` (`FLAG`); keep it in sync with `challenge.yml`. The binary reads the flag only from the runtime `FLAG` environment variable; there is no flag in the source or the handout binary.

## Running the Service

```sh
docker compose up --build -d
```

The service listens on TCP `22014`. One shared instance serves all players; each connection is handled by its own bounded, disposable process.

## Hints

- Compare valid and rejected RIFF samples in a hex editor; scoring depends on metadata structure, not just playable audio.
- After passing the score gate, follow metadata replacement through free and reallocation; the `enco` fields must match the resulting state.

## Author

Anonymous

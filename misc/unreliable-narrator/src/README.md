# Unreliable Narrator — Organizer Notes

Two separately scored, offline forensics challenges sharing one EPUB.
Participants use an EPUB reader, archive extractor, text editor and desktop
browser. No participant scripts or external cipher tools are required.

## Challenge listings

### Part 1: Unreliable Narrator

A narrator drinks at a bar called the ePUB while the paperback he is reading
keeps changing on him. The collector's printing contains something the
ordinary edition left out. Find what the printer was trying to say.

### Part 2: The Collector's Edition

The printer has spoken, but the collector left a different secret among the
annotations. Not everything kept belongs in the answer. Recover the second
flag from the collector's edition.

Part 2 is a selection and ordering puzzle; no font changes are needed. Both answers use the
`CYBLTZ2026{...}` format. Each part has its own flag and should be registered as
its own challenge in the competition platform. Both listings should attach
`distrib/unreliable-narrator.epub`. Platform configuration is not included here.

## Build and verify (organizers only)

Requires Python 3.10 or newer. Run these commands from the repository root:

```sh
python -m pip install -r requirements.txt
python src/build.py
python sol/solve.py
```

From `src/`, `python build.py` also works. Absolute script paths work from any
working directory. Only publication resources and container metadata are
packaged; the scripts, base font and organizer settings stay out of the EPUB.

## Flags and difficulty (spoilers)

Set both flags in `src/tools/puzzle.py`, then rebuild and validate.

- Part 1 flag: `CYBLTZ2026{ERRATA_IN_THE_MARGIN}`.
  Its body supports uppercase letters and underscores.
- Part 2 flag: `CYBLTZ2026{FGFIBCKJJMOADITIKXBBZYVRPVTJXV}`.
  Use an opaque uppercase-letter body of at least 24 characters, with a length
  divisible by six. Avoid meaningful phrases that make ordering guessable.

Part 1 puts its entire encoded flag in `printer.xhtml`. The stylesheet declares
an unused Narrator font. Applying it reveals that flag directly.

Part 2 has ten equally sized readable annotation fragments. Six are selected by
`linear="no"` in the collector's spine; two are linear spine entries (one uses
the default, one explicit `yes`); two exist only in the manifest. All annotations
look alike. Their numbers, link order and manifest order do not give the answer.
The generator derives the six real fragment positions from the collector's
spine and fills the rest with deterministic decoys. Read the fragments directly;
the chosen six in spine order form the second flag body.

The colophon provides a literary hint, without an assembly recipe or flag.
The font is unencrypted so extracted pages work offline. In Part 1, normal
viewing, copying, and inspecting the XHTML expose encoded text. There is no
visible font switch. Part 2 fragments are ordinary text in both the rendered
pages and their source files.

This is a discovery puzzle, not strong cryptography: font analysis and
substitution solving remain alternative approaches.

## Validation

The organizer solver checks packaging, XML, links, manifest/spine references,
Part 1 font mapping and encoded defaults, readable Part 2 fragments, fragment lengths, selection and order, distinct
flags, and absence of plaintext flags in packaged text files. It recovers both
flags from the EPUB alone. See `sol/README.md` for a manual walkthrough.

Browser rendering and EPUB-reader compatibility have not been verified across
readers; the automated validator is not a full EPUB conformance check.

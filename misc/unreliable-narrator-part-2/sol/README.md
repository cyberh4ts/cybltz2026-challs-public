# Unreliable Narrator: The Collector's Edition Writeup

## Overview

This uses the same EPUB as [Part 1](../../unreliable-narrator/sol/README.md). The collector's edition carries ten annotation pages, each with a five-letter fragment. Only six of them belong in the flag, and the book's own spine says which ones and in what order: the pages marked `linear="no"`.

## Finding the annotations

Unzip the EPUB (it's a ZIP archive) and look at `META-INF/container.xml`. Besides the normal `EPUB/main.opf`, it points at a second package, `EPUB/alternate.opf`, the "Collector's Edition". Part 1 is the `printer.xhtml` page in that edition; the same page ends with links to ten loose annotations:

```html
<p>Loose annotations: <a href="../notes/note1.xhtml">1</a>, <a href="../notes/note2.xhtml">2</a>, ... <a href="../notes/note10.xhtml">10</a>.</p>
```

Every annotation looks the same apart from its fragment. `note7.xhtml`, for example:

```html
<h2>Collector's Annotation</h2>
<p>This correction appears only in surviving copies of the collector's printing.</p>
<p><code class="flag-fragment">FGFIB</code></p>
```

Dumping all ten:

```sh
$ grep -o 'flag-fragment">[A-Z]*' book/EPUB/notes/*.xhtml | sort
book/EPUB/notes/note1.xhtml:flag-fragment">ZYVRP
book/EPUB/notes/note10.xhtml:flag-fragment">OADIT
book/EPUB/notes/note2.xhtml:flag-fragment">CKJJM
book/EPUB/notes/note3.xhtml:flag-fragment">DNNWC
book/EPUB/notes/note4.xhtml:flag-fragment">IKXBB
book/EPUB/notes/note5.xhtml:flag-fragment">FPOUO
book/EPUB/notes/note6.xhtml:flag-fragment">STTPG
book/EPUB/notes/note7.xhtml:flag-fragment">FGFIB
book/EPUB/notes/note8.xhtml:flag-fragment">PCVLV
book/EPUB/notes/note9.xhtml:flag-fragment">VTJXV
```

The fragments are plain text this time, so no font trick is needed. They're random letters, though, so we can't tell the right selection or order from meaning alone, and pasting all ten in note order doesn't work.

## The colophon

Right under the annotation links, the printer's page also links a colophon (`assets/colophon.txt`):

```text
I numbered the notes to remember them. That was my first mistake.
The catalogue remembers everything I kept. The binding remembers where it belonged.
What I walked past still travels with me.
```

Read with an EPUB package in mind:

- "I numbered the notes ... my first mistake": the note numbers are not the order.
- "The catalogue remembers everything I kept": the **manifest** lists every file, including ones that don't belong.
- "The binding remembers where it belonged": the **spine** is the reading order, so it gives the real order.
- "What I walked past still travels with me": pages in the spine that the normal reading flow skips. In EPUB, that's `linear="no"`.

## Reading the spine

Here's the spine of `alternate.opf`:

```xml
<spine>
    <itemref idref="ch1"/>
    <itemref idref="note05"/>
    <itemref idref="note07" linear="no"/>
    <itemref idref="ch2"/>
    <itemref idref="note02" linear="no"/>
    <itemref idref="note10" linear="no"/>
    <itemref idref="note08" linear="yes"/>
    <itemref idref="note04" linear="no"/>
    <itemref idref="note01" linear="no"/>
    <itemref idref="note09" linear="no"/>
    <itemref idref="collector-note" linear="no"/>
</spine>
```

Keeping only the annotations with `linear="no"`, in spine order, gives `note07, note02, note10, note04, note01, note09`. The rest are decoys:

- `note05` has no `linear` attribute, so it's linear by default.
- `note08` says `linear="yes"` explicitly.
- `note03` and `note06` are in the manifest but not in the spine at all.
- `collector-note` is also non-linear, but it's the Part 1 page, not an annotation.

The manifest maps each ID to its file (`note07` → `notes/note7.xhtml`, and so on):

| Spine ID | File                 | Fragment |
| -------- | -------------------- | -------- |
| `note07` | `notes/note7.xhtml`  | `FGFIB`  |
| `note02` | `notes/note2.xhtml`  | `CKJJM`  |
| `note10` | `notes/note10.xhtml` | `OADIT`  |
| `note04` | `notes/note4.xhtml`  | `IKXBB`  |
| `note01` | `notes/note1.xhtml`  | `ZYVRP`  |
| `note09` | `notes/note9.xhtml`  | `VTJXV`  |

Joined without spaces and wrapped in the flag format, that's the flag.

## Flag

```text
CYBLTZ2026{FGFIBCKJJMOADITIKXBBZYVRPVTJXV}
```

## Solve script

`solve.py` uses only the standard library. It reads the spine of `alternate.opf`, keeps the non-linear annotations and joins their fragments:

```sh
$ python3 solve.py unreliable-narrator.epub
note07  notes/note7.xhtml   FGFIB
note02  notes/note2.xhtml   CKJJM
note10  notes/note10.xhtml  OADIT
note04  notes/note4.xhtml   IKXBB
note01  notes/note1.xhtml   ZYVRP
note09  notes/note9.xhtml   VTJXV
CYBLTZ2026{FGFIBCKJJMOADITIKXBBZYVRPVTJXV}
```

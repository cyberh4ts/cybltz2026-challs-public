# Unreliable Narrator Writeup

## Overview

We get an EPUB. The story itself is short, but its last page hints that the copy we were handed isn't the only printing. An EPUB is just a ZIP archive, and inside it there's a second "collector's edition" with a page of gibberish. The stylesheet declares a font that nothing uses; applying it to the gibberish turns it into the flag.

## Opening the book

Reading it in an EPUB reader gives two chapters about a narrator drinking at a bar called the ePUB while the paperback he's reading keeps changing on him. The end of chapter 2 is the nudge, a line he finds written in the margin of the last page:

> _This is not the only printing. Look at what the printer left out of yours._

The challenge description says the same thing ("the copy I was handed isn't the only printing"), so the reader is only showing us part of the file. An EPUB is a ZIP, so we can list and extract it directly:

```sh
$ unzip -l unreliable-narrator.epub
  Length      Date    Time    Name
---------  ---------- -----   ----
       20  2026-10-11 09:26   mimetype
     2951  2026-10-03 14:04   EPUB/alternate.opf
      195  2026-10-03 14:04   EPUB/assets/colophon.txt
      397  2026-10-03 14:04   EPUB/css/book.css
   380724  2026-10-11 09:26   EPUB/fonts/narrator.ttf
     1368  2026-10-03 14:04   EPUB/main.opf
      436  2026-10-03 14:04   EPUB/nav.xhtml
      483  2026-10-11 09:26   EPUB/notes/note1.xhtml
      ...
      483  2026-10-11 09:26   EPUB/notes/note9.xhtml
     2011  2026-10-11 09:20   EPUB/text/chapter01.xhtml
     2326  2026-10-11 09:26   EPUB/text/chapter02.xhtml
     1095  2026-10-11 09:26   EPUB/text/printer.xhtml
      423  2026-10-03 14:04   META-INF/container.xml
---------                     -------
   396776                     21 files
$ unzip -q unreliable-narrator.epub -d book
```

There's a lot more in here than two chapters: a font, ten notes, a colophon and a `printer.xhtml` page.

## The collector's printing

`META-INF/container.xml` tells a reader where the book's package file is. This one lists two:

```xml
<rootfile full-path="EPUB/main.opf" media-type="application/oebps-package+xml"/>
<rootfile full-path="EPUB/alternate.opf" media-type="application/oebps-package+xml"/>
```

Readers open the first one, `main.opf`, which only has the two chapters. `alternate.opf` is titled "The Unreliable Narrator - Collector's Edition" and its manifest adds the notes, the colophon and this entry:

```xml
<item id="collector-note" href="text/printer.xhtml" media-type="application/xhtml+xml"/>
```

## The printer's page

`EPUB/text/printer.xhtml` has a line about memory, then a boxed string that looks almost like a flag:

```html
<p>I remember the shape of the words more clearly than the words themselves.</p>
<p class="narrator-clue">
    PRNUFT2026{CMMHFH_OQ_FIC_DHMAOQ}
</p>
```

`PRNUFT2026{...}` has the shape of `CYBLTZ2026{...}` with the letters swapped, so it's a substitution. "The shape of the words" suggests the answer is in how the letters are drawn, not in the text itself. Looking at `EPUB/css/book.css`, a font called `Narrator` is declared but never applied; the clue box is set to plain `serif`:

```css
@font-face {
	font-family: "Narrator";
	src: url("../fonts/narrator.ttf");
}

.narrator-clue {
	font-family: serif;
	padding: 1em;
	border: 1px solid currentColor;
}
```

## Applying the font

Open `book/EPUB/text/printer.xhtml` in a desktop browser (keep the extracted folders in place so the relative font path works). Right-click the boxed text, choose **Inspect**, select `<p class="narrator-clue">` and change its `font-family` in the Styles/Rules panel to:

```css
font-family: "Narrator", serif;
```

The Narrator font draws each code point as a different letter, so the box now reads:

```text
CYBLTZ2026{ERRATA_IN_THE_MARGIN}
```

The page source still says `PRNUFT2026{...}`; only the rendering changed.

## Flag

```text
CYBLTZ2026{ERRATA_IN_THE_MARGIN}
```

## Solve script

`solve.py` does the same thing without a browser: it reads the Narrator font's character map with `fontTools` (the remapped glyphs kept their original letter names), translates the clue, and also checks the EPUB's structure. It prints the flags for both parts:

```sh
$ pip install fonttools
$ python3 solve.py unreliable-narrator.epub
Part 1: CYBLTZ2026{ERRATA_IN_THE_MARGIN}
Part 2: CYBLTZ2026{FGFIBCKJJMOADITIKXBBZYVRPVTJXV}
EPUB integrity, references, font clue, and solution: PASS
```

The ten notes in the collector's edition belong to [Part 2](../../unreliable-narrator-part-2/sol/README.md).

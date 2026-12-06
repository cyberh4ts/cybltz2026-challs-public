# Roam Logs

A zip of ten JPEGs, each carrying a "roam log" in its EXIF `UserComment`. Every log holds a short run of keys which, traced in order on a QWERTY keyboard, draws one letter. Read in image order, the ten letters spell the flag word, which is also the lead for [Follow the Roam](../../osint/follow-the-roam/README.md).

## Challenge Description

Category: Forensics

Ten images were recovered from somewhere in the Land of Dawn. At first glance they seem like ordinary pictures, but a roamer always leaves a trail behind.

Look beyond what can be seen and recover the hidden logs. The contents may not make much sense at first, but remember: every route leaves a mark. Follow each route carefully and piece together what was left behind.

Flag format: `CYBLTZ2026{WORD}`, uppercase with no spaces, e.g. `CYBLTZ2026{EXAMPLE}`

## Files

- `distrib/roam-logs.zip`: the handout, holding `img1.jpg` to `img10.jpg`
- `src/img1.jpg` to `src/img10.jpg`: the ten source images (1280x591 JPEGs, each with one EXIF `UserComment`)

No live service is required.

## Flag Configuration

The flag word is drawn by the key sequences stored in the images' `UserComment` fields, and it is also the username players search for in Follow the Roam. Changing it means rewriting all ten comments in `src/` (for example `exiftool -UserComment='Log 01/10 // QAZXC // ...' img1.jpg`), rebuilding the handout, updating `challenge.yml`, and renaming the accounts used by the second part.

Rebuild the handout from `src/` after any change to the images:

```sh
rm -f ../distrib/roam-logs.zip
zip -X ../distrib/roam-logs.zip img1.jpg img2.jpg img3.jpg img4.jpg img5.jpg img6.jpg img7.jpg img8.jpg img9.jpg img10.jpg
```

## Hints

- nil

## Author

Anonymous

# Roam Logs Writeup

## Overview

We get `roam-logs.zip`, which unpacks to ten JPEGs, `img1.jpg` to `img10.jpg`. Nothing is hidden in the pixels. Each file has a comment in its EXIF metadata containing a short run of letters, and each run is a path across a QWERTY keyboard that draws one letter of the flag.

## Finding the logs

The description says to look beyond what can be seen, so check the metadata first. With ExifTool that is `exiftool -UserComment img*.jpg`. Plain `strings` shows the same text, because the comment is stored as ASCII:

```sh
unzip -q roam-logs.zip
strings -n 8 img?.jpg img10.jpg | grep 'Log '
```

```text
Roam Log 01/10 // QAZXC // Every route leaves a mark.
Log 02/10 // ZSEDCSD // The order was not chosen by accident.
Log 03/10 // RGYGB // Follow where the movement leads.
Log 04/10 // TGBNM // The turns matter as much as the destination.
Log 05/10 // CFTGBFG // A strange path can still have a familiar shape.
Log 06/10 // VFRTYHGFB // Start from the beginning. Do not skip the bends.
Log 07/10 // WSXCVFRE // Some patterns are easier seen than read.
Log 08/10 // BHUJMHJ // What matters is what the route leaves behind.
Log 09/10 // XDRFTGB // Nine routes. One destination.
Log 10/10 // YTRFGHNBV // Every journey has one final turn.
```

Every image has one numbered log with a string of capital letters in the middle.

## Reading the routes

The strings are not words and do not decode with any common cipher. The notes around them keep talking about routes, turns, bends and shapes that are "easier seen than read". The letters in each string are also always neighbours on a keyboard, so treat each string as a path and trace it on a QWERTY layout:

```text
Q W E R T Y U I O P
 A S D F G H J K L
  Z X C V B N M
```

Take the first one, `QAZXC`. Q, A and Z run straight down the left edge, then X and C continue to the right along the bottom row. That is an `L`.

The second, `ZSEDCSD`, climbs from Z through S to E, comes back down through D to C, then goes back to S and across to D for the crossbar. That is an `A`.

Doing the same for all ten:

| Image | Route       | Shape                                                    | Letter |
| ----- | ----------- | -------------------------------------------------------- | ------ |
| 1     | `QAZXC`     | down the left, then right along the bottom               | L      |
| 2     | `ZSEDCSD`   | up to a peak, down again, then a crossbar                | A      |
| 3     | `RGYGB`     | two arms meeting at G, then a stem down                  | Y      |
| 4     | `TGBNM`     | down, then right along the bottom                        | L      |
| 5     | `CFTGBFG`   | up to a peak, down again, then a crossbar                | A      |
| 6     | `VFRTYHGFB` | stem up, loop across the top and back, then a leg down   | R      |
| 7     | `WSXCVFRE`  | a closed loop                                            | O      |
| 8     | `BHUJMHJ`   | up to a peak, down again, then a crossbar                | A      |
| 9     | `XDRFTGB`   | up, down, up, down                                       | M      |
| 10    | `YTRFGHNBV` | left along the top, across the middle, back along bottom | S      |

In image order the letters read `LAYLAROAMS`.

## Flag

```text
CYBLTZ2026{LAYLAROAMS}
```

The word itself, `laylaroams`, is the starting point for [Follow the Roam](../../../osint/follow-the-roam/sol/README.md).

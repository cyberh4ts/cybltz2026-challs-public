# Follow the Roam Writeup

## Overview

[Roam Logs](../../../forensics/roam-logs/sol/README.md) ended with the word `LAYLAROAMS`. Here it is a username. The same handle exists on Instagram and on YouTube, and each account holds one half of the flag.

## The moment: Instagram

"Captured in a moment" suggests a photo, so start with photo platforms. Searching for the handle finds an Instagram profile at `https://www.instagram.com/laylaroams/`.

The profile has a set of posts made to look like archived Mobile Legends match records. Open them one by one and read the captions. The post titled "Match Archive #07" has the first half of the flag in its caption:

```text
CYBLTZ2026{T1GrE4l_
```

The same caption says the rest was caught in motion and is something to watch, not a still image. That points at video.

## The motion: YouTube

The handle is also taken on YouTube. If the channel does not come up in search, go straight to `https://www.youtube.com/@laylaroams`. The channel is called LaylaRoams and has three gameplay videos:

- Layla but I can't aim
- minotaur but constantly being carried
- Layla gameplay but the audio is just me weeping in a dark room

The one that matters is "Layla but I can't aim" (`https://www.youtube.com/watch?v=2QlgH98RMys`). At about 10:18, small text appears for a second or two in the bottom-right corner of the screen, next to the in-game attack button. Pause there, or step through frame by frame with the `,` and `.` keys, and read it:

```text
P4qU1t0}
```

## Flag

Join the two halves:

```text
CYBLTZ2026{T1GrE4l_P4qU1t0}
```

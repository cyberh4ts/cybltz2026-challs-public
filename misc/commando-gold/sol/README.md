# Commando Gold Writeup

## Overview

The description promises an in-house ELISS machine for IPPT practice and asks us not to move, adjust or hack the laptop. The machine is a laptop showing its own webcam picture in greyscale with "90 push-ups in 60 seconds" over it. Get into position in front of it, hold still, and a countdown starts.

90 push-ups in a minute is 1.5 every second for the whole minute. Fit people manage 40 to 60, and the "world record" videos that claim far more are mostly tiny half-bends. Since we can't touch the laptop, the real question is what the machine actually counts, and whether something other than us can do it.

## Watching the coach

The screen gives most of it away. When someone steps in front of the camera, a thin grey outline is drawn over their body and their arms are picked out in blue, so a pose model (a program that finds a person's joints in a picture) is tracking them, and it only cares about the arms. A few quick experiments fill in the rest:

- Standing up and bending your arms counts nothing; the screen says "Get down into position." The body has to be roughly horizontal.
- Small bounces at the top count nothing. The elbow has to straighten fully, bend past about a right angle, and straighten again. Underneath, that is an elbow angle of 145° or more, then 110° or less, then 145° again.
- Every full bend that meets those two rules counts, however fast, and there is no check that the "person" is a person.

So the machine counts arm bends on anything that looks like a body lying down. A video of someone doing push-ups looks exactly like that.

## Finding a video

Side-on videos work best. From the front, the elbows bend towards the camera and the angle it sees barely changes. [100 Push ups in a row, no rest](https://www.youtube.com/watch?v=GkAxhH4L84Q) is ideal: a fixed side-on shot of one man doing 100 full-depth push-ups against a plain wall.

At normal speed he does about 40 a minute, so it has to be sped up. YouTube's speed menu stops at 2×, which gives only about 66 in the best minute, short of 90. He is also fastest at the start and slows down later. So we take his first 20 push-ups (0:07 to 0:36 in the video), loop them, and play the result at 3×:

```sh
$ yt-dlp -f 'bv*[height<=720][ext=mp4]' -o pushups.mp4 'https://www.youtube.com/watch?v=GkAxhH4L84Q'
$ ffmpeg -ss 7.03 -to 36.53 -i pushups.mp4 -an first20.mp4
$ ffmpeg -stream_loop 15 -i first20.mp4 -an -vf 'setpts=PTS/3,fps=30' -t 80 pushups-3x.mp4
```

That is about 123 push-ups a minute, comfortably over 1.5 a second. Faster is not better: at 4× each push-up lasts only a handful of camera frames, and the machine starts missing bends.

No tools on hand? On a laptop, open the video in Chrome or Edge, run `document.querySelector('video').playbackRate = 3` in the developer console (F12), and seek to 0:07. Hold that screen up instead. The 3× trick alone is enough; looping the start only adds margin.

## Getting the flag

Copy `pushups-3x.mp4` to a phone, play it fullscreen in landscape, and hold it 20 to 40 cm from the webcam so the man fills most of the picture. When his arms light up blue, hold the phone still for a moment and the countdown starts by itself (or press Start with the touchpad). Keep the phone steady.

The count climbs past 1.5 a second and the run ends the moment it reaches 90, about 45 seconds in. The screen turns gold, says "Passed", and asks us to check that no other team can see it, then cover the camera. Covering the webcam with a hand replaces the picture with the flag; moving the hand away hides it again. When we're done, End session hands the machine to the next team.

The machine trusts the camera completely. It never asks whether what it sees is real, only whether it moves like a push-up.

## Other ways in

- **Lie down and pump your arms.** Lie on your back side-on to the camera with your upper arms pointing at the ceiling, and bend and straighten your elbows as fast as you can (the "skull crusher" motion). The body is horizontal and each pump is a full bend, with nothing to lift. Keep the bend across the camera's view; if the elbows flare out towards the camera, as in a bench press, the angle it sees hardly changes.
- **Any other side-on video**, as long as the push-ups are full depth and played fast enough to beat 1.5 a second. Shallow "record" videos fail even at full speed: the "Most Push-Ups in 1 MINUTE" record video scores 13, because the elbows barely bend.
- **A puppet or a cut-out with a jointed arm.** This works if the pose model believes it is a person, which is less reliable than a video of a real one.
- **Real push-ups.** Possible in principle, for very few people.

## Flag

```text
CYBLTZ2026{c0mm4nd0_g0ld_n0_sw34t}
```

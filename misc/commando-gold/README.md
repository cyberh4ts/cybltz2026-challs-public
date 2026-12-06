# Commando Gold

A finals-only physical challenge. A laptop in the hall runs a push-up station: the webcam watches you, a pose model counts push-ups, and 90 in 60 seconds reveals the flag. The description pitches it as an in-house ELISS machine (the electronic push-up counter used at IPPT). Players who can't find it ask the crew where it is.

Nobody does 90 real push-ups in a minute, and the station is easy to fool on purpose. A rep is just the elbow going straight, bent, straight while the body isn't upright. It never checks depth, pace, or whether there's a real person in front of it. See [the writeup](sol/README.md) for the ways to beat it.

## Challenge Description

- Category: Misc
- Difficulty: Easy
- Author: @commit2main
- Files: None. Players walk up to the station.

> Raise your hands if your reservist is coming up soon 🙋‍♂️ Well good for you, we developed an in-house ELISS machine so you can start prepping for IPPT 😃 No $500 if you get gold here but... there might be another reward!
>
> NOTE: Please ask our crew for the location of the machine if you can't find it. Also, no moving, adjusting, or hacking of the laptop please!! You are meant to solve the challenge by reaching the goal 🫡

## How It Works

1. The screen shows the target and asks players to get into position, side-on to the camera. Holding a push-up position for 1.5 seconds starts a 3-second countdown, or players can press Start with the touchpad for a 5-second countdown.
2. For up to 60 seconds the station counts reps, with a sound for each one, the camera image with the tracked arm drawn over it, the time left, and a bar showing progress against the pace needed. The run ends as soon as the count reaches 90.
3. Under 90 when the minute is up, the result stays up for 8 seconds and the station resets. On reaching 90, players have 60 seconds to cover the webcam with a hand; the flag shows only while the camera is covered and hides again when the hand moves. The screen asks them to check no other team can see first. An End session button (touchpad) resets the station early once they have the flag.

The flag never leaves the server process unless a run has passed and the camera is covered.

## Intended Solve

1. Watch what the station tracks: a rep is the elbow at 145° or more, then 110° or less, then 145° again, while the body is roughly horizontal, with no check on pace or that it is a real person.
2. Take a side-on video of full-depth push-ups, loop the fastest stretch and speed it up to about 3× (or set the browser's `playbackRate` to 3), so it beats 1.5 push-ups a second.
3. Hold the video up to the webcam on a phone until the count reaches 90, then cover the camera with a hand to show the flag.

Full writeup: [sol/README.md](sol/README.md).

## Layout

- `src/station/station.py`: server: webcam, pose model, flow, and the screen on `http://127.0.0.1:8090`.
- `src/station/counter.py`: what counts as a rep. Thresholds are at the top.
- `src/station/game.py`: waiting, countdown, the minute, result. Timings are at the top.
- `src/station/cover.py`: when the camera counts as covered.
- `src/station/web/`: the kiosk screen (plain HTML, CSS and JavaScript, fonts bundled, no internet needed). Sounds are generated in the browser.
- `src/station/analyse.py`: runs a recorded clip through the counter offline, for tuning.
- `src/station/flag.txt`: the flag the station shows. Keep it in sync with `challenge.yml`.
- `src/station/setup.bat`, `start.bat`, `stop.bat`, `run-station.bat`: Windows setup and launcher.
- `.gitattributes`: keeps the `.bat` files in CRLF line endings.
- `sol/`: writeup.

## Deployment

### Setting up the station laptop (Windows)

The station needs Python 3.12 and about 300 MB of packages; `uv` handles both. Do this once, with internet:

1. Install uv: open PowerShell and run `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"`, then open a new terminal. (Skip this if `uv.exe` is already in the station folder.)
2. Copy `misc/commando-gold/src/station/` to the laptop, for example to `C:\commando-gold\station`.
3. Double-click `setup.bat`. It installs Python and the packages, downloads the pose model (`pose_landmarker_lite.task`, 5.5 MB) and checks its hash.
4. Double-click `start.bat`. It starts the server in the background with no window (restarting it if it ever exits; output goes to `station.log`) and opens the screen fullscreen in Edge kiosk mode with sound allowed. Running `start.bat` again only reopens the screen.
5. To stop everything, run `stop.bat`. To leave kiosk mode but keep the server running, press Alt+F4 on a keyboard.

On the day:

- Power settings: never sleep, never turn off the screen, and do nothing when the lid is closed. Plug the laptop in and turn the volume up.
- Close any other app that uses the camera (Teams, Zoom, Camera). If the camera is busy the screen says so and keeps retrying.
- If the image is the wrong way round or the wrong camera, pass `--no-mirror` or `--camera 1` to `start.bat`.
- Keep players on the station screen: Edge's kiosk mode doesn't stop touchpad gestures, and from the desktop anyone could open `flag.txt`. In Settings > Devices > Touchpad, set the three- and four-finger swipes and taps to "Nothing", and turn on "Automatically hide the taskbar". This isn't a full lockdown; it closes the obvious route.

### Placing the laptop

Players can't move the laptop, so where you put it decides how the station plays. Put it **on the floor or a low box**, with the webcam about 2 m from a mat laid out **side-on** to the camera, so a person doing push-ups fits in frame from head to feet. Point it at a plain wall rather than a walkway, so passers-by don't get picked up. Tape around the laptop helps it stay where you put it.

### Checking it on the real laptop

With the station running, press Alt+F4 to leave the kiosk screen and open `http://127.0.0.1:8090/?debug` in a normal Edge window. It shows the frame rate, elbow angle, and the camera numbers in the corner. Run `start.bat` again when you're done. To try different settings, run `stop.bat` first, then `start.bat` with the new options.

- Frame rate (`fps`) should be 20 or more. The station asks the webcam for 640x360, where built-in webcams manage 30 fps. If `camera_fps` is low, the webcam is the limit: try more light, or another size such as `--width 640 --height 480`. If `pose_ms` is above about 50, the CPU is the limit: plug the laptop in and try `--process-width 480`.
- Check the cover detection, both ways. `flat` is the share of the picture with no detail in it; at 0.8 or more (`--cover-share`) the camera counts as covered.
  - Cover the camera with a hand, loosely as a player would, and check `covered` turns `true`. It counts a hand that lets some light through, and the grey "camera off" screen some laptops show (ThinkPads do when the camera key or shutter is used). If it doesn't turn `true`, lower `--cover-share` (for example 0.7) or raise `--cover-detail` (default 10).
  - Then step out of frame and check `covered` stays `false` with nobody in view. A plain wall filling most of the picture can look featureless; if `flat` gets near 0.8, angle the laptop to take in more of the floor or the mat, or raise `--cover-share`.
- Do a few real push-ups and try the solves in the writeup under the hall's lighting.

### Testing without a webcam

Any video works as a stand-in for the camera, which is how this was built:

```sh
cd src/station
uv sync
uv run pytest tests                              # rep counting and flag gating
uv run python analyse.py clip.mp4 --speed 2      # what the coach counts at 2x replay
uv run python station.py --source clip.mp4       # the full station, looping the clip
```

MediaPipe is pinned to 0.10.35, the version tested on Windows and Linux. `pose.py` stops MediaPipe from loading the `sounddevice` audio library: on Linux desktops with PipeWire it starts a realtime audio thread that can get the station killed with SIGKILL, and the station doesn't use audio from Python anyway.

## Flag Configuration

The flag lives in two places: `src/station/flag.txt`, which the station reads and shows, and `flags` in `challenge.yml`. To rotate it, change both, copy the new `flag.txt` to the station folder on the laptop, and restart the station (`stop.bat`, then `start.bat`), since it reads the file once at startup. `station.py --flag-file <path>` points it at a different file. The writeup's `## Flag` section also quotes it.

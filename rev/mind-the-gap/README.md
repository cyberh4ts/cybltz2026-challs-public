# Please mind the platform gap.

A minimal Unity (Mono) 3D platformer: a winding course of 1000 small pads, then the goal platform. Every jump needs 70-86% of the player's maximum reach, so the course is beatable (the autopilot in `sol/plugin/BotPlugin.cs` clears it), but one fall sends you back to the very start. Intended solve: mod the running game (BepInEx + UnityExplorer).

## Challenge Description

- Category: Reverse Engineering
- Difficulty: Easy
- Author: @commit2main
- Files: `distrib/mind-the-gap-windows.zip` (the Windows build of the game), `distrib/mind-the-gap-linux.zip` (the Linux build)

> I got tired of making Roblox obbies so i decided to try to make one in Unity instead, can you playtest it for me please no discord scam virus I swear 🙂

## How It Works

The flag is ~500 yellow bars that are only created when the player gets within 8 m of the goal centre. Each bar endpoint is stored in the local space of one link in a chain of 12 nested, rotated, unevenly scaled transforms, so only Unity's own transform hierarchy turns the stored numbers back into positions. Nothing about the flag is in the scene, the flag string never ships, and the decode cannot be copied out of the DLL and run without Unity.

Everything is created from code at startup (`Game.cs`, `Player.cs`, `Flag.cs`); the scene file is empty apart from a camera and light. `Game.Update()` calls `Flag.Reveal()` once the player is within `revealRadius` of `Game.goal`, and the `Player` fields (`spawn`, `moveSpeed`, `gravity` and so on) are public and unchecked.

## Intended Solve

1. Spot the Mono build (`MindTheGap_Data/Managed/Assembly-CSharp.dll`) and decompile it with dnSpy or ILSpy: the flag is only created by `Flag.Reveal()` once the player is within 8 m of the goal.
2. Install BepInEx 5 and UnityExplorer into the game folder, start the game and open UnityExplorer's C# console with F7.
3. Point the player's `spawn` at `Game.Instance.goal` and call `Respawn()`; the bars appear on the goal pad, spelling out the flag.

Full writeup: [sol/README.md](sol/README.md).

## Rebuilding the Handout

You need Unity 2022.3 LTS with "Windows Build Support (Mono)" and an activated licence (sign in to Unity Hub once), plus `uv` and `zip`.

```sh
./src/build.sh
```

## Layout

- `src/gen_flag.py`: rasterises the flag into plain bars (`src/bars.txt`, a build input that is not shipped).
- `src/unity/`: the Unity project (`Assets/Game.cs`, `Assets/Player.cs`, `Assets/Flag.cs`). `Editor/Builder.cs` encodes the bars into `Assets/Resources/flag.bytes` and builds.
- `src/build.sh`: regenerates the flag data, builds Windows + Linux players headlessly and zips them into `distrib/`.
- `sol/`: writeup, a ready-modded Linux build (`mind-the-gap-linux-modded.zip`), and the autopilot BepInEx plugin (`plugin/BotPlugin.cs`).

## Deployment

Nothing to deploy; the handout is the two zips in `distrib/`.

## Flag Configuration

Change `FLAG` in `src/gen_flag.py` (and in `challenge.yml`), then rebuild with `./src/build.sh`.

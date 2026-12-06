# Please mind the platform gap. Writeup

## Overview

We get a small Unity game. You spawn on a grey pad, a trail of small floating pads winds off into the distance, and the HUD shows how far away the goal is: about four kilometres. The goal is a green platform at the end of the trail, 1001 jumps away, with no checkpoints.

Playing it for a minute confirms the catch. No single jump is hard, but the moment you miss one you are back at the very start. The course can be beaten by hand, but nobody wants to chain 1001 clean jumps, so the real question is how to skip it.

## Looking inside

The game folder contains `MindTheGap_Data/Managed/Assembly-CSharp.dll`. That file only exists in Unity games built with the Mono backend, which means all the game logic is plain .NET and decompiles back to readable C#. Opening it in dnSpy or ILSpy shows three small classes:

- `Player` has public fields `moveSpeed`, `jumpSpeed`, `gravity`, `fallLimit` and `spawn`, and a `Respawn()` method that puts you back at `spawn`.
- `Game` builds the course at startup and keeps every pad in `platforms`. `Game.goal` is the top of the final green pad, and `Game.Instance` is a static handle to the whole thing. Its `Update()` is the interesting part:

  ```csharp
  if (!flag.revealed && Vector3.Distance(player.transform.position, goal) < revealRadius)
      flag.Reveal();
  ```

- `Flag.Reveal()` is what actually creates the flag. It reads a blob of numbers from a bundled asset and spawns a few hundred yellow bars from them.

So the flag is not sitting at the end waiting to be looked at. It does not exist at all until the player gets within 8 m of the goal, or until something calls `Reveal()`.

## Modding the game

Mono Unity games are easy to mod at runtime. The standard tools are:

- **BepInEx 5** (x64), a loader that injects into the game when it starts. Unzip it into the game folder and run the game once so it sets itself up.
- **UnityExplorer** (the BepInEx 5 Mono build), a plugin that adds an in-game inspector and a C# console. Unzip it into the `BepInEx` folder.

Start the game again and press F7. UnityExplorer's window appears on top of the game, and its C# Console tab runs code against the live objects.

## Getting the flag

The simplest route is to make the game think we arrived. `Respawn()` moves the player to `spawn`, so we point `spawn` at the goal and respawn:

```csharp
var p = Game.Instance.player;
p.spawn = Game.Instance.goal + UnityEngine.Vector3.up * 2f;
p.Respawn();
```

We land on the green pad, the distance check in `Game.Update()` passes, and the yellow bars appear a few metres ahead, spelling out the flag. If you do not see them, turn around; they sit on the far side of the pad.

One thing that trips people up: setting `player.transform.position` directly looks like it should work, but the player moves through a `CharacterController`, which overwrites the position on the next frame. Going through `Respawn()` avoids that because it switches the controller off while it moves you.

## Other ways in

Because the fields are public and nothing is checked, almost any cheat works:

- Change the physics and just run the course: `Game.Instance.player.moveSpeed = 60f;` and `Game.Instance.player.gravity = -2f;`.
- Bring the goal to you with `Game.Instance.revealRadius = 1e6f;`, then use UnityExplorer's freecam to fly over and read the flag.
- Call `Game.Instance.flag.Reveal();` yourself and freecam to it.
- Patch `Assembly-CSharp.dll` in dnSpy instead of modding at runtime, for example setting `platformCount` to 0 so the goal is the first jump.

## What about static analysis?

It is tempting to skip the game entirely and decode the flag data offline, but it is a lot more work than the mod. The stored numbers are not world positions. `Reveal()` first builds a chain of 12 nested transforms, each with a random offset, rotation and uneven scale, and every bar endpoint is stored relative to one of them. The only thing that turns those back into positions is `Transform.TransformPoint`, which lives in Unity's native engine, not in the DLL.

A static solve would mean pulling the blob out of `resources.assets`, porting Mono's seeded `System.Random`, and reimplementing Unity's rotation order and nested transform maths exactly. Three lines in a console is the better deal.

## Flag

```text
CYBLTZ2026{w4sd_c4nt_s4v3_y4_h3r3}
```

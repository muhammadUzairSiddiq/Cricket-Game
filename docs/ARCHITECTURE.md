# Architecture

Written from the code on 2026-12-26. File paths are relative to `Assets/Scripts/`.

## Startup

`Gameplay/BowlingGameBootstrap.cs` runs after a scene loads. If the scene has a `BowlingController` and no
`BowlingSession`, it creates `[BOWLING GAME SYSTEMS]` with:

| Component | Job |
|---|---|
| `BowlingSession` | Hub: input, permissions, stats, over tracking, events for the HUD |
| `EnvironmentDirector` | Sky, sun, pitch and outfield materials, post-processing |
| `CameraViewManager` | Seven camera views, including the automatic TV-style one |
| `GameAudio` | Synthesised sounds (bat, stumps, crowd) |
| `MatchManager` | Runs every match: rules, computer players, scoring, rewards |
| `MatchHud` | Portrait match screen; parts appear only when needed |
| `MenuUI` | Main menu: Home, Career, Modes, Team, Settings |

The scene itself holds the older layer: `BowlingController`, `DeliverySystem`, `GameStateMachine` and its
states, `SpeedController`, `TargetDragger`, the wickets and the cameras.

## Match layer

The older bowling system still bowls every ball. `Match/MatchManager` sits on top of it:

| File | Job |
|---|---|
| `Match/MatchTypes` | `MatchConfig` (one object describes any mode), innings and result data |
| `Match/MatchManager` | Coroutine per match: aim, run-up, live ball, contact, scoring, result |
| `Match/ShotModel` | Timing error to grade, ball speed and angle. Same code for player and computer |
| `Match/FieldSim` | Works out the whole ball path, then boundary, catch or runs, at the moment of contact |
| `Match/FieldingTeam` | Fielders and keeper: play back what `FieldSim` decided |
| `Match/Actor` | Moves a body without clips: recorded walk, jog and run cycles (`Resources/Motion/cycles.txt`, made by `Tools/Blender/move_cycles.py`) and posed standing. `Own` 1 = Actor has the body, 0 = its clips |
| `Match/Crew` | Umpires and their signals, non-striker, running between the wickets |
| `Match/Replay` | Records the last 7 s of the people, stumps and ball, plays them back slowly |
| `Match/AiBrain` | Computer batter and bowler choices |
| `Match/Barriers` | Walls, rings, moving gate; tested against the ball path, not with colliders |
| `Match/MatchCamera` | Menu, three batting views, broadcast cameras after a hit, cinematic angles (`Shoot`). `MatchCamera.Eye` is the camera on screen. Suspends `CameraViewManager` while active |
| `Batting/BattingInput` | Swipe and drag to shot |
| `Batting/BatsmanRig` | Plays the shot clip so the bat meets the ball. Prefab: `Resources/Players/Batsman` |
| `Meta/PlayerCatalog` | Batters, bowlers, powers, prices, opposition teams |
| `Meta/LevelCatalog` | Quick tasks, barrier tasks, 40 career levels, other modes |
| `Meta/SaveSystem` | Coins, XP, cards, stars. JSON in PlayerPrefs key `cg_save_v1` |

How it takes control of the old loop:

- `BowlingSession.ExternalFlow` stops the aiming countdown and the old keyboard shortcuts.
- `BowlingState.ExternalFinish` replaces the 5 s and 8 s timers: the ball ends when the match says so.
- `SpeedController.LockAt` sets the pace for a computer bowler.
- `DeliveryPhysics.MovementFactor` scales swing and turn from the player card and the meter.
- While the player bats, time runs slower from release to contact so a fast ball takes about 0.8-1.1 s.

To add a task or level, add a line to `LevelCatalog`. To add a player, add a line to `PlayerCatalog`.
`MatchManager.Bot = true` makes the game play itself, which is how it is tested.

## Game loop

```
IntroCam --3 s--> PitchCam --pace locked--> CameraFollow --bowl--> Bowling --+
                   ^   |                                                     |
                   |   +--15 s timeout--> Failed --3 s or P--> (PitchCam)    |
                   +---------------------------------------------------------+
```

- **IntroCam** spawns the selected bowler.
- **PitchCam** lets the player drag the target and lock the pace. The timer pauses while a menu is open.
- **CameraFollow** waits for the bowl input.
- **Bowling** ends 5 s after the bowler reaches the stop trigger, or after 8 s as a failsafe.

Durations are the values saved in `Gameplay.unity`; code defaults differ (for example 3 s for the post-bowl delay).
States live in `Core/GameStateMachine/GameplayStates/`. The new state is entered before the old one exits, so
there is always an active camera.

## One delivery, step by step

1. `BowlingSession.RequestBowl` switches to `Bowling` and calls `AnimationTester.TriggerBowling`.
2. The clip's animation event calls `PlayerAnimationController.OnBallReleased`. The ball is created and bowled
   in that same frame, so it leaves from the hand.
3. `BowlingController.BowlCurrentBall` raises `BowlerEvents.OnBallReleased` and calls `BallFlight.Bowl`.
4. `Ball/BallFlight` works out the whole delivery at once, 240 steps a second, with `DeliveryPhysics.Trajectory`:
   gravity, drag, Magnus force from the spin, late swing, then `Pitched` for the bounce (friction, spin, seam, cracks).
5. `BallFlight` moves the ball along that stored path. No Rigidbody forces and no ball colliders are used before the hit,
   so anything can ask where the ball will be: `At(t)`, `VelocityAt(t)`, `TimeAt(along)`, `BounceAt`.
6. When the path reaches the stumps, `BallFlight` breaks the wicket itself. `Deflect` changes the path after an edge or a pad.
7. `BallWicketCollision` / `WicketBreakingSystem` break the stumps and raise `OnWicketBroken`.
8. On leaving `Bowling`, `BowlingSession.FinalizeDelivery` records the ball and updates the over.

Consequence: swing and spin strengths on the `*Delivery` components do nothing. Tune `DeliveryPhysics` and `MatchConditions` instead.

## Scale

`PitchGeometry` measures the distance between the wickets and sets `Unit` = scene units per real metre
(length / 20.12). Speed, gravity, drag and camera distances are multiplied by it. The fallback when no pitch
can be resolved is 8.77 / 20.12, from the original short pitch.

## Tuning

| What | Where |
|---|---|
| Pace range per style | `DeliveryPhysics.Get` (pace 130-154, medium 120-140, spin 74-98 km/h) |
| Swing and drift | `DeliveryPhysics.SwingMetres` and `SpinOf`, `MatchConditions.SwingFactor` |
| Bounce, seam, turn, cracks | `MatchConditions.CurrentSurface` (Standard, Green, Dusty, Flat) |
| Ball lifetime, max bounces | `Assets/Prefab/BallSettings.asset` |
| Spawn points per bowler | `bowlerSpawnMappings` on `BowlingController` in the scene |
| Deliveries per bowler | `BowlerProfile` on each bowler prefab |
| Display names | `BowlerRoster` |

Pitch and weather choices persist in PlayerPrefs (`cg_pitch`, `cg_weather`).

## Controls

Match: drag anywhere on the pitch to aim, tap BOWL to stop the meter. Batting: drag sideways before release to
move, swipe to hit (longer = loft), tap to block. Space also bowls; Esc or Android Back pauses.

The keys below belong to the old practice mode and are off while `ExternalFlow` is set.

| Key | Action |
|---|---|
| Mouse / touch drag | Move the landing target |
| P, Space, Enter | Lock pace, then bowl |
| Tab | Switch bowling side |
| 1-4 | Choose delivery |
| C | Next camera view |
| B | Bowler menu |
| G / W | Cycle pitch / weather |
| H | Controls overlay |
| Esc | Pause / close menu |

## Events

`Core/BowlerEvents.cs` (static, low level): `OnBowlerReady`, `OnBowlerStopFollow`, `OnNextBallReady`,
`OnBallReleased`, `OnWicketBroken`.

`BowlingSession` (for UI): `SetupChanged`, `DeliveryCompleted`, `OverCompleted`, `WicketHit`, `StateChanged`.

## Editor tools

| Menu | Purpose |
|---|---|
| Cricket Game / Environment / Bake Environment Textures | Regenerates `Assets/Resources/CricketEnv` |
| Cricket Game / Environment / Install HD Stadium | Builds materials and places the stadium model |
| Cricket Game / Pitch / Preview, Apply Regulation Length Fix | Stretches the pitch to 20.12 m |
| Cricket Game / Players / Install Shots | After a new export from `Tools/Blender/shots_v2/export_unity.py`: gives the clips to all batters |
| Cricket Game / Debug / Dump Scene Geometry | Writes `Logs/SceneGeometry.txt` |

## Feel of batting and bowling (2026-12-27)

- **Batting:** `BatsmanRig.Calibrate` measures the sweet spot of every clip on that player's own body when he appears.
  `Choose` takes the clip and the exact contact time that fit the stored ball path best, and the arms cover the small rest.
  If the ball is out of reach, `PlayShot` returns the gap and the ball is missed or edged.
- **Impact:** `ShotModel.Resolve` works out the hit from bat speed, ball speed, distance from the sweet spot, bat face angle (timing)
  and the round edge of the blade. The name on the screen comes from the clip that was played (`NameOf`).
- **Time:** `MatchManager.EaseTime` changes the time scale smoothly; there is no freeze or teleport at contact.
- **Shot choice** also depends on ball height: nothing above 0.95 m is driven along the ground or swept.
- **Bowling:** the meter sets the pace. A second tap during the run-up (`TapRelease`) sets swing, turn and accuracy; the ideal moment is 0.10 s before release.
  `BowlerAnimationPolish.ReleaseIn` gives the time left, from the clip's `OnBallReleased` event.
- New clips follow `docs/design/CLIP_CONTRACT.md`.

## Stadium and bowling actions (2026-12-27)

- **Stadium:** `Tools/Blender/out/stadium` -> menu "Cricket Game > Environment > Install Stadium V2" -> `Resources/StadiumV2/Stadium.prefab`, placed in the scene as `Stadium V2`.
  One shader, `Cricket/Stadium`. `StadiumDirector` sets day, overcast and night light, draws grass near the camera, moves the crowd, and lights the wickets only when broken.
  The old `Cricket Ground HD` stays in the scene, switched off.
- **Bowling actions:** `Tools/Blender/out/anims/bowl_*.fbx` -> menu "Cricket Game > Players > Import Bowling Actions" -> `Resources/Bowling/bowl_*.asset`.
  `PlayerCard.Action` names the action; `BowlerAnimationPolish.UseAction` puts it on the body and moves the start of the run-up so the ball leaves at the popping crease.

## Players' own bodies, bats and balls

- `PlayerBodyImporter` (menu "Cricket Game > Players > Import Player Bodies") turns `Tools/Blender/out/players/<id>.fbx` and its texture
  folder into `Resources/Bowlers/bowl_<id>.prefab`: the scripts of the old bowling prefab with the new skeleton, skin and kit.
  `MatchManager` sets `PlayerBody.Current` before a bowler is spawned; without a body the old prefab is used. Menu portraits use the same prefab.
- `GearInstaller` (menu "Import Bats and Balls") fills `Resources/Gear`: one bat mesh with 8 looks, one ball mesh with 4. `GearLook` puts them
  on the batter and on every ball (red by day, white at night, worn from the 9th over). `BatCatalog` holds powers and prices, `SaveData.Bat` the choice.
- `StadiumScreen` draws the live score on the big screens, only when the score changes.
- "Install Stadium V2" runs all of these imports.

# Cricket Game Prototype

A mobile cricket game in Unity, portrait first, landscape too (Android first, iOS too). The player bats and bowls through a career,
quick matches, chase tasks and six-hitting obstacle tasks, and unlocks players with levels and coins.

- **Engine:** Unity 6000.7.1f1, URP 17.7.0 (upgraded from 6000.0.80f1; see `docs/STATUS.md`)
- **Main scene:** `Assets/Scenes/Gameplay.unity`. Any other scene belongs to a third-party sample.
- **Input:** old `UnityEngine.Input` API in all gameplay code; Active Input Handling is "Both".
  The scene's EventSystem uses the Input System UI module.

Read next: `docs/ARCHITECTURE.md` (how a ball is bowled, who owns what) and `docs/STATUS.md`
(upgrade notes, known issues, open decisions), and
`docs/design/REFERENCE_GAME.md` (reference game and design targets), and
`docs/design/ROSTER_PLAN.md` (players, base models, teams, modes), `docs/design/PERFORMANCE.md` (phone budgets), `docs/design/MOTION_PLAN.md` (whose movement each player uses, shot list, quality gate), `docs/design/CLIP_CONTRACT.md` (clip names, format).

## Where things are

| Path | Contents |
|---|---|
| `Assets/Scripts/Gameplay/` | Session hub, bootstrap, pitch geometry, match conditions, environment |
| `Assets/Scripts/Match/` | Match rules, shots, fielding, computer players, barriers, match camera, body movement (`Actor`), umpires and running (`Crew`), replays |
| `Assets/Scripts/Batting/` | Swipe input and the batsman |
| `Assets/Scripts/Meta/` | Players, levels, save data |
| `Assets/Scripts/Audio/` | Sounds made in code |
| `Assets/Scripts/Bowling/` | `BowlingController`, `DeliveryPhysics`, target, speed, side markers |
| `Assets/Scripts/Bowling/Deliveries/` | `DeliverySystem` and the delivery types |
| `Assets/Scripts/Bowler/` | `PlayerAnimationController` (ball release event), `BowlerProfile`, `BowlerRoster` |
| `Assets/Scripts/Ball/` | `BallFlight` (the ball's whole path until it is hit), settings, visuals |
| `Assets/Scripts/Cameras/` | `CameraViewManager`, `BowlerFollowCamera` |
| `Assets/Scripts/Core/` | State machine and its states, `BowlerEvents`, graphics managers |
| `Assets/Scripts/UI/` | `MenuUI`, `MatchHud`, `UiKit`. Built entirely in code at 1080 x 1920. `BowlingHUD`, `PaceMeterUI` and `ConditionsPanelUI` are the old landscape HUD, no longer created |
| `Assets/Scripts/WicketBreaking/` | Stumps and bails |
| `Assets/Scripts/Editor/` | "Cricket Game" menu tools: texture baking, stadium install, pitch length |
| `Assets/MODELS/Animations/Scripts/AnimationTester.cs` | Drives the bowler's Animator. Also live code |
| `Assets/Prefab/BOWLERS/` | The 7 bowler prefabs |
| `Assets/Prefab/BallSettings.asset` | Ball tuning (`BallSettingsSO`) |
| `Tools/Blender/` | Scripts that generate the stadium model and the batsman with all his shots |

Not our code, do not edit: `Assets/Hovl Studio`, `Assets/Others/TextMesh Pro`.

## Rules for changing code

- There are no asmdefs or tests. Everything compiles into `Assembly-CSharp` and `Assembly-CSharp-Editor`.
- `[BOWLING GAME SYSTEMS]` is created at runtime by `BowlingGameBootstrap`; it is not in the scene.
- `MatchManager` runs the game. New modes go in `LevelCatalog`, new players in `PlayerCatalog`; UI must work at 9:16 to 9:21,
  upright and on its side (`UiKit.Wide`; `MatchHud.Layout`, `MenuUI.Layout`).
- New input goes in `MatchHud`, `MenuUI` or `BattingInput`. Older handlers must check
  `GameplayInputGate.ManagedBySession`, or a key fires twice.
- Express distances and speeds through `PitchGeometry.Unit` / `DeliveryPhysics.SceneSpeed`, never as raw metres.
- Speed values are "speed units": x10 = km/h (`BowlingSession.KmhPerSpeedUnit`).
- State names are strings: `IntroCam`, `PitchCam`, `CameraFollow`, `Bowling`, `Failed`.
- Renaming a bowler prefab breaks its display name in `BowlerRoster`.
- Unity 6000.7 APIs: use `GetEntityId()` (type `EntityId`, not `int`), `FindAnyObjectByType`, and
  `FindObjectsByType` without `FindObjectsSortMode`. `GetInstanceID()` is a compile error.
- Move or rename an asset together with its `.meta` file, or references break.
- Do not hand-edit `.unity`, `.prefab` or `.meta` files while the Editor is open.

## Checking a change

The Editor recompiles when its window gets focus. Errors appear in the Console and `Logs/Editor.log`.
Then play `Gameplay.unity` in a portrait Game view: bat one over, bowl one over, open one barrier task.

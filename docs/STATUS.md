# Project status

Last updated 2026-12-27.

## Where the game stands (2026-12-27)

**In the game:** new stadium (day, overcast, night) with the live score on its screens; 14 bowling actions, one per bowler;
new batting (stance with toe tap, backlift, press, 24 shots, see below); 8 bats with powers, a red leather ball; fielders in club colours; invented names for all players.

**Players:** all 24 cards (10 batters, 14 bowlers) have their own body, face and kit. Bodies come from
`Tools/Blender/out/players/*.fbx` through `PlayerBodyImporter`.

**Batting clips (second version, 2026-12-27):** `Assets/MODELS/Batsman/Shots.fbx` + `Shots.json`, from `Tools/Blender/shots_v2/` (motions in `motion/`, export with `export_unity.py`).
Contact is frame 66 of every shot (60 fps) and each shot ends in the stance. The bat turns in the hands, so every clip also moves the `Bat` holder: `BatsmanImporter`
works that out on import. After a new export run "Cricket Game > Players > Install Shots". Only `Celebrate` and `Bowled_Reaction` still come from `Batsman.fbx`.

**Batting controls (27 Dec 2026):** a swipe gives the direction only. The ball stays on the ground unless the LOFT button is on
(it stays on until GROUND is pressed). DEFEND blocks the ball that is coming, as a tap does. HELP shows the stroke names around the
batter for that ball only; they are hidden otherwise (user's choice). Keys in the Editor: L, D. **Orientation:** the game turns with the phone; `PortraitGameView` sets the Player Settings when the Editor
opens the project, and "Cricket Game > Landscape Game View" shows it on its side. Not tried on a phone yet.

**Kits:** Faris has the new HD kit (`kit_cloth.py`, `kit_gear.py`, slimmed by `shots_v2/body_unity.py`). All other named players (27, each with a body of his or her own) have their own HD jersey, trousers, gloves and pads since 27 Dec 2026
(`kit_designs.py`, `kit_install.py`). The last four (`ayla`, `tessa`, `rohail`, `dev`) got bodies, cards and clubs the same day; `build_player.py` -> `game_player.py` -> copy `out/players/<id>` to `_<id>_oldkit` -> `kit_cloth.py`, `kit_gear.py`, `kit_install.py keep` is the whole chain.

**Ball:** always red; a 0.03 s faint blur instead of a trail (`BallVisuals`).

**Opponents:** the eight clubs of ROSTER_PLAN section 9 (`Teams.All`). A club's named players bat first and bowl in turn, in their own
bodies; `Teams.Against` skips the clubs of the player's own two picks so the kits never match.

**How the batting stays believable:** `BatsmanRig` picks the clip by ball height, moves both hands by the same amount so the grip
never opens, and the ball leaves from the blade. `CameraViewManager` has its own framing for portrait screens.

**Fielders, tail-enders and unnamed opponents:** a plain club player (`clubman`, `clubbat`) in a white kit that takes the club colour (`FieldingTeam.Tint`).

**Television match (27 Dec 2026):** three batting views (behind the stumps, TV from the bowler's end, helmet; button "VIEW"), still cameras that
cut and pan after a hit, keeper with gloves and pads, two umpires with signals, a non-striker, running between the wickets, slow-motion
replays, short scenes between balls (a tap skips them), worn pitch, lower sun, TV score bug. Bounce comes from the surface
(`MatchConditions.CurrentSurface`), hit balls feel drag, lift and wind (`FieldSim`). Tested only in the test copy with the bot, not on a phone.

**Ball and bat physics (27 Dec 2026):** new `BallFlight`, `DeliveryPhysics`, `ShotModel` and `BatsmanRig` (see ARCHITECTURE). Checked with the bot in the test copy:
batting in the behind-the-stumps, TV and helmet views, bowling, stump hunt and barrier tasks. When the bat meets the ball it is 0-6 cm from the sweet spot.
Bowled, caught, LBW, pads, edges, no-ball and free hit were all seen in play. Not checked: night, a phone, and how it feels with a finger. Computer scoring at the hardest level may be high (up to 15 an over in simulation).

**Known faults:** in Drive_On and Drive_Straight the bat passes 1-2 cm through the front pad.

**Android build:** a real IL2CPP ARM64 APK was built on 2026-12-27 from a copy of the project: no errors, 266 MB with all player bodies (`Builds/CricketTest.apk`, debug signed). Shrink it before the Play Store: about 10 MB per player is textures and mesh.
Two older grounds stay in the scene, switched off and tagged `EditorOnly`, so they are left out of builds (`StadiumV2Installer`).

**Not checked:** running on a real phone (speed, finger feel), an iOS build (scripts compile).

## Unity upgrade: 6000.0.80f1 to 6000.7.1f1

Unity itself updated the packages, project settings, URP assets and materials. The code changes made on top:

| Problem | Fix |
|---|---|
| `GetInstanceID()` is now a compile error (5 places; it blocked the whole project) | `GetEntityId()`, with dictionary and set keys changed from `int` to `EntityId` |
| `FindFirstObjectByType` deprecated | `FindAnyObjectByType` |
| `FindObjectsSortMode` deprecated | `FindObjectsByType` overloads without it |
| `FindObjectsOfType` (old API, Editor script) | `FindObjectsByType` with `FindObjectsInactive.Include` |
| `MaterialGlobalIlluminationFlags.RealtimeEmissive` renamed | `RealtimeIndirectEmission` |

**Checked:** the game, Editor and non-Editor (player) code compile with Unity 6000.7.1's own compiler, with
0 errors and 0 deprecation warnings.

**Android:** an APK builds (see above). Play mode was checked in a copy of the project (see below).

**Left as is:** 24 "assigned but never used" warnings. They predate the upgrade and most are Inspector
fields, so removing them would drop saved values. Import-log notices about old `.meta` versions in the
TextMesh Pro and Hovl Studio samples are not errors.

The upgrade raised minimum OS versions: Android API 23 to 26, iOS 13 to 16, macOS 11 to 12.

## Refactor (2026-12-26)

- `test.unity` and its lighting folder are now `Gameplay.unity` and `Gameplay/`.
- `TestScene/`, `Ball Scripts/` and `Animations/` were split into `Bowling/`, `Bowling/Deliveries/`, `Bowler/`,
  `Ball/` and `Cameras/`. Class names and namespaces are unchanged.
- Removed: `SampleScene`, `UpdatedSCene`, `Demo`, 9 unused scripts, old root copies and `saved/`, and outdated docs.
  Everything is recoverable from git (last commit containing it: `00c8144`).
- No remaining asset GUID changed, nothing references a removed file, and the code compiles with 0 errors.

## The portrait game (2026-12-26)

The bowling prototype is now a full game: portrait UI, main menu, batting, fielding, scoring, computer players,
40 career levels, 16 quick tasks, 10 barrier tasks, quick match (1 to 20 overs), super over, cup, endless, one-ball daily,
batting and bowling nets, 10 batters and 11 bowlers with powers, coins, XP, upgrades and a daily reward.

**Tested** in a separate copy of the project, Unity 6000.7.1f1, with the game playing itself (`MatchManager.Bot`) and with
a scripted finger (`BattingInput.TestPointer`): every menu page, a chase, a defend, a stump hunt and a one-over match to the
result screen; one-ball daily; several balls each of the cup, endless, both nets and four barrier tasks. All ten barrier tasks
can be cleared by calculation. Scripts also compile for Android and iOS.

**Not tested:** a real phone (touch feel, frame rate, notches), an iOS build, sound by ear, dragging the bowling target
by finger, matches longer than one over, and a full cup or career run.

**Not in the game:** LBW, run-outs, manual running, animated running between the wickets, replays, online play, real-money shop or ads.

Two old bugs that broke every spin delivery were found and fixed: the ball bounced back off the bowler's own collider
(`PathFollower`), and `BowlingController.BowlAndDestroy` removed slow balls in mid-air.

## White screen in the Editor (2026-12-26)

With the Android platform active, the Editor on Intel UHD graphics drew broken, extremely bright pixels, and bloom
spread them until the whole Game view was white. It is Direct3D 11 with the half precision shaders that the Android platform turns on.
The Windows platform is clean on the same card. Unity blocks Direct3D 12 on this card, and Vulkan crashed in a test.
Phones have not been tried yet.

- **Play on the Windows platform, switch to Android only to build:** Cricket Game > Platform.
- `Mobile_Renderer` uses Forward instead of Forward+ (one light, so nothing is lost, and fewer broken pixels).
- Bloom is clamped in `EnvironmentDirector`.
- `PortraitGameView` sets the Game view to 1080 x 1920 when Play starts.

## Known issues

1. **Build scene (fixed 2026-12-26, not confirmed in the Editor).** Build Settings listed only `SampleScene`, which
   has no `BowlingController`. `Gameplay.unity` is now the only scene in the list.
   The file was edited while the Editor was open, so check the list in File > Build Profiles.
2. **Template identity.** The Android ID is still `com.UnityTechnologies.com.unity.template.urpblank` and the
   company is `DefaultCompany`. Change both before any release.
3. **`BowlingController.cs` is very long** and still holds old code from before `BallFlight`.
4. **Real player names** in `BowlerRoster` may need permission for a commercial release.
   The flag on the shirt is a similar question. The added players and teams have invented names.

## Clean-up candidates

- `UI/BowlingHUD.cs`, `UI/PaceMeterUI.cs`, `UI/ConditionsPanelUI.cs`, `Bowling/BowlingSideMarkers.cs`: the old landscape HUD, no longer created.
  `TargetDragger` still calls `BowlingHUD.IsScreenPointOverHud`, so remove that first.
- `gitattributes` in the root has no leading dot, so git ignores it.
- `Assets/Scripts/Core/GameStateMachine/STATEMACHINE_SETUP.md`, `UI/LOADING_PANEL_USAGE.md` and the two guides in
  `WicketBreaking/` are old and may not match the code.


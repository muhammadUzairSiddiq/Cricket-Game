# Clip contract between Blender and Unity

Skeleton: the Mixamo-style bone names already used (`Hips`, `Spine`...`RightHandIndex3`), one skeleton for all players, plus `Bat` and
`BatSweetSpot` under the right hand and `BallHold` in the bowling hand. Rest pose faces +Z in Unity, metres, 60 fps, only the root may have scale.

## Files

- `Tools/Blender/out/anims/bat_<set>.fbx`, set = `common`, `faris`, `rayan`, `omar`, `zeeshan`, `kamran`; and `bowl_<id>.fbx` per bowler.
- One `clips.json` next to them: `{"clips":[{"file","name","fps","endFrame","loop","contactFrame","contactTime","sweetSpot","releaseFrame","releaseTime","releasePoint","root"}]}`.
  `sweetSpot` / `releasePoint` in the character's local space at that frame (Unity axes). `root` = forward metres travelled, sampled 10 times a second.
- All clips right-handed for batters; bowlers in their own arm. Left-handed batters are mirrored in Unity.

## Batting

Unity plays: `Idle_Stance` -> `Trigger` (as the bowler jumps) -> `Press_Front` or `Press_Back` (after release, by length) -> the shot, joined
0.26 s before contact -> follow-through -> back to stance. So every shot must, 0.26 s before `contactFrame`, be in the end pose of its press clip
(front foot shots: `Press_Front`; back foot shots: `Press_Back`), feet planted, bat at the top of the backlift. Follow-through at least 0.9 s.
Feet do not move from 0.26 s before contact, except shots that step out. Unity moves the hands up to 0.4 m to meet the ball: leave the arms some bend at contact.

Names: `Defence_Front Defence_Back Leave Drive_Cover Drive_Straight Drive_On Drive_Square Punch_Back Flick Glance_Leg Cut_Square Upper_Cut Cut_Late Pull Hook
Sweep Slog_Sweep Sweep_Reverse Loft_Straight Loft_Cover Loft_MidWicket Helicopter Scoop StepOut_Drive Miss Edge Hit_Body Bowled_Reaction Tap_Guard
Trigger Press_Front Press_Back Run Turn Dive Celebrate`. Back foot shots: Defence_Back, Punch_Back, Cut_*, Upper_Cut, Pull, Hook. Signature sets use the same names.

**Second version (2026-12-27), in the game:** `Assets/MODELS/Batsman/Shots.fbx` + `Shots.json`. Contact = frame 66 at 60 fps. `Shots.json` also has `bat`: per frame the hand point,
the direction to the toe and the direction the face looks (9 numbers, character space). The `Bat` holder is animated from it; it is not fixed to the right hand.

## Bowling

`Idle_Ball` (loop), `Bowl` (walk-in, run-up, delivery, follow-through; root travels forward), `WalkBack` (loop), `Appeal`, `Celebrate`, `Despair`.
`Bowl` is played whole: no cutting. In-game run-ups are at most 5 s for fast bowlers and 3 s for spinners.

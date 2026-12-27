# Players, teams and modes

Decided 2026-12-27. Order of work: all models, then all animations, then Unity.

## 1. What Cricket League does

Counted by eye from one video posted on 2026-12-26, [All players collection](https://www.youtube.com/watch?v=NQOP28cOjxo),
which scrolls through two high-level accounts. Counts can be off by two or three.

| | About how many |
|---|---|
| Batsmen | 19 |
| Bowlers | 30 (fast, medium fast, leg spin, off spin) |
| Team used in a match | 1 batsman and 3 bowlers |
| Rarity | Common (blue), Rare (orange), Epic (purple), Legendary (evolved card) |
| Card level | Up to 10 |
| Also collected | Balls (8 or more), bats (starter, flame, star, lotus, elephant, snake and more) |

What matters for us:

- **No real names.** Their players are called Virudh, Rohan, Hamza, Rashid, Steve. No player card shows a real cricketer's name.
- **The kit is separate from the player.** A home screen character wears a country shirt chosen by the user.
- **The same few faces and bodies are reused** with different hair, beard, skin tone, headband and glasses.
- Some names appear twice, as a Rare and as an Epic card.

## 2. Our roster: 28 players

14 batters and 14 bowlers. 21 already exist in `PlayerCatalog` (10 batters, 11 bowlers); 7 are new. Existing IDs stay, so saved games keep working.

### Base models: 4

| Base | Build | Used for |
|---|---|---|
| **M1 Athlete** | 1.77 m, lean and muscular | Most batters, spinners |
| **M2 Power** | 1.85 m, heavy shoulders and thighs | Hitters, some fast bowlers |
| **M3 Tall quick** | 1.96 m, long limbs | Fast bowlers |
| **F1 Athlete** | 1.70 m, female | Women batters and bowlers |

Every player is one base plus: face shape, skin tone, eye colour, hair, beard, height, headband, glasses, sleeve length, left or right hand, kit.
All four share one skeleton, so each animation is made once.

### The four heroes, built first

They have their own faces and set the quality for everyone else.

| Hero | Base | Role and play style | Look |
|---|---|---|---|
| **Faris Khokhar** (exists) | M1 | Right-hand chase master: wristy flicks, cover drives, intense | Late 20s, sharp jaw, full trimmed beard, short faded hair |
| **Zeeshan Malik** (exists) | M1 | Left-hand anchor: elegant, calm | Clean, light stubble, side-parted hair |
| **Idris Khan** (exists) | M3 | Tall left-arm swing and yorkers | Long hair, headband, short beard |
| **Marcus Reed** (exists) | M2 | Left-hand powerhouse | Fair skin, ginger beard, broad neck |

### New players to add

| Name | Base | Role | Rarity |
|---|---|---|---|
| Ayla Noor | F1 | Right-hand opener | Rare |
| Tessa Quinn | F1 | Left-hand placer | Epic |
| Rohail Aziz | M1 | Right-hand finisher | Rare |
| Dev Rathod | M2 | Right-hand spin hitter | Epic |
| Mira Sethi | F1 | Leg spinner | Rare |
| Grace Holloway | F1 | Right-arm swing | Epic |
| Kwame Brandt | M3 | Right-arm express | Legend |

### Expressions

One shared set of face shapes on every head: blink, focus (narrowed eyes), effort (clenched jaw at contact), joy, roar, frustration,
disappointment, surprise, smile, talk. Mixed in the game by event: ball coming, shot, boundary, wicket, win, loss.

## 3. Teams

Invented teams in the style of real competitions. The kit is a texture on the same shirt, so a new team costs one texture and one badge.

| Set | Teams |
|---|---|
| Nations (8) | Country colours and country name, plain invented badge, no board logos |
| City league (8) | Lahore Lancers, Karachi Tides, Mumbai Monsoon, Delhi Comets, Dhaka Tigers XI, London Foxes, Sydney Surge, Cape Town Kites |
| Women's league (4) | The same cities with their own kits |

Check every team name for an existing trademark before release.

## 4. Modes

| Group | Modes | State |
|---|---|---|
| Task based | Chase tasks, defend tasks, stump hunt, six-hitting barriers, one-ball daily | Exist |
| Career | Level map that unlocks batters and bowlers | Exists |
| Quick match | 1 to 20 overs against the computer | Exists |
| Team based | **City league:** pick a team, 7 league matches, table, final | New |
| Team based | **Nations cup:** groups, semi-final, final | Extends the current cup |
| Team based | **Series:** best of 3 or 5 against one team | New |
| Practice | Nets | Exists |
| Multiplayer | Not planned now | |

## 5. Unlocking

Something new after matches 1, 2, 3, 5 and 8, then about every five matches. Common players open by level, Rare by level or coins, Epic by coins or
league wins, Legends by finishing a cup or a career chapter. Duplicates are not needed because there is no paid pack.

## 6. Real cricketers, leagues and logos

The game does not use the face, name, signature or shirt number of a real cricketer, or the name or logo of the IPL, PSL, ICC, a board or a
franchise. Using them in a published game needs a licence from the player and the league, and stores remove games over it.
Play style is free to use: a chase master with wristy flicks is an idea, not a person.
Heads and kits are swappable, so a licensed player can be added later without rebuilding anything.

## 7. Animations (after all players are approved)

All players share one skeleton, so each clip is made once and used by everyone. Order:

1. **Batters:** stance with bat taps, backlift, then the 25 shot clips listed in `Assets/MODELS/Batsman/clips.json`. Stance is approved by the user first.
2. **Bowlers:** run-up, gather, delivery stride, release and follow-through for right and left arm: fast, swing/seam, off spin, leg spin,
   wrist spin and orthodox. Idris Khan gets a tall left-arm express action: long fast run-up, high straight arm, strong brace,
   yorker release, full follow-through (technique studied from footage, not a named copy). The seven current bowling prefabs show the release timing the game needs (`PlayerAnimationController`).
3. **Reactions:** appeal, wicket joy, six joy, frustration, disappointment, walking off, with matching facial expressions.
4. **Fielders and keeper:** ready, run, pick up and throw, catch, dive.

Every clip is shown to the user as a video before Unity.

### Signature bowling actions

The user wants actions as close as possible to Mitchell Starc and Lasith Malinga. Only the movement is studied; no name, face, hair or shirt number.

| Our bowler | Action |
|---|---|
| **Idris Khan** (left arm) | Tall express: long smooth run-up, high gather, near vertical arm, braced front leg, late swing and yorkers |
| **Zayn Bolt** (right arm) | Slinger: round arm, 40-50 degrees from vertical at release (level with the shoulder about 90 ms earlier), fast wrist, toe-crushing yorkers and slower balls |

Measurements to match are in `docs/design/BOWLING_ACTIONS.md`.

### All 14 bowlers and their actions

Every bowler gets an own action; the movement studied for each is in `MOTION_PLAN.md`, which wins where the two differ. Names marked * are new and fill the seven cards that had none; the user will change names later.
Card IDs stay as they are. All 14 use the shared skeleton, so an action can be moved to another player.

| # | Bowler (card) | Type | Action |
|---|---|---|---|
| 1 | Idris Khan (`bowl_york`) | Left-arm express | Tall, long run-up, high arm; studied from Starc (movement only) |
| 2 | Zayn Bolt (`bowl_bolt`) | Right-arm express | Sling; studied from Malinga (movement only) |
| 3 | Storm Haider (`bowl_storm`) | Right-arm express | Longest run-up, big leap, chest-on, violent follow-through |
| 4 | Kwame Brandt (new) | Left-arm fast | Very tall, short smooth run-up, high release, steep bounce |
| 5 | Callum Thorne* (`bowl_rswing`) | Right-arm swing | Side-on classic, upright seam, smooth wrist |
| 6 | Tobias Krell* (`bowl_lswing`) | Left-arm swing | Rhythmic medium run-up, side-on, late inswing |
| 7 | Grace Holloway (new) | Right-arm swing | Light bouncing run-up, quick arm, balanced finish |
| 8 | Owen Harker* (`bowl_seam`) | Right-arm fast-medium | Short steady run-up, compact, hits the seam |
| 9 | Bilal Soomro* (`bowl_off`) | Off spin | Slow angled walk-in, high arm, strong finger turn |
| 10 | Nuwan Perel* (`bowl_orth`) | Left-arm orthodox | Few skipping steps, side-on pivot |
| 11 | Sameer Lodhan* (`bowl_leg`) | Leg spin | Bouncy run-up, big wrist, body turns fully round |
| 12 | Mira Sethi (new) | Leg spin | Short quick run-up, low arm, fast googly |
| 13 | Kiran Devlal* (`bowl_wrist`) | Right-arm wrist spin | Hop before delivery, open chest, looping flight |
| 14 | Mystic Rao (`bowl_magic`) | Right-arm mystery spin | Hides the ball, sudden pause, finger-flicked carrom ball |

### All 14 batters

Faris Khokhar, Zeeshan Malik (L), Marcus Reed (L), Rayan Sheikh, Omar Dar, Haris Baloch, Kamran Vance (L), Elias Stone, Danish Mirza,
Titan Afzal, Ayla Noor, Tessa Quinn (L), Rohail Aziz, Dev Rathod. L = left-handed, made by mirroring the right-handed clips.

## 8. Bats and balls

One bat mesh for all bats; a bat is a texture set (colour, normal, roughness) made by `Tools/Blender/gear/`. Names, brand and marks are invented.
A bat's power adds to the batter's own power. Numbers are starting values, to be tuned in play. Not in the game code yet.

| Bat | Power | Rarity |
|---|---|---|
| Club | None, starter bat | Common |
| Nova | +12% power in the first 6 balls | Common |
| Frostline | Wider timing window | Rare |
| Serpent | +12% power against spin | Rare |
| Stormbird | +12% power against pace | Epic |
| Shadow | Shots go closer to where the player aims | Epic |
| Ember | +15% loft power in the last 6 balls | Epic |
| Crown | A little of everything | Legend |

Balls: red (day), white (night and short matches), pink (special matches), worn red (old ball, late in long innings). Same mesh, texture only.
Budgets: bat 4.9k triangles near and 720 far; ball 3.2k near and 616 far. Phone textures: 1024 per bat, only the bats in play loaded.

## 9. Final looks: team, jersey and number

Each player's final look is his own face, hair and body plus his team's jersey. One shirt and trouser mesh; the jersey is a texture.
Designs and sponsors are invented. No real team's or board's kit, crest or colours arrangement is copied.

| Team | Jersey | Players (number) |
|---|---|---|
| Lahore Lancers | Emerald, gold lance stripe down one side, dark green sleeves | Faris Khokhar (7), Zeeshan Malik (21), Idris Khan (65) |
| Karachi Tides | Deep teal fading to aqua, white wave lines on the hem | Rayan Sheikh (10), Storm Haider (99), Bilal Soomro (14) |
| Mumbai Monsoon | Royal blue, slanting rain lines, orange collar | Dev Rathod (33), Kiran Devlal (18), Sameer Lodhan (27) |
| Delhi Comets | Crimson fading to purple, comet tail on the chest | Danish Mirza (5), Mystic Rao (0), Haris Baloch (45) |
| Dhaka Tigers XI | Dark green, tone-on-tone claw marks, red sleeves | Omar Dar (9), Nuwan Perel (32), Titan Afzal (88) |
| London Foxes | Navy, burnt orange shoulders, thin fox-face lines | Elias Stone (4), Callum Thorne (12), Owen Harker (23) |
| Sydney Surge | Bright yellow, black lightning band, black sleeves | Marcus Reed (55), Tobias Krell (31), Kamran Vance (17) |
| Cape Town Kites | White and sky blue, red kite shape on the chest | Rohail Aziz (8), Zayn Bolt (90), Kwame Brandt (6) |

Women's league, same cities with their own kits: Ayla Noor (11, Lahore: emerald and rose gold), Mira Sethi (19, Mumbai: royal blue and coral),
Grace Holloway (24, London: navy and copper), Tessa Quinn (13, Sydney: yellow and teal).

Surname and number on the back, team badge on the chest, KESTREL on the sleeve. Batters are shown with pads, gloves, helmet (held or worn) and bat;
bowlers with the ball. Pads, gloves and helmet are shared meshes with team-coloured textures.

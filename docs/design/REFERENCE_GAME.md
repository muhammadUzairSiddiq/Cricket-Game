# Reference game and design brief

Researched 2026-12-26 from store pages, support articles, guides and reviews. Nobody installed or played the game, so feel and exact timings are not measured.

Labels: **[S]** = stated or shown by a source (see Sources). **[D]** = our design decision. **[G]** = our guess; tune it in play.

## 1. Choice: Cricket League (Miniclip)
| Game | Google Play installs | Rating | Portrait? | Verdict |
|---|---|---|---|---|
| **Cricket League** | **100M+**, 3.85M reviews | 4.6 | **Yes.** Batting, bowling and menu screenshots are tall | **Chosen** |
| Stick Cricket Super League | 10M+ | 4.4 | Yes, tall screenshots | Good one-thumb and career ideas, but 2D and 10x smaller |
| World Cricket Championship 2 / 3 | 100M+ / 10M+ | 4.1 / 4.5 | No, all wide | Depth reference only |
| Real Cricket / Real Cricket Swipe | 50M+ / 10M+ | 4.4 / 4.3 | No, all wide | Depth reference only |
| Hitwicket | 10M+ | 4.5 | No, all wide | Not relevant to controls |

All figures were read on Google Play on 2026-12-26 (ratings vary slightly by region). Portrait was judged from screenshot shape. Cricket League's wide phone screenshots on Google Play are marketing crops; its Apple screenshots show play in portrait.

**Why:** it is the only candidate that is portrait, 3D and at 100M+ installs. Its session is short (3-5 minutes) and it includes bowling, which we already have. Its main weaknesses (connection, cheating, pay-to-win) are ones an offline-first game can avoid.

## 2. Core loop
**Reference [S]:** pay a coin entry fee → 1v1 match, one over batting and one over bowling → win coins and a card pack → open packs, upgrade players → enter a dearer venue. A match is 2 overs in total and takes 3-5 minutes. Each batting side has **1 wicket**. Up to 3 bowlers can be used. Three no-balls or three wides lose the match. A second bowling time-out also loses it.

**Ours [D]:** the same loop, offline first against AI, with match length as a setting:

| Format | Balls per side | Wickets | Use |
|---|---|---|---|
| Quick | 6 | 1 | Default; ladder |
| Classic | 12 | 2 | Unlocked early |
| Long | 30 | 5 | Tournaments and longer sessions |
| Super over | 6 | 2 | Tie-breaker |

- Tie: super over; if still tied, most boundaries, then share the prize. The sources do not say how the reference handles ties.
- Never end a match on a third extra. Give the run and a free hit instead.
- Time budget for Quick [G]: batting ball 9 s, bowling ball 11 s, total about 2.5 minutes including intro and result.

## 3. Controls
### Batting
**Reference [S]:** swipe sideways to move the batsman into line. Drag back and hold during the run-up, then release and swipe in the shot direction as the ball pitches. A bar on the left grades timing: too early, OK, good, perfect, too late. Neither guide describes a separate loft control. Reviewers value reading the ball's seam to identify the delivery.

**Ours [D]:** the whole lower 60% of the screen is the input area, with no small buttons to hit.

1. *Before release:* drag left or right to shift the batsman. Clamp to 0.6 m either side of the guard position [G].
2. *Ball in flight:* one swipe plays the shot. The moment the swipe crosses 4% of screen height is the timing sample [G].
3. *Direction:* swipe angle maps to the ground. Up = straight, up-left and up-right = cover or midwicket, sideways = square, down = leg glance or late cut. Mirror this for left-handers.
4. *Loft:* swipe length. Short = along the ground, long = in the air. Provide an optional **Ground / Loft** toggle for players who find length unreliable.
5. *No swipe* = leave. *Tap* = defensive block.
6. Teach with a ghost thumb over the first three balls. Never explain it in a text panel.

Timing windows around ideal contact [G]. Judge the input by its timestamp, not by the frame it is processed in:

| Grade | Window | Exit speed | Direction error | Edge or mishit chance |
|---|---|---|---|---|
| Perfect | ±35 ms | 100% | ±3° | 0% |
| Good | ±80 ms | 85% | ±8° | 3% |
| OK | ±140 ms | 60% | ±18° | 15% |
| Early / late | ±220 ms | 35% | ±35° | 45% |
| Miss | beyond | none | none | bowled or lbw if in line |

- Widen all windows by 40% in the first 3 matches and by 15% in "Relaxed" difficulty [G].
- Multiply exit speed by shot suitability (0.6 to 1.1): a pull to a yorker is poor, a drive to a full ball is good.
- Aim for 0.9-1.1 s from release to bat for pace and 1.3-1.6 s for spin [G]. Real 140 km/h is about 0.5 s, too fast for a phone. Slow the ball only while batting, keep the km/h label realistic, and check it against `DeliveryPhysics.SceneSpeed`.
- After every ball show the grade and signed error ("Late, 60 ms"). Fairness must be visible.

### Bowling
**Reference [S]:** pick a bowler from a left-side list, pick the ball type and side of the wicket, drag a marker on the pitch and tap to set it. Then tap a moving slider: the blue zone is ideal pace or turn, a red zone is a no-ball. Special balls add accuracy.

**Ours [D]:** keep the existing landing target, delivery, side and pace systems but reduce them to two thumb actions:

1. Drag the target. Delivery chips (up to 4) and the side toggle sit above the thumb area and remember the last choice.
2. Release to start the run-up, then tap the vertical meter. Reuse the existing pace lock as this meter.

| Meter zone | Share of bar [G] | Effect |
|---|---|---|
| Perfect | 12% | Full movement, landing error 0.1 m |
| Good | 38% | 80% movement, error 0.3 m |
| Weak | 40% | 50% movement, error 0.6 m |
| Overstep | 10% | No-ball, 1 run, free hit |

- Meter sweep: 1.1 s per direction, falling to 0.8 s at higher tiers [G].
- Selection limit 12 s, then bowl automatically with the last settings [G]. Never forfeit a match for this.
- Repeating the same line and delivery three times gives AI batters a timing bonus [G], so variation matters.

### Fielding and running
Fielding and running look automatic in the reference; reviewers ask for manual running [S]. Launch with both automatic [D]. Reviewers complain about fielders who ignore catches. Every ball that drops within reach needs a visible attempt, even a failed one.

## 4. Portrait screens
### During play
The reference batting view [S] sits low behind the batsman: striker lower-left, stumps bottom-centre, bowler in the upper third and crowd above. The bowling view is the same framing from behind the bowler. The HUD is a thin top strip with two avatars, runs and target; the active player's avatar has a timer ring.

Our layout for a 9:20 screen [D], as a share of height:

| Zone | Contents |
|---|---|
| Top 0-12% (inside safe area) | Score/wickets, target, **runs needed from balls left**, pause |
| 12-18% | This over's balls as six dots |
| 18-60% | Clear view: field, bowler, ball. Only brief result words here |
| 60-88% | Player and pitch; most comfortable thumb area (swipes count anywhere below 40%). Timing bar at the left edge, meter at the right |
| 88-100% | Delivery chips when bowling; empty when batting; avoid the system gesture strip |

- **Hidden from release until the ball is dead:** chips, side toggle, bowler list, pause text, tips and all currency.
- **Never shown in a match:** coins, shop, packs, banners, advertisements, more than one toast at a time.
- **Tap to reveal:** ball speed, full scorecard, field map, camera choice.
- After a hit, cut to a follow camera with a small top-down field inset. Any tap skips to the next ball.
- Set the vertical field of view so both sets of stumps and the full bat swing fit at 9:16 and at 9:21.
- Minimum touch target 48 dp. Never use colour alone for timing or the meter; add an icon or word.

### Menus
Reference home [S]: a large Play button, pack slots, currencies, free rewards, settings and account, plus Team, Shop and League tabs. Venue choice is a sideways card carousel showing prize and entry fee.

Ours [D]: bottom tabs **Home, Team, Play modes, Challenges, Shop**. Play is always one tap away. The flow is Home → venue card → match intro (3 s, skippable) → innings 1 → break (target shown) → innings 2 → result → rewards → *Play again*. Goal: under 10 s from *Play again* to the first ball [G].

## 5. Modes and content
The reference has online 1v1, friend matches, venue tours and weekly leagues [S]. We found no solo campaign or scenario mode in the sources. That is our opening.

| Priority | Mode | Notes |
|---|---|---|
| 1 | Quick match against AI | Ladder of venues |
| 2 | Chase scenarios | Section 5.1 |
| 3 | Six-hitting barriers | Section 5.2 |
| 4 | Practice nets | Unlimited, free, all deliveries selectable |
| 5 | Tournament | 8 teams, 3 knockout rounds |
| 6 | Daily challenge | Same seed for everyone |
| 7 | Friend challenge | Asynchronous first (section 8, idea 4) |
| Later | Live 1v1 | Needs an authoritative server and reconnection |

### 5.1 Chase scenarios
Use only the situation. Do not use real player, team, league or tournament names or likenesses without a licence.

| Working title | Situation | Basis |
|---|---|---|
| Four to Glory | 19 needed from 6 balls | 2016 world final; the last over was won with four sixes [S] |
| Five in a Row | 28 needed from 5, sixes nearly compulsory | A 2023 league match: 29 needed from the over, five sixes hit [S]. 28 from 5 assumes a single first |
| Eight-Ball Miracle | 28 needed from 8 | Melbourne, 2022 [S] |
| Semi-final Heist | 18 needed from 6 | 2010 world semi-final [S] |
| Last Pair | 12 from 9, 1 wicket left | Original |
| Defend It | Bowl: defend 7 from 6 | Original |

- Stars [D]: 1 for winning, 2 for winning with a ball to spare or no wicket lost, 3 for a scenario-specific feat.
- Ship 24 scenarios in 4 chapters of 6, and open a chapter at 10 stars from the previous one [G].
- Store them as data: runs, balls, wickets, innings side, pitch, weather, bowler sequence, field, star rules.
- Tune first-attempt win rate to 60% in chapter 1, falling to 25% in chapter 4 [G].

### 5.2 Six-hitting barrier tasks
Physical targets in the outfield, 6-12 balls per task, unlocked in this order [D]:

1. **Clear the wall:** a barrier at 60, 70, then 80 m [G].
2. **Through the ring:** hoops at different heights; a smaller ring scores more.
3. **Moving gate:** a gap slides along the rope, so shot timing also chooses the target.
4. **Break the boards:** smash numbered panels in order.
5. **Rooftop:** land the ball in a marked stand or on a roof.
6. **No-fly zone:** fielders on raised platforms close one arc.
7. **Combo wall:** each clean hit raises the wall by 5 m; one miss ends the run.

Show the target arc before the ball, a distance number after it, and a slow-motion pass through the obstacle. Barriers need simple colliders and must check the swept ball path between frames, because a fast ball can jump through thin ones.

## 6. Progression and economy
### What the reference does
- **Coins** come from wins, packs and free rewards. They pay entry fees and player upgrades. **Gems** come from profile levels and free rewards. They buy players, balls and faster pack opening [S].
- New players start with 2,000 coins and some gems. Free rewards: 100 coins hourly; every 12 hours an advert gives 600 coins, 5 gems and a basic pack [S, one guide, may be dated].
- Venue screenshot: entry 52,000, prize 100,000 [S]. That is a 1.92x return, so a player needs to win **52%** of matches to break even. Losing streaks can therefore wipe out a balance.
- 25+ characters, with common, rare and epic cards. Packs contain 3 cards (basic) or about 11 (better tiers) and take time to open [S].
- Weekly leagues use ten level bands, the first being levels 1-9 and the last 100-150. The top 10 in a band win prizes; there are also country (top 50) and world (top 100) tables. Rank is coins won that week, with a daily cap on counted games [S].

### Ours
**Rule [D]: skill decides, cards add flavour.** A maximum card gives at most +15% on one attribute and never makes the opponent's timing window smaller. A perfectly timed shot is worth the same with a starter card.

Player specialisations [D]. Each has one strength and one clear limit:

| Batters | Bowlers |
|---|---|
| **Finisher:** +loft power in the last 6 balls | **Express:** top pace, less movement |
| **Anchor:** wider "Good" window, less power | **Swinger:** strong early movement, slower |
| **Sweeper:** bonus to spin, weaker to pace | **Yorker expert:** lower error at full length |
| **Puncher:** faster ground shots, weaker loft | **Mystery spinner:** late visual cue, larger error |

Card levels 1-10. Traits improve at 4 and 8. Costs [G]:

| Level reached | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---|---|---|---|---|---|---|---|---|
| Duplicate cards | 2 | 4 | 8 | 15 | 25 | 40 | 60 | 90 | 130 |
| Coins | 100 | 250 | 600 | 1,200 | 2,500 | 5,000 | 9,000 | 15,000 | 25,000 |

Venue ladder [G]. No entry fee in the first four; a loss always pays something:

| Venue | Unlock (player level) | Entry | Win | Loss |
|---|---|---|---|---|
| 1 | 1 | 0 | 100 | 25 |
| 2 | 3 | 0 | 160 | 40 |
| 3 | 6 | 0 | 250 | 60 |
| 4 | 10 | 0 | 400 | 100 |
| 5 | 15 | 500 | 1,300 | 200 |
| 6 | 21 | 1,000 | 2,600 | 400 |

- Unlock pacing [G]: something new after matches 1, 2, 3, 5 and 8, then about every 5 matches through day 7. Venue 2 inside the first session; third bowler by match 5; scenarios at match 3; barrier tasks at match 5.
- Start with 1,000 coins, 20 gems, 2 batters and 3 bowlers covering pace, medium and spin [G].
- Packs open immediately. Show odds before opening, and let players buy a chosen card at a fixed price after enough packs.
- Daily rewards [G]: 7-day track of 100, 150, 200 coins, 5 gems, 300, 400 coins, then a chosen rare card. A missed day pauses the track and does not reset it. Three daily missions of about 5 minutes in total.
- Rewarded adverts are always optional, at most 5 a day [G]. No forced advert between matches in the first 10 matches, and never while a match is loading.

## 7. What players say
The 50 most helpful Apple App Store reviews for India split into 24 at 1-2 stars and 26 at 3-5 stars. "Most helpful" favours strong complaints, and the overall Apple rating is 4.6 from 227,574 ratings [S]. We read these as excerpts, plus three on Google Play.

| Praise | Complaint | What we do |
|---|---|---|
| Fast to learn, addictive | **Cheating**: altered scores, impossible speeds | Offline first; server decides any ranked result |
| Short matches | **Disconnects lose the match and entry fee**, no reconnection | Save after every ball; resume; refund on failure |
| Smooth batting and good bowling variety | **Paying for stronger cards** wins; coins run out | 15% cap, no early entry fee, reward for losing |
| Graphics and animation | Matched against far stronger players or suspected bots | Label AI honestly; match on skill |
| Playing with friends | Long advert after every match | Optional adverts |
| Reading the seam | One update made the seam hard to see | Seam and ball contrast is a release check |
| | Fielders ignore catches; no manual running | Visible attempts now, manual running later |
| | Few celebrations or milestone call-outs | Hat-trick, 50 and win moments |
| | Progress lost or accounts banned without explanation | Local save plus optional cloud backup |

## 8. Priorities
### Must match (first playable release)
1. Portrait 9:16 to 9:21 with one thumb for everything.
2. Swipe batting with timing, direction and loft, plus an instant timing grade.
3. Target and meter bowling, at least 3 bowler types and 4 deliveries.
4. Full match: two innings, target, wickets, extras, result; under 3 minutes.
5. Batting and bowling cameras framed as in section 4, plus a ball-follow camera.
6. AI batter and bowler with at least 5 difficulty levels.
7. Automatic fielding with catches, stops and boundaries that look believable.
8. Coins, venue ladder, player cards, local save.
9. Tutorial finished in 60 s [G], inside a real over.
10. Stable 60 fps on a mid-range Android phone, with a 30 fps option [G].

### Should match (next)
1. Weekly league. Offline versions must call the opponents AI.
2. Daily rewards and missions.
3. Special balls, earned through play.
4. Friend matches.
5. Emotes, celebrations, kit and bat cosmetics.
6. Team statistics and career record.

### Go beyond: original ideas
| # | Idea | Effort |
|---|---|---|
| 1 | **Barrier Blitz:** six-hitting obstacle courses (5.2) | Medium |
| 2 | **Rewrite the Finish:** chase scenarios with stars (5.1) | Low |
| 3 | **Flip the chase:** after winning a scenario, defend the same total as bowler | Low |
| 4 | **Ghost over:** a friend sends a six-ball over they bowled; you face it later and send yours back. No live connection needed | Medium |
| 5 | **Read the bowler:** grip and seam cue before release; name the delivery correctly for bonus coins. Teaches a real skill | Medium |
| 6 | **Pressure meter:** dots build pressure, boundaries release it. It changes crowd sound and AI risk, never the player's timing window | Low |
| 7 | **Captain's call:** once per innings choose 1 of 3 cards (power play, field spread, free hit gamble) | Medium |
| 8 | **Living pitch:** cracks and wear grow where the ball has landed, so bowlers can plan for a spot | Medium |
| 9 | **One-ball daily:** one shared delivery a day, one attempt, longest hit ranks. A 20-second reason to return | Low |
| 10 | **Shareable replay:** automatic 6-second portrait clip of the winning hit | High |

Build ideas 2, 1, 3 and 9 first. They reuse the core match and need no server.

Measure from the first test build: tutorial completion, timing-grade spread, win rate by venue, match duration, matches per session. Starting goals [G]: tutorial 85%, new-player win rate 60-65%, 20-25% Perfect timing for regular players.

## 9. Limits of this research
- Not found: pack timers, upgrade costs, card odds, timing windows, full entry-fee list, tie rule. One review recalls about 3 hours for a basic pack.
- Both control guides are from 2024-2025 and closely agree, so one may derive from the other. The game was last updated 2026-12-17.
- Miniclip's names, art, interface graphics, characters, text and sounds are off limits. Build our own look.
- Random packs need published odds under app store rules. Check current Google and Apple policy before release.

## Sources
- Google Play: [Cricket League](https://play.google.com/store/apps/details?id=com.miniclip.cricketleague), [Stick Cricket Super League](https://play.google.com/store/apps/details?id=com.sticksports.spl2), [WCC2](https://play.google.com/store/apps/details?id=com.nextwave.wcc2), [WCC3](https://play.google.com/store/apps/details?id=com.nextwave.wcc3), [Real Cricket](https://play.google.com/store/apps/details?id=com.nautilus.realcricket), [Real Cricket Swipe](https://play.google.com/store/apps/details?id=com.nautilus.realcricketchampionship), [Hitwicket](https://play.google.com/store/apps/details?id=cricketgames.hitwicket.strategy)
- Apple: [Cricket League listing](https://apps.apple.com/in/app/cricket-league/id1580603339) (portrait screenshots, ratings), [review feed](https://itunes.apple.com/in/rss/customerreviews/page=1/id=1580603339/sortby=mosthelpful/json)
- Miniclip support: [Cricket League section](https://support.miniclip.com/hc/en-us/sections/4407941965713-Cricket-League) (leagues, team), [home screen and first steps](https://support.miniclip.com/hc/en-us/articles/4409287497233--How-to-start-playing-Cricket-League), [coins and gems](https://support.miniclip.com/hc/en-us/articles/4409232143889-What-are-coins-gems-in-Cricket-League), [leaderboard limits](https://support.miniclip.com/hc/en-us/articles/29300940940049-Why-are-my-games-not-counting-towards-the-Leaderboard-in-Cricket-League)
- Guides: [GamingonPhone](https://gamingonphone.com/guides/cricket-league-beginners-guide-tips-and-strategies) (controls, packs, free rewards), [MuMuPlayer](https://www.mumuplayer.com/blog/cricket-league-battle-guide.html) (controls)
- Chases, read as search extracts only: [2016 final](https://www.espncricinfo.com/ci/content/story/995201.html), [2023 five sixes](https://africa.espn.com/cricket/story/_/id/36133979/kkr-vs-gt-stats-rinku-singh-leads-greatest-last-heist-t20s), [Melbourne 2022](https://www.dawn.com/news/amp/1716547), [2010 semi-final](https://www.wisden.com/series/icc-mens-t20-world-cup-2026/cricket-features/where-does-nissanka-rank-the-ten-best-mens-t20-world-cup-innings-of-all-time)

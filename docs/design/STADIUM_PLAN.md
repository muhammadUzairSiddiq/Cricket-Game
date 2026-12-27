# Stadium plan: London Ground

A model of Lord's Cricket Ground, London, as it stands at the end of 2026, for a portrait phone game.
Working name in the game: **London Ground**. No club, board or ground names, crests, sponsors or the real weather vane.

Built by `Tools/Blender/build_stadium_v2.py`. Written December 2026.

Confidence marks: **[S]** a source states it, **[M]** measured from the map outline, **[P]** estimated from photos.

## 1. Axes

Same as `build_stadium_hd.py`: metres, origin at the middle of the pitch on the ground, +Y = Pavilion End,
+X = right when looking at the pavilion, +Z = up. The real pitch axis runs about 53 degrees east of north,
Pavilion in the south-west, Nursery End in the north-east [M]. The bearings below are true compass bearings
from the pitch.

## 2. Stands, clockwise from the pavilion

The front line of the seats runs x -65 to +65, y -79 to +80 with large rounded corners [M].

| # | Stand | Bearing | Front line in model (x, y) | Length | Depth | Tiers | Height | Roof | Materials |
|---|---|---|---|---|---|---|---|---|---|
| 1 | Pavilion (1889-90, Verity) [S] | 233 | (-30, 80) to (28, 80) | 58 m + 9 m white annexe | about 30 m with terrace | Terrace benches, first balcony, stepped upper tier between the towers | 14.5 m to parapet, about 22 m to finials [P] | Grey seamed-metal veranda; each tower has a pyramid roof, pierced white lantern and finial | Orange-red terracotta and brick, white ironwork |
| 2 | Warner (2017, Populous) [S] | 270 | (38, 80) round the corner to (65, 50) | about 48 m | 23 to 30 m | 2 | about 19 m [P] | Fan of 11 oak beams, 18 to 24 m long, white translucent fabric scalloped between them [S] | White concrete, glass restaurant front, oak |
| 3 | Grand Stand (1998, Grimshaw) [S] | 323 | (65, 50) to (65, -50) | 100 m | 23 m | 3: terrace, boxes with balcony, upper | about 23 m roof, 40 m mast [P] | Flat white wing under two long arched trusses, one central mast with cables and flag | White steel, glass, white seats |
| 4 | Compton (2021, WilkinsonEyre) [S] | 15 | (65, -51) round the corner to (6, -79) | about 75 m | 15 m at the Grand end, 36 m at the deepest | 3 | 24 m [S] | White crescent, open in the middle, timber ribs underneath | White steel, white fabric, timber |
| 5 | Media Centre (1999, Future Systems) [S] | 53 | centre (2, -100) | 40 m wide [M], "spans 42 m" [S] | 21.6 m [M] | Pod on two concrete cores | Raised 15 m [S], about 9.5 m tall [P] | Smooth white aluminium shell, blue-green glazed front leaning out | Aluminium, glass, concrete |
| 6 | Edrich (2021) [S] | 90 | (-3, -79) to (-49, -66) | about 50 m | up to 38 m | 3 | 24 m [S] | Mirror of the Compton | as Compton |
| 7 | Mound (1898 terrace; upper tiers 1987, Hopkins) [S] | 125 | (-49, -66) round to (-65, 9) | about 80 m | 27 m | 3: large terrace, boxes with awnings, upper promenade | about 16 m canopy edge, 22 m mast tips [P] | White tent: peaks on slim masts alternating with broader hung peaks | White PVC fabric, white steel, brick arches on the street |
| 8 | Clock tower between 7 and 8 | 142 | (-77, 9) | 4 m | | | about 23 m [P] | White slab, clock, weather vane (ours is original) | |
| 9 | Tavern (1968, Peacock) [S] | 160 | (-65, 9) to (-52, 78) | about 72 m | 21 m | 3: terrace, boxes, upper | about 17 m [P] | Dark grey flat roof, white front edge | Concrete, white fascia |
| 10 | Allen (new building, WilkinsonEyre) [S] | 205 | (-52, 78) to (-35, 80.6) | 18 m | 21 m | Terrace, two balconies, upper | about 19 m [P] | Three arched white bays on three columns, timber beams | White fascia, glass, timber |

Capacity is given as 31,100 to 31,180 [S].

**What changed recently.** Warner 2017; Compton and Edrich 2021, adding 2,600 seats. The old Allen Stand was pulled
down from September 2025; the new one was usable with temporary facilities in summer 2026 and is due to be finished in
winter 2026/27. The Tavern rebuild is planned to follow from autumn 2027 [S]. The model therefore shows the **new** Allen
and the **old** Tavern. Sources disagree on the end date of the Tavern work.

## 3. Field

- Turf inside the fence: about 130 x 159 m [M]. Published boundary figures disagree: 84 to 89 m straight,
  65 to 68 m square. None is an official figure.
- Slope: 2.49 m (8 ft 2 in), from the Grand Stand side (north-west, +X) down to the Tavern and Mound side (-X) [S].
  **The model is flat** so the ball physics is not affected. Later option: tilt the field and stands visually by about 1.1 degrees
  and add a small sideways bias to bounce, since the ball does move down the slope.
- Mowing: alternating light and dark bands; the square is cut in narrow strips [P].
- Low white picket fence in front of the seats, LED boards inside it, then the rope [P].

## 4. Other landmarks

- Four floodlight masts, telescopic, oval heads with six rows of lamps: Compton/Grand joint, Edrich/Mound joint,
  Tavern/Allen corner, behind Warner [P]. Height taken as 48 m [P].
- Two large screens facing the pavilion: Grand/Compton joint and Edrich/Mound joint [P].
- Sightscreens at both ends: white sheeting under the Media Centre, dark screens on the pavilion front.
- Nursery Ground behind the Media Centre, with the long white tent and the indoor school [M].
- Buildings seen above the stands: 13-storey black and white striped flats behind the pavilion, brown brick
  1960s flats behind the Mound, glass and terracotta flats behind the Tavern, red brick mansion blocks beyond [M, P].
- Large plane trees behind the Grand Stand, Warner and the Nursery End [P].

## 5. How it is built for a phone

- Seats are strips, one per row, with the seat backs in the texture. Real seats would cost over 200,000 triangles.
- Shared materials: `SG_Trim` (opaque atlas), `SG_Cutout` (fence, railings, leaves), `SG_Ground`, `SG_Pitch`, `SG_Screen`, `SG_Wicket`; loaded beside them `SG_Crowd` and `SG_GrassBlades`.
- Stands are split into bays of about 17 m, each into `Structure`, `Roof`, `Seats` and `Details`, plus an empty `<Stand>_BayNN_Crowd` with the seat count. `seats.json` names the bay of every seat.
- Shading is copied from the whole stand before the split, so no seam shows. Custom property `occluder` = 1 marks the large solid pieces.
- LODs: a piece with a useful LOD is an empty (pivot) with `<name>_LOD0` and `<name>_LOD1`. LOD1 drops parts under about 1 m, thins tree leaves, halves the pitch-edge grass. It starts at 95 m (trees 120, town 150, wickets 12, pitch edge 14). 44 of 239 pieces have one; the others are already so light that LOD1 would save under 15 %.
- The look approved by the user on 27 December 2026 is kept in `Tools/Blender/stadium_approved` and `Previews/Stadium/approved`. Do not restyle.

### Grass

- One colour map and one set of 5.6 m bands along the pitch. The map holds only 3 % of the band contrast; the shader adds `1 + 0.15 * band(x) * viewDirection.along`, so light and dark swap when seen from the other end (`stadium_turf.py`).
- Near blades are opaque single triangles in 1 m patches (four shapes, drawn instanced), coloured from the same ground map. Rings from the camera: Normal quality 11.5 / 17 m, High 6.5 / 13 / 22 m (`grass.json`).
- Low: no blades, only the map and the detail texture. Normal: 38,603 triangles in the batting view (31,800 blades, 6,803 at the pitch edge). High: not measured on the exported patches.
- The popping crease beside the strip is painted on blades: vertex alpha 0 means chalk.
- Wind: move only the tip vertex, 3 to 6 mm, by a slow noise over world position. Cloud shadows: one soft noise texture, 120 m wide, moving 4 m/s, darkening ground, blades and crowd by up to 18 %.

Effects for the Unity stage, all pooled, at most 200 alive: grass flick (6 to 10 blade triangles, bat or ball or boot on turf, 0.5 s), dust puff (one soft card tinted from the pitch map, 0.4 s, larger on Dusty), dew trail (a fading dark-to-light strip behind the ball, only mornings and nights).

### Pitch

- Own mesh with a cut edge, map 2048 x 4096 for 4 x 24 m, normal and gloss in a second map, loose clods as a small mesh. Four looks: `standard`, `green`, `dusty`, `flat`. Only one is loaded.
- Chalk: bowling crease on the stump line, popping crease 1.22 m in front, return creases, all partly worn away.

### Wickets

- Five pieces per end: `Wicket_<North|South>_Stump_L/M/R`, `_Bail_L/R`, 1,706 triangles a set, one material. Stump pivots are at the base, bail pivots in the centre. Property `collider` says capsule or box.
- `lit` 0 to 1 per piece, 0 by default. In the shader: emission = LED mask x red x lit, and the white shell is multiplied by red with the same factor, or floodlights turn the glow pink. Flash for 0.25 s after the hit, then steady. Nothing moves or glows before the break.
- Glow is additive cards: one per piece and one flat on the clay. No real light.

### Day and night

- Day: CC0 sky photo and one sun. Night: dark blue sky, four towers, the emission map `sg_trim_emit.png`, glow cards on the lamps. All numbers in Unity axes: `out/stadium/light.json`.
- The game loads one or the other. Night adds the emission map (1.2 MB) and swaps sky and lightmaps.
- Baked lightmaps do not exist yet. The previews are ray traced (Cycles), so light on the phone depends on that bake.

### Delivery: `Tools/Blender/out/stadium`

Made by `export_stadium_phone.py`. FBX in metres, Y up, origin mid-pitch, pitch along Z, +Z = Pavilion End. Check after import: `Wicket_North_Stump_M` must be at (0, 0.012, 10.06).
`materials.json` (textures, tiling, colour, smoothness, emission, cut-out, lit wicket), `light.json`, `pieces.json` (triangles, LOD distance, occluder, collider), `grass.json`, `seats.json`, `walkers.json`.

| File | Pieces | Triangles, LOD0 | Largest piece |
|---|---|---|---|
| Stadium_Stands | 83 | 57,010 | 2,652 |
| Stadium_Surroundings | 39 | 28,514 | 2,776 |
| Stadium_Pavilion | 14 | 4,854 | 1,438 |
| Stadium_Floodlights | 4 | 2,872 | 718 |
| Stadium_MediaCentre | 2 | 1,808 | 1,038 |
| Stadium_Boundary (boards, fence, rope) | 36 | 1,388 | 80 |
| Stadium_Field (turf, screens, clock) | 5 | 790 | 272 |
| Pitch | 2 | 3,568 | 2,600 |
| Wickets | 10 | 3,412 | 382 |
| Grass (each patch once) | 14 | 24,533 | 4,954 |
| Crowd (25,091 people) | 30 | 50,182 | 3,672 |
| **All** | **239** | **178,931** | **4,954** |

Materials: 8. Texture memory, ASTC 6x6 with mipmaps, one pitch look loaded: about 24 MB by day, 25 MB by night, plus the sky and lightmaps.

## 6. Crowd

| Layer | Where | What |
|---|---|---|
| A | Most seats | One flat cut-out per person from an atlas of rendered 3D people. It faces the field; the shader picks the frame. One mesh per bay, one draw each |
| B | First rows, close cameras | Low-poly 3D people, same actions |
| C | 30 to 60 people | Fuller 3D people who stand up, walk the aisles, carry drinks and sit down, plus stewards |

Shader inputs per person: seat position, facing, person number, random phase, distance along the ground (for the wave).
Global inputs: time, excitement 0-1, position and time of the last boundary. Someone stands when
`time - boundaryTime > distance / waveSpeed + small random delay`, so a boundary sends people up in a wave from where the ball went.

### Measured (27 December 2026)

| Camera | Stadium | Crowd | Ground, pitch, wickets, pitch edge | Grass patches |
|---|---|---|---|---|
| Budget | 80,000 / 30 draws | 60,000 / 10 | 40,000 / 6 | in the ground figure |
| Batting, to the Media Centre | 16,940 / 40 | 6,186 / 4 | 11,019 / 17 | 31,800 |
| Batting, to the pavilion | 11,027 / 40 | 3,066 / 5 | 11,019 / 17 | not measured |
| Wide, from the pavilion | 52,531 / 117 | 31,190 / 16 | 9,957 / 17 | none |
| Aerial (menu) | 80,390 / 197 | 50,182 / 30 | 9,957 / 17 | none |

Triangles / draw calls. Over budget: ground with grass in the batting view (42,819 of 40,000) and the draw calls. Pieces share 8 materials,
so the SRP Batcher makes these draws cheap, but measure on a phone; joining Structure, Roof and Details of a bay is the next saving.

"Drawn" counts every piece that touches the view, as a phone does, without occlusion culling. Seats in the model: 26,995; the real ground holds about 31,000.
Crowd textures: 24 people x 10 frames in one 2048 x 4096 atlas. 48 walkers and 14 stewards follow `walkers.json`.

## 7. Not confirmed

- Heights other than the Compton and Edrich (24 m) and the "15 m" under the Media Centre. They are scaled from photos, likely within 1 to 2 m.
- Exact row counts and seat pitch per tier. Set from tier depth.
- Exact position of the Test pitch across the square. The origin is placed 1.5 m from the middle of the mapped outline.
- The finished look of the new Allen Stand: only drawings and one site visualisation were found.
- Current screens on the Tavern/Allen side after the 2025-26 works.
- Rear elevations of the Tavern and Grand: few photos.

## 8. Sources

- Map outlines: OpenStreetMap contributors (ODbL), read 26 December 2026. The game credits must carry "(c) OpenStreetMap contributors".
- [Wikipedia, Lord's](https://en.wikipedia.org/wiki/Lord%27s): history, slope, capacity, architects.
- [MCC news, Allen Stand redevelopment](https://www.lords.org/lords/news-stories/redevelopment-of-the-historic-allen-stand-at-lord-s-begins),
  [Buro Happold, Allen Stand](https://www.burohappold.com/projects/lords-allen-stand/),
  [Building Design](https://www.bdonline.co.uk/news/wilkinson-eyre-gets-go-ahead-for-lords-cricket-ground-scheme/5129346.article).
- [WilkinsonEyre, Compton and Edrich](https://wilkinsoneyre.com/projects/compton-edrich-stands-lords-cricket-ground-london),
  [designboom](https://www.designboom.com/architecture/wilkinson-eyres-pair-new-stands-unrivalled-views-lords-cricket-ground-10-05-2021/).
- [Populous, Warner Stand](https://populous.com/project/the-new-warner-stand-at-lords-cricket-ground),
  [AHEC, Warner Stand beams](https://americanhardwood.org/en/examples/our-projects/the-warner-stand/making).
- [Lord's Media Centre, ESPNcricinfo](https://www.espncricinfo.com/page2/content/story/78023.html),
  [David Miller Architects via theB1M](https://www.theb1m.com/video/lords-media-centre-when-cricket-met-bim).
- Photos viewed, not copied: architects' pages above, [Grimshaw](https://grimshaw.global/), Jason Hawkes aerials,
  [Wikimedia Commons category](https://commons.wikimedia.org/wiki/Category:Lord%27s_Cricket_Ground) including 2024 to 2026 match photos.

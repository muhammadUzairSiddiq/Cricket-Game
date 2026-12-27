# Performance rules for models, textures and crowd

Decided 2026-12-27. Target: steady 60 fps on a mid-range Android phone, 30 fps option for weak ones, and a High setting for strong ones.
The figures are starting budgets. Measure them on a real phone once the models are in Unity, then adjust.

## Budget for one frame

| Part | Triangles on screen | Draw calls |
|---|---|---|
| Striker (nearest player) | 30k | 4 |
| Bowler | 20k | 4 |
| Up to 11 fielders, umpire, non-striker | 3k each, 40k total | 1-2 each |
| Stadium in view | 80k | 30 |
| Crowd | 60k | 10 |
| Ground, pitch, near grass | 40k | 6 |
| **Total** | **about 270k** | **about 90** |

Texture memory: about 250 MB, ASTC compressed. One real-time shadow light with a short shadow distance; the stadium's light is baked.

## Kits

- One shirt mesh and one trouser mesh for each body base, same UVs everywhere. **The kit is only a texture.**
- One kit = one 1024 colour map with a mask (main colour, second colour, trim). Folds and cloth detail live in one shared normal map.
- Name and number are drawn from a small shared atlas onto a reserved area, so no texture is needed per player.
- Every team has its own kit; players in a team share the material, so they batch.
- Skin, face, hair and equipment use separate shared materials. Only the kits of the two teams playing are loaded.

## Players

- LOD0 30k (batting and bowling cameras, menu), LOD1 10k, LOD2 3k, LOD3 1k. Same skeleton, fewer bones at LOD2 and beyond (no fingers or face).
- Facial expressions only on LOD0 and LOD1. Hair cards at LOD0, solid hair at LOD2 and beyond.
- Animators stop or slow down when off screen or far away. At most 2 bone influences per vertex at LOD2.

## Stadium

- **Never one long mesh.** Split every stand into bays of about 15-20 m, and each bay into: structure, roof, seats, details, crowd anchor.
- Each piece has its own bounds and pivot, a name such as `Mound_Bay03_Seats`, and LODs. Repeated pieces (seats, lamps, rails) are instanced from one mesh.
- Camera culling hides everything outside the view. Baked occlusion culling hides what stands behind other stands: concourses, outer walls, the town.
  Large solid shapes are the occluders; rails, seats and people are occludees only.
- An open ground hides little from its own middle, so LODs and instancing matter more than occlusion for the batting view.
- Inner faces that no game camera can see are deleted. The outside of the ground is a light version, as only menu flights show it.
- Shared atlases: at most 8 stadium materials. Lightmaps baked.

## Crowd

- Cut-outs: one atlas, one material, GPU instancing per bay, animation in the shader, no Animator and no script per person.
- Near 3D people: animation baked to texture, instanced. Walkers: at most 60, about 12 with real skeletons near the camera.
- Low: fewer people and slower frames. Bays outside the view cost nothing.

## Physics

- The ball only tests against simple colliders: ground plane, stumps, bat, boundary, barrier shapes. **No mesh colliders on the stadium or crowd.**
- The crowd, players' cloth and grass have no physics. Grass and dust are pooled particles, at most 200 alive.

## Checks before a model is accepted

Triangle, material, texture and piece counts reported; kit swap shown with two textures on one mesh; largest single stadium piece under 6k triangles.

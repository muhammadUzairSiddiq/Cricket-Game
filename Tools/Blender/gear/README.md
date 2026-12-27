# Bats and balls

1. `stickers.ps1 -Out <stickers>` draws the bat labels and the ball print.
2. `gear_textures.py <ambientCG folder> <stickers> tex` makes the maps (add `ball` or `bat` for one half). Uses Wood095 (ambientCG, CC0).
3. `build_gear.py` makes the pictures, or `Bat.fbx`, `Ball.fbx` and `gear.blend` in `../out/gear` with the shot name `export`.
4. `pack_phone.py` packs the maps for the game. Then in Unity: "Cricket Game > Players > Import Bats and Balls".

New bat: one line in `$bats` (stickers.ps1), one in `GRIP` (gear_textures.py), one in `NAMES` (build_gear.py).

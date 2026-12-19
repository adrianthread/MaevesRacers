# Notes for AI agents and contributors

## How we work: design first, then build

Adrian and Maeve agree the design **before** anything is built.

1. Write the proposed design in plain words (what the track looks like, the stunts, the
   power-up, the finish). Mark anything you guessed.
2. Wait for Adrian to say **build**. Don't start a new track or a big change before that.
3. Build it, then list what you added beyond the agreed design so he can keep or drop it.
4. Record the agreed design in [DESIGN.md](DESIGN.md).

Small fixes to existing behaviour (bugs, things Adrian already asked for) don't need a design
round. Never remove a feature listed in DESIGN.md without asking.

Keep it original and kid-friendly: no copied games, characters, logos or music.

## Code layout

- Each track is **one self-contained HTML file** (inline CSS + JS, three.js r128 from a CDN).
  There is no bundler, no npm, no build step. Keep it that way so the files can be opened and
  shared easily.
- `index.html` is the menu. It loads a track into a full-screen `<iframe id="play">`.
- Each track has a **Tracks** button (`#home`). In an iframe it posts `{race:'home'}` to the parent;
  opened directly it goes to `index.html`.
- Car choice is saved in `localStorage` under `dinoCar` as `{carColor, carShape}` and read by every
  track, so a new track should read and write the same key.
- Models are loaded with `THREE.GLTFLoader().load('cars.json' / 'dinos.json')`, raced against a
  timeout, with fallback primitive shapes if loading fails. Keep the fallback.
- Model node names the code animates: `WheelFL`, `WheelFR`, `WheelBL`, `WheelBR` (cars);
  `Neck`, `Head`, `Jaw`, `LegL`, `LegR`, `WingL`, `WingR` (dinos). Don't rename them in the Blender
  script without updating the tracks.

## How to add a track

1. Agree the design (above).
2. Copy the closest existing track (`desert.html` or `dino.html`) to `<name>.html`. Keep the
   car picker, the `dinoCar` localStorage key, the `#home` Tracks button and the model loading.
3. Take a screenshot of the track (about 16:9, JPEG) and save it as `<name>.jpg`.
4. In `index.html`:
   - add a card for the track (copy an existing card, point it at `<name>.html` and `<name>.jpg`);
   - add `'<name>'` to the hash checks in `start` and the `hashchange` handler
     (they currently only accept `desert` and `dino`).
5. Add the track's design to DESIGN.md and a row to the table in README.md.
6. Test it served over HTTP (see README), from the menu and opened directly.

## Regenerating the 3D models

See [blender/README.md](blender/README.md). Short version: run `blender/blender-models.py`
with the `bpy` Python module to write `.gltf` + `.bin` files, then `blender/blender-embed.py` to
turn each into a single `.json` with the buffers embedded, and copy them to the repo root.

## Gotchas

- Opening `index.html` from `file://` won't load the models (browser blocks the request). Serve it.
- The `.json` model files are glTF with a different extension. They were originally used where
  `.glb` files couldn't be served; the extension is kept so all tracks agree.
- Racing is tuned so Maeve usually wins. If you change speeds, keep the AI a little slower than
  the player overall.
- The terrain is carved below the road; if you move the road, make sure hills don't poke through.

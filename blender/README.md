# Blender model pipeline

The cars and dinosaurs are built from code with Blender's Python API, so they can be changed
and rebuilt without opening Blender by hand.

- `blender-models.py` builds every model and exports two glTF files (`GLTF_SEPARATE`, so a
  `.gltf` plus a `.bin`):
  - `cars.gltf`: the 4 car shapes (race car, monster truck, jungle jeep, spiky dino car).
    Body colour is set by the game at runtime.
  - `dinos.gltf`: the dinosaurs (long-neck, T-rex variants including the scary runner
    `trexScary`, stegosaurus, pterodactyl).
- `blender-embed.py` inlines the `.bin` buffer into the glTF as base64 and writes one file.

Coordinates in the script are written in the game's space (x right, y up, z forward); the `B()`
helper converts to Blender's z-up and the exporter converts back.

## Rebuild

You don't need the Blender app. The `bpy` module from pip works headless (it needs a matching
Python version; check the `bpy` package page on PyPI):

```sh
pip install bpy
mkdir -p out
python blender/blender-models.py out
python blender/blender-embed.py out/cars.gltf cars.json
python blender/blender-embed.py out/dinos.gltf dinos.json
```

Or with the Blender app: `blender --background --python blender/blender-models.py -- out`
(the script reads the output folder from the last argument).

Then load both tracks and check the cars, wheels and dinosaur animations still work.
Animated parts are found by node name (`WheelFL`... `Neck`, `Head`, `Jaw`, `LegL/R`, `WingL/R`),
so keep those names.

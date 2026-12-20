# Maeve's Racers

A 3D car racing game designed by Maeve and her dad Adrian, built in the browser with three.js.
Pick a track, pick your car, hold **Go** and race two computer cars to a big finish with
cheering, confetti and fireworks.

| Saturn Speedway | Nile Adventure | Dino Lagoon |
|---|---|---|
| ![Saturn Speedway](space.jpg) | ![Nile Adventure](nile.jpg) | ![Dino Lagoon](lagoon.jpg) |

## Play it

Serve the repository root locally with `python -m http.server 8000` and open [the track menu](http://localhost:8000/). GitHub Pages can also serve the repository root. The separate offline edition bundles the scripts and car models in one HTML file.

## Tracks

| Track | File | Menu link |
|---|---|---|
| Saturn Speedway | `space.html` | `#space` |
| Nile Adventure | `nile.html` | `#nile` |
| Dino Lagoon | `lagoon.html` | `#lagoon` |

The four Blender cars load from `cars.json`. The space car and Dino Lagoon wildlife are built in Three.js. See [the model pipeline](blender/README.md) and [design notes](DESIGN.md).

## External dependencies

Everything is local except these CDN files, loaded by each track:

- three.js r128: `https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js`
- GLTFLoader for r128: `https://cdn.jsdelivr.net/npm/three@0.128.0/examples/js/loaders/GLTFLoader.js`
- Google Font "Baloo 2"

Keep the three.js version pinned at r128 unless you update every track and test it, because the
code uses the old global `THREE` build (`examples/js`, not ES modules).

## Camera and cars

Drag with either mouse button to orbit in the car picker or during a race. Scroll after dragging to zoom. Press C or Escape or click Reset view to resume automatic camera control. Hold Space or W to drive while looking around.

Nile Adventure and Dino Lagoon add moving wheel details, lights and twin exhaust jets to the four cars. The extra geometry is created in finishCar in each track.

## Saturn Speedway and stadium finishes

Choose Saturn Speedway from the menu, open #space, or serve space.html directly. Hold GO or Space and use the same controls as the other upgraded tracks. Drag to orbit, scroll to zoom and press C to reset. The lunar circuit includes neon hoops, a comet boost, a jump through a plasma ring and an astronaut stadium.

Dino Lagoon, Nile Adventure and Saturn Speedway share seven tiers of animated fans, floodlights, a scoreboard, confetti and fireworks.

## Space car and automatic camera return

Select Space car in Saturn Speedway, Dino Lagoon or Nile Adventure. After a mouse drag, the camera holds for three seconds and eases back over one second. Scrolling restarts the delay. C resets immediately.

## USB DualSense

Open the game in a focused Chrome or Edge tab and press a controller button. The menu highlights a track when a standard gamepad connects. Use the D-pad or left stick and Cross to open a track. In the garage use left/right or L1/R1 for the car, up/down for colour and Cross or Options to start. Hold R2 or Cross for Go. Tap left or right to move one lane. Release the stick between changes. Circle goes back to tracks, Triangle toggles sound, and Cross at the finish opens the garage for another race. On all three tracks the right stick moves the camera and R3 resets it. The camera returns automatically after three seconds. If audio is silent, click inside the race to enable browser audio.

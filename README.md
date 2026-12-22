# Zero-G Slurp

Entry for the make.fun bounty "Corgi Astronaut Slurping Ramen in Zero Gravity".

A cheerful corgi in a tiny white spacesuit and glass helmet floats in a
space-station cabin, slurping instant ramen with chopsticks while noodles,
a halved egg, and a narutomaki slice drift weightlessly around it. Behind
the corgi, a big round window looks out on Earth, stars, and a crescent moon.

`main.py` is a pure-stdlib Python renderer (no dependencies): it rasterizes
the flat illustration with ellipses, polygons, capsules, and wavy noodle
strands at 2x resolution, downsamples for anti-aliased edges, and writes a
1024x1024 PNG to `/output/entry.png`.

Run it with:

```sh
python3 main.py
```

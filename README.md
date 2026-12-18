# Robot Bake Bread

[![make.fun bounty](https://make.fun/badge/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef.svg)](https://make.fun/bounty/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef?utm_source=github&utm_medium=readme&utm_campaign=makefun_bounty)
[![rank](https://make.fun/badge/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef/lebahclipper/robot-bake-bread/rank.svg)](https://make.fun/bounty/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=makefun_bounty)
[![reward](https://make.fun/badge/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef/lebahclipper/robot-bake-bread/reward.svg)](https://make.fun/bounty/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef?utm_source=github&utm_medium=readme&utm_campaign=makefun_bounty)

Entry for the make.fun bounty **"One Image: A Friendly Robot Trying to Bake Bread"**:
a tiny, earnest kitchen robot dusted in flour proudly holds up a hilariously
lopsided sourdough loaf — one side puffed tall, the other flopping over the
tray — in a warm little kitchen.

`main.py` is pure Python standard library (no Pillow, no network). It paints
the scene procedurally into a 2x supersampled pixel buffer, box-downsamples
to 1024x1024, and encodes the PNG by hand. Fully deterministic.

## Run locally

```sh
MAKEFUN_OUTPUT_DIR=/tmp/robot-bake-out python3 -P -s main.py
# writes /tmp/robot-bake-out/entry.png (1024x1024)
```

Without `MAKEFUN_OUTPUT_DIR` it writes to `/output/entry.png`.

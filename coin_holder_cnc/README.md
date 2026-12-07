# Challenge Coin Holder: "LS1 Kelly" (Onefinity CNC)

Plain G-code for the Onefinity/Buildbotics controller. The G-code uses **inches** (G20).

## One bit for everything
**3.175 mm (1/8") 2-flute ball nose.** There are no tool changes.

- The plaque cut-out goes **0.53" (13.5 mm) deep**, so the bit needs a cutting (flute) length of **14 mm or more**. If yours is shorter, see "Short bit?" below.
- The ball nose leaves a small rounded edge (about 1.6 mm radius) where the walls meet the floor. On the plaque, that looks like a softly carved sign.

## Wood and feeds
Feeds are set for semi-hardwoods (poplar, alder, soft maple, cherry), and they're fine for pine. For hard maple or walnut, set `FEED_SCALE = 0.8` in `generate.py` and re-run it, or turn down the feed override on the controller.

| | Value |
|---|---|
| Router speed | 18,000 RPM (Makita dial about 3.5–4) |
| Feed | 70 ipm (1780 mm/min). Slots use 60 ipm |
| Plunge | 20 ipm |
| Depth per pass | 1.6 mm. The hidden pocket floor uses 2.2 mm |

## Parts
| Part | Blank size (X × Y × Z) |
|---|---|
| Base: flat, 4 coin slots on each side of the plaque | 22 × 7 × 1 in |
| Plaque: raised crossed keys and "LS1 Kelly" | 6 × 7 × 1/2 in |

The finished plaque is 5-1/4 × 6-1/4 in. It glues into a 1/4" deep pocket in the base and stands 1/4" proud.

## Zero (every file)
- **X0 Y0** = front-left corner of the blank. On the base, the long side runs along X.
- **Z0** = top of the blank.

## Run order
| # | File | Est. time |
|---|---|---|
| 1 | `plaque_ballnose_background_and_cutout.nc` | ~18 min |
| 2 | `base_slots_pocket_ballnose.nc` | ~28 min |

## Before gluing
**Sand a small chamfer (about 2 mm, 1/16") around the bottom edge of the plaque.** The ball nose leaves a rounded edge at the bottom of the pocket walls. Without the chamfer, the plaque would rest on that edge and not sit flat. The chamfer also removes the little lip the ball nose leaves around the bottom of the cut-out.

## Base geometry
- Flat top, 1" thick.
- 4 coin slots on each side, evenly spaced 1-3/4" apart, centered at Y = 7/8, 2-5/8, 4-3/8 and 6-1/8 in.
- Each slot is **6 mm wide**: two side-by-side passes of the 3.175 mm bit. Slots are 3/8" deep with a rounded bottom, and run from X 0.75–8.0 and 14.0–21.25 in.

## Speed-ups in these files
- The bit stays down and moves straight to the next pass whenever that path stays inside the area being cut.
- Ramped entries instead of plunges. The plaque cut-out ramps continuously from pass to pass. The slots ramp end to end in a back-and-forth order.
- Roughing passes use a wide stepover. Only the final, visible plaque background uses a fine one, which leaves ridges of about 0.1 mm.
- The hidden pocket floor uses a wide stepover and deeper passes.
- Rapids run at **0.1" above the work**. Keep clamps and hold-downs lower than the top of the blank, or outside the cutting area.
- Option: change `POCKET_D` to 0.125 to cut the pocket only 1/8" deep, which saves about 5 more minutes.

## Short bit?
If your ball nose cuts less than 14 mm deep, change `PLQ_T` to `0.375` (a 3/8" plaque blank) and re-run `generate.py`. Or stop file 1 after the carving and cut the plaque out on a bandsaw.

## Text
The text is DejaVu Sans with extra letter spacing. Its open letter shapes let a 1/8" bit cut the inside of the "e" cleanly; bold fonts filled in.

## Changing it
Edit the settings at the top of `generate.py`, then run `python3 generate.py`. It needs `shapely`, `matplotlib` and `numpy`. It rewrites the .nc files and the `preview_*.png` simulations.

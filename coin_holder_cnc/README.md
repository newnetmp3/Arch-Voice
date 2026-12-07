# Challenge Coin Holder: "LS1 Kelly" (Onefinity CNC)

Plain G-code for the Onefinity/Buildbotics controller. The G-code uses **inches** (G20), but it's planned for **metric bits**.

## Bits
| Bit | Used for |
|---|---|
| **6 mm** 2-flute flat end mill (upcut or compression) | Plaque background, plaque cut-out, base slots and pocket |
| **2 mm** 2-flute flat end mill | Plaque detail in tight spots |

A 1.5 mm bit works too: set `T2` in `generate.py` (the values are in the comment there) and re-run it. A 1/8" (3.175 mm) bit is too big for the gaps between the key teeth.

## Wood and feeds
Feeds are set for semi-hardwoods (poplar, alder, soft maple, cherry), and they're fine for pine. For harder woods like hard maple or walnut, set `FEED_SCALE = 0.8` and re-run, or turn down the feed override on the Onefinity.

| Bit | Router speed | Feed | Plunge | Depth per pass |
|---|---|---|---|---|
| 6 mm | 18,000 RPM (Makita dial ~3.5–4) | 100 ipm (2540 mm/min), slots 80 ipm | 30 ipm | 3.3 mm |
| 2 mm | 24,000 RPM (dial ~5) | 45 ipm (1140 mm/min) | 12 ipm | 1.5 mm |

## Parts
| Part | Blank size (X × Y × Z) |
|---|---|
| Base: flat, 4 coin slots on each side of the plaque | 22 × 7 × 1 in |
| Plaque: raised crossed keys and "LS1 Kelly" | 6 × 7 × 1/2 in |

The finished plaque is 5-1/4 × 6-1/4 in. It glues into a 1/4" deep pocket in the base and stands 1/4" proud.

## Zero (every file)
- **X0 Y0** = front-left corner of the blank. On the base, the long side runs along X.
- **Z0** = top of the blank. Re-zero Z after every bit change.

## Run order
| # | File | Bit | Est. time |
|---|---|---|---|
| 1 | `plaque_A_6mm_background_and_cutout.nc` | 6 mm | ~4 min |
| 2 | `plaque_B_2mm_detail.nc`: **don't unclamp between A and B** | 2 mm | ~7 min |
| 3 | `base_slots_pocket_6mm.nc` | 6 mm | ~9 min |

The plaque is cut out with tabs before the detail pass, so it needs only one bit change. To save another change, run the base file right after plaque file A while the 6 mm bit is still in. Then do plaque file B last, without moving the plaque blank.

## Speed-ups in these files
- Fewer, deeper passes: the plaque background clears in one 1/8" pass, and the slots in 3 ramps.
- The bit stays down and moves straight to the next pass whenever the path between them stays inside the area being cleared. That avoids retracting and plunging.
- The 2 mm bit only cuts where the 6 mm bit can't reach.
- Ramped entries instead of slow plunges. The plaque cut-out ramps continuously from pass to pass, and the slots ramp end to end in a back-and-forth order.
- Rapids run at **0.1" above the work**, so keep clamps and hold-downs lower than the top of the blank, or outside the cutting area.

## Base geometry
- Flat top, 1" thick.
- 4 coin slots on each side, evenly spaced 1-3/4" apart, centered at Y = 7/8, 2-5/8, 4-3/8 and 6-1/8 in.
- Slots are 6 mm wide × 3/8" deep. They run from X 0.75–8.0 and 14.0–21.25 in.
- The plaque pocket in the center is 1/4" deep. It's cut with the same 6 mm bit as the plaque, so the fit stays the same.

## Finishing
- Paint or stain the plaque background if you like, then sand the raised keys and letters back to bare wood.
- Dry-fit the plaque, glue it into the pocket, and finish with oil or poly.

## Changing it
Edit the settings at the top of `generate.py`, then run `python3 generate.py`. It needs `shapely`, `matplotlib` and `numpy`. It rewrites the .nc files and the `preview_*.png` simulations.

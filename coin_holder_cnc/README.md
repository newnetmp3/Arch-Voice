# Challenge Coin Holder: "LS1 Kelly" (Onefinity CNC)

All files use **inches** (G20) and absolute coordinates. They are plain G-code for the Onefinity/Buildbotics controller.

## Parts
| Part | Wood | Blank size (X × Y × Z) |
|---|---|---|
| Base (4 stepped coin rows, full-height ends and center) | Walnut | 22 × 7 × 1-3/4 |
| Center plaque (raised crossed keys + "LS1 Kelly") | Maple or cherry | 6 × 7 × 1/2 |

Finished plaque: 5-1/4 × 6-1/4 × 1/2. It glues into a 1/4" deep pocket in the base and stands 1/4" proud.

## Zero (every file)
- **X0 Y0** = front-left corner of the blank. For the base, the long side runs along X and the low front step is at Y0.
- **Z0** = top of the blank.
- After every tool change, re-zero Z on an uncut spot on top of the blank.

## Run order
| # | File | Bit | Est. time |
|---|---|---|---|
| 1 | `plaque_1_background_quarter_inch.nc` | 1/4" flat end mill | ~12 min |
| 2 | `plaque_2_detail_sixteenth_inch.nc` | 1/16" flat end mill | ~34 min |
| 3 | `plaque_3_cutout_quarter_inch.nc` | 1/4" flat end mill | ~2 min |
| 4 | `base_steps_slots_pocket_quarter_inch.nc` | 1/4" flat end mill | ~75 min |

The times are estimates from feed rates. Feeds: 60 ipm for the 1/4" bit and 30 ipm for the 1/16" bit, with conservative depth per pass. Set the router to about 18–20k RPM (dial 4–5 on a Makita).

## Base geometry
- Four rows, 1-3/4" deep each, each one 3/8" higher than the row in front of it.
- Each row has a 1/4" wide × 1/4" deep coin slot along the back edge, so coins lean against the next step up.
- The back row's slot is centered at Y = 6".
- Coin sections run X 0.75–8.0 and X 14.0–21.25. The 3/4" end blocks and the 6" center block stay at full height.

## Workholding notes
- On the base job, the bit enters from **in front of** the blank (Y < 0) and the collet runs close to the end blocks. Don't clamp the front edge or the ends. Use painter's tape + CA glue or double-sided tape, with screws or stops at the back edge only.
- The plaque cut-out uses 4 tabs that are 0.1" tall. It cuts 0.02" into the spoilboard.

## Finishing
- Round over the tops of the end blocks if you like, then sand.
- Paint or stain the plaque background (optional). A dark background makes the raised keys and name stand out.
- Glue the plaque into the pocket, then finish with oil or poly.

## Changing it
Edit the parameters at the top of `generate.py` (name text, sizes, feeds), then run `python3 generate.py`. It needs `shapely`, `matplotlib` and `numpy`. It rewrites the .nc files and the `preview_*.png` simulations.

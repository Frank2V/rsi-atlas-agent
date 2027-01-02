# When the 20 cm thermometer goes dark

If the shallow soil warms sharply today, how much will the temperature change 15 cm below it? Can the same model reconstruct a day a week into an outage? At that horizon, does a thermometer 30 cm below the missing probe supply information the shallow sensor misses?

This Physics research chain uses measured [USCRN Hourly02](https://www.ncei.noaa.gov/pub/data/uscrn/products/hourly02/) records. We mask readings at 20 cm and reconstruct the **last 24 hours** of the gap. The remaining probes report through the end of that day. This is retrospective gap filling. No actual equipment failure is assumed.

| Task | Gap | Working probes | Train / development episodes | Starter development RMSE in °C, panels 17 / 43 |
|---|---|---|---|---|
| [A · first day](tasks/node_a/public/task.md) | 24 h | 5 cm | 66 / 32 | 0.22665 / 0.22665 |
| [B · sustained outage](tasks/node_b/public/task.md) | 168 h | 5 cm | 64 / 31 | 0.33312 / 0.31351 |
| [C · lower boundary](tasks/node_c/public/task.md) | 168 h | 5 and 50 cm | 62 / 33 | 0.24675 / 0.24456 |

A begins with a daily wave calibrated to the paired week. B carries forward the pooled heat response from A and tests what transfers when an interruption lasts a week. The short-gap adjustment is specific to A. The improvement studied in B becomes C’s starter. C asks for a matched ablation of the deeper measurement. Each method refits on the current task's training windows. Compare methods **within** a row. The episodes differ between rows.

## Replay the public starters

Run these commands from this directory with Python 3.11 or later and Docker. The build needs registry and package access. All experiment containers run offline.

```sh
python3 replay.py all --verify-only
docker build --provenance=false -t soil-heat:v1 image/
python3 replay.py all
```

Replace `all` with `a`, `b` or `c` to replay one cut. The final command checks the solver allowlists and runs training, inference and scoring in separate jobs. It checks development results against [recorded measurements](calibration/visible.json) at a tolerance of 1e-8 °C. The image tag is resolved once. See [image identity](image/README.md) for strict replay with the recorded image.

## Compare two development runs

With Python and NumPy installed, give the reviewer utility two prediction files for the **same task and episodes**. For example, for C, first use a control fitted without the lower signal and then a fit with the signal. Use the same model family, selection and resource budget.

```sh
python3 -B compare.py c without_lower/predictions.json with_lower/predictions.json
python3 -B -m unittest test_compare
```

Positive gains favor the second file. Check the per-panel RMSE gains, the median station gain and the number of sites improved. The script splits the change in mean squared error into changes in squared daily mean bias and within-day residual variance. A fit can recover the level yet miss the diurnal curve. The percentile interval resamples whole sites jointly across methods and panels for 20,000 draws. The five development sites limit inference. The interval describes the supplied predictions and ignores model selection.

## Data and independence

For each station and year we check the complete hourly UTC clock. The visible samples come from 2023. Starting on zero-based day 2, take the first 14 days of 24 consecutive 15-day slots. Require complete 5, 20 and 50 cm readings in [−80, 80] °C. Rotate the slots across cuts using a deterministic station offset. In the common 2023 screen require at least four qualifying windows per cut. In the separate A assessment require at least four A windows per station-year. Keep all eligible windows. A site and time window occur in at most one cut. Different stations can experience common weather.

The original screen of 46 candidate stations supplied ten training sites and five development sites. Training uses eight stations per panel. These panels overlap, and a grid search can select the same parameter for both. The reserved observations exclude both the development and earlier pilot stations. A uses separate years and stations after an earlier reference failed to generalize. B and C retain a shared 2023 assessment population with disjoint windows. A site contributes a single cluster even across multiple years. A shift of year and geography in A cannot be disentangled with this design. This sampling scheme and complete-profile selection limit geographic and weather coverage.

The [NCEI format guide](https://www.ncei.noaa.gov/pub/data/uscrn/products/hourly02/README.txt) defines the temperature columns. The public maps give visible identifiers, slots, URLs and file digests. Data are from a public archive, so matching by external lookup is possible. The evaluation uses offline execution and prohibits lookup or use of earlier releases. Each test case must be computed independently.

## Reviewer and solver material

Give a solver exactly the assigned `tasks/node_x/public/` subtree after checking its sibling allowlist. Keep this overview, the rest of the repository, other cuts, history and assessment materials out of the solver workspace. Only the public training and development sets include targets. See [verification and scoring](calibration/README.md) and [contributor disclosure](contribution_record.md).

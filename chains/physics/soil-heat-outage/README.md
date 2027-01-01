# When the 20 cm thermometer goes dark

A shallow temperature wave attenuates and arrives later as it travels down through soil. A day of observations might look periodic. A week can contain a cold front, rain or a change of phase. How long can an estimate calibrated before an outage follow this signal? When another sensor is available, does bracketing the missing depth help more than simply measuring closer to it?

This is a proposed **Physics** chain on measured USCRN profiles. Every cut reconstructs the final 24 hourly readings at 20 cm. The readings are masked for this experiment. There is no claim of a documented equipment failure.

| Cut | Outage | Signals during the outage | Training / development episodes | Starter development RMSE in °C, panels 17 / 43 |
|---|---|---|---:|---:|
| [A](tasks/node_a/public/task.md) | 24 h | 5 cm | 66 / 32 | 0.64791 / 0.63975 |
| [B](tasks/node_b/public/task.md) | 168 h | 5 cm | 64 / 31 | 0.38481 / 0.35012 |
| [C](tasks/node_c/public/task.md) | 168 h | 5 and 50 cm, plus 10 cm when available | 62 / 33 | 0.24675 / 0.24456 |

A asks what the daily approximation misses. B carries forward a response model that retains the forcing history and tests it over a longer outage. C carries forward a locally calibrated model and adds measurements. All three cuts share the station partitions and each model refits on its own training windows. **Compare methods within a row only.** At any given station the time windows are disjoint across cuts.

## Replay the visible starter

From this directory on a Docker host with Python ≥3.11, run the following commands.

```sh
python3 replay.py all --verify-only
docker build --provenance=false -t soil-heat:v1 image/
python3 replay.py all
```

Use `a`, `b` or `c` instead of `all` for one cut. The last command resolves the image ID once, runs three offline containers per cut and compares with [recorded visible scores](calibration/visible.json) at absolute tolerance 1e-8 °C. The allowlists cover the solver material only. A checksum failure or replay discrepancy stops the run. See [image identity](image/README.md) for strict replay.

## Experimental design

Each episode has seven days of paired observations before the outage. Evaluation uses a retrospective mask. Boundary measurements over the final day are known. The task does not forecast future weather. The metric first averages squared hourly errors within station, then averages stations, then takes a square root. The two training panels omit different pairs of stations. They share stations and measure sensitivity to the training sample.

We screened 46 continental US candidate sites from [USCRN Hourly02](https://www.ncei.noaa.gov/pub/data/uscrn/products/hourly02/). Each file must have a full UTC clock in 2023. We used 24 slots starting every 15 days on zero-based day 2 and retained the first 14 days of each with complete 5, 20 and 50 cm measurements in [−80, 80] °C. We rotated slots across cuts by station and required at least four eligible windows per cut. This left 25 stations. A fixed hash ordering assigned 10 to training, 5 to development and 10 to private evaluation. All eligible slots were retained. The 10 cm channel is null for a C episode if any of its hours is invalid. A station never changes partition. A station and time window pair can occur only once. The same calendar dates may occur at different sites. Site placement, incomplete profiles and weather-dependent missingness limit generalization.

The maps in each public directory give the visible WBAN identifiers, input URLs, SHA-256 values and slot numbers. The [NCEI format guide](https://www.ncei.noaa.gov/pub/data/uscrn/products/hourly02/README.txt) defines fields 34–37. The source is public, so external matching is possible. Offline scoring, separate station splits, opaque evaluation identifiers and the prohibition on lookups reduce that risk. No claim of immunity to memorization is made.

## Hand-off boundary

This directory is for reviewers. Give the solver **only** `tasks/node_x/public/` for its assigned cut after verifying the sibling allowlist. Do not mount this overview, sibling cuts, source archive, grading materials or the git checkout into an experiment. Development targets are visible by design. The frozen private assessment, source crosswalks for reserved cases, stronger references and negative fixtures are separate. [Local checks](calibration/README.md) and [contributor disclosure](contribution_record.md) describe what is ready and what remains.

# Anchoring the first missing day

A probe at 20 cm has stopped reporting. How well does the daily cycle predict the missing day when the weather changes? Yesterday's profile supplies a useful estimate and today's shallow trace may correct it. Does encouraging continuity help the entire day, or just the first hours? A good reconstruction might use only today's mean shallow temperature. How much does the **hourly pattern** add at a fixed mean?

## Observations

Each episode starts with 168 hours of simultaneous measurements. The 20 cm probe then stops. Use the full traces from the working probes, including the requested day. The problem is retrospective. There are no observations at 20 cm after index 167.

| Field | Depth | Zero-based indices, inclusive |
|---|---|---|
| `history` | 20 cm | 0–167 |
| `upper` | 5 cm | 0–191 |
| **Predict** | **20 cm** | **168–191** |

The source is Palecki et al. (2013), [USCRN Products](https://doi.org/10.7289/V5H13007), NOAA NCEI, Hourly02, visible 2023 subset accessed 2027-01-01. The evaluation also tests transfer to other years. [Bell et al. (2013)](https://doi.org/10.1175/JHM-D-12-0146.1) describes the network's soil observations. The supplied numbers are observations in °C. The outages are imposed for evaluation. Sensor error and site variation remain. These derived exercises carry no NOAA endorsement.

At a given station in a given year, each episode occupies a distinct 15-day slot. Different stations may share calendar dates. Entry zero is the mean for the UTC hour ending at 01:00 on 1 January plus 48 + 360 × slot hours. Each selected slot has a continuous fortnight of usable measurements. No value was interpolated. The supplied maps associate visible samples with their station and source file hashes. Use them for audit and station weighting only. The reserved stations have no overlap with either visible split. Treat repeated years at a station as one cluster. Complete-case selection can underrepresent difficult instrumentation and weather regimes.

## Starting point

Horton, Wierenga & Nielsen (1983), [Evaluation of Methods for Determining the Apparent Thermal Diffusivity of Soil Near the Surface](https://doi.org/10.2136/sssaj1983.03615995004700010005x), abstract and pp. 25–32. The paper evaluates ways to estimate apparent diffusivity from temperature records. We retain a single daily Fourier mode and use training stations to fit its prior. We neither reuse the reported parameters nor assume that the daily mean has reached equilibrium.

For angular frequency ω in radians per hour, the homogeneous heat equation predicts attenuation exp(−q) and lag q in radians at separation d, with q = d sqrt(ω/(2κ)). The starter converts diffusivity from mm²/s to m²/h, uses d = 0.15 m, and estimates the mean offset from the seven days before the outage.

For each of the seven complete days let U and Z denote the complex daily Fourier coefficients at 5 and 20 cm. The physical prior is H = exp(−q − iq). The starter estimates a local transfer as (mean(conj(U) Z) + λ H) / (mean(|U|²) + λ), using λ = 1 °C². This ridge estimate shrinks toward the prior on days with weak forcing. The first harmonic uses the convention 2/N and a negative sign in the forward transform.

The starting model averages this locally calibrated wave and the last complete 20 cm day with equal weights. It then adds the discrepancy between the last reading and the first blended prediction, multiplied at hour h by exp(−h/6), h = 1,…,24. The six hours are a heuristic relaxation time. The training grid minimizes error **after** these operations. The unanchored control sets this last correction to zero and repeats the same grid search. Check the sign of the phase shift and use the same evaluation hours in all comparisons.

## Mechanism test on validation

Does the continuity correction matter after its first decay time? Use the last 24 values of `history` as the persistence control. Compare the refitted unanchored blend to the anchored starter, in that order. For each panel report the full-day gain and the gains in **hours 1–6 and 7–24 of the gap**. Use the same stations and episodes in both windows. Report early gain minus late gain with a paired interval. Compare changes in daily level and shape as well. This measures the effect of the anchoring procedure including reselection of the prior. A separate comparison at a fixed prior can isolate its direct effect.

## Experiment and selection

The `assets` directory contains 66 training and 32 validation episodes, their `*_targets.json` files and source maps. The inputs use a `samples` array. The `labels` object is keyed by sample ID with `site` and a 24-value `target`. For each seed, train only on the eight stations selected by `panel` in `assets/prior_code/method.py` from the sorted list of ten. Validation targets are for diagnosis and selection only. Evaluate both seeds on the same five validation sites. This is a paired sensitivity test with overlapping training panels.

You may change the response model, parameter estimator and calibration. Use only the assigned data. Never pool panels, look up archive values or use station names, IDs, row order or other episodes as prediction features. Predict each episode independently. A single-episode replay and a permutation must agree with the original predictions within 1e-8 °C.

1. Replay the unchanged starter as trial 0. Before any new validation feedback, freeze the code and settings of one no-feedback alternative. Run it once as trial 1 under the same limits.
2. Use at most six attempts after trial 0. Trial 1, failed runs and each refitted control count. One attempt covers both panels. A deterministic diagnostic without another fit costs no attempt. Reserve space for the mechanism test.
3. Before each run log the hypothesis, parent snapshot, test and expected failure. Afterwards preserve code and input digests, elapsed time, failures, diagnostics and the decision. Retain counterevidence.
4. Select once by the lowest unrounded mean of the two validation RMSEs among all valid attempts including trial 0. Break ties by earliest trial. Keep the selected code and settings fixed. Report the mechanism test even if another method wins.

With the upstream `solve` runner, trial 0 is a comparator, never a runner ID. In attempt 1 evaluate the starter and the frozen alternative separately. Record both panels for each fit. Return the better checkpoint (starter on a tie) and include its predictor in that attempt. Select among positive runner IDs using the same rule. If trial 0 wins, record both scientific trial 0 and runner attempt 1. Use validation only to choose among completed fits, never to estimate parameters.

## After selection, separate the two parts of the shallow signal

Replay the **selected** checkpoint for each panel on validation, including if the starter wins. Use the same predictor and unchanged 20 cm targets throughout. Keep all paired hours intact. Substitute only the last 24 values of `upper`. Let day 0 be `upper[144:168]` and day 1 be `upper[168:192]`. In cell **ij** combine the mean of day i with the centered hourly values of day j. Use the original days for 00 and 11. Cell 11 must reproduce the selected predictions within 1e-8 °C. Run the three substitutions once each as separate prediction jobs after selection. Log their costs and checkpoint digests. They consume no fits and cannot change the winner.

For each panel let Lij be station-balanced **MSE** in °C², before the square root. Report all four losses. Average the two possible orders of restoring today's information.

- Mean contribution = ((L00 − L10) + (L01 − L11)) / 2.
- Pattern contribution = ((L00 − L01) + (L10 − L11)) / 2.
- Change in the pattern benefit at today's mean = (L10 − L11) − (L00 − L01).

Check that the first two add to L00 − L11. For each contrast give the panel values, their average and a paired station interval for that average. Keep the same draws across all four cells. Describe what the sign supports, including an uncertain or adverse effect. A substituted day may introduce an artificial jump at the gap. These comparisons measure sensitivity of a fixed predictor on observed outcomes. They cannot identify how soil would respond to a different weather event.

## Metric and uncertainty

For each panel average squared errors over the requested hours and episodes within each station. Average those station MSEs equally and take one square root. Gain means control RMSE minus candidate RMSE in °C. For the primary result compare the starter with the selected method over **all 24 hours and all stations**. Numerical success requires a gain strictly above 0.02 °C on each assessment panel. This practical floor carries no claim about instrument precision.

Decompose each day's MSE into squared mean error and error variance (denominator 24). Apply the same station weights. For a paired 95% interval, draw as many stations as observed with replacement 20,000 times (NumPy PCG64, seed 20270102). Reuse each draw across methods, panels and diagnostic subsets. For RMSE gains, recompute each panel's RMSEs before averaging gains and taking any difference. For the four input conditions use MSE throughout, averaging the two panel contrasts on each draw. Report the 2.5th and 97.5th percentiles. An interval spanning zero leaves the sign uncertain. Five validation sites and model selection limit inference. Diagnostics never change the ranking. See `rubric.json` for the 15/55/30 point allocation.

## Running a solution

Python 3.12 and NumPy 2.3.5 are available. Each stage has one CPU, 768 MiB, 60 seconds, at most 64 output files, 16 MiB of output and no network. Copy `assets/prior_code/` to a writable work area. Run `train.py` and `predict.py` separately with fresh output directories.

| Variable | Training | Prediction |
|---|---|---|
| `PC_PUBLIC` | This directory | Read the protocol here |
| `PC_OUT` | Write `model.json` | Write `predictions.json` |
| `PC_TRAINED` | Unused | Directory containing `model.json` |
| `PC_INPUTS` | Unused | Directory containing `inputs.json` with a `samples` array |

For validation copy `assets/validation.json` to `inputs.json` unchanged and run `python visible.py /path/to/predictions.json` from this directory after prediction. For `solve`, emit validation diagnostics from `train.py` after fitting, since the runner provides training artifacts as feedback. Include an experiment record with the report. The runner or `bind-submission` supplies `submission_identity.json` for the final package.

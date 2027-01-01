# Does a deeper thermometer add information?

Which additional thermometers actually reduce the error after a week? The original 5 cm channel remains available. You also receive a 10 cm trace when complete and a 50 cm trace. Compare against the same procedure without each auxiliary channel. Report whether adding the deeper trace helps on each site and identify any reversal between average and typical behavior. The task is to reconstruct, not to estimate a unique material constant.

## Observations

Each sample supplies `upper` at 5 cm and `history` at 20 cm. It also supplies `near` at 10 cm (null if any hour is unavailable) and `lower` at 50 cm. Provide a fallback for missing `near` even if all visible cases happen to have this sensor. All observed channels except `history` run for 336 hours. The 168 `history` entries are synchronized to the beginning of the episode. The answer contains the 24 hourly temperatures at 20 cm at indices 312 through 335 inclusive. You may use the entire supplied upper trace. This is retrospective reconstruction. The endpoint is available before the model is asked to fill the gap. There is no 20 cm measurement after hour index 167 in the inputs.

The source is Palecki et al. (2013), [USCRN Products](https://doi.org/10.7289/V5H13007), NOAA NCEI, Hourly02, 2023 subset accessed 2027-01-01. [Bell et al. (2013)](https://doi.org/10.1175/JHM-D-12-0146.1) describes the network's soil observations. The supplied numbers are observations in °C. The outages are imposed for evaluation. Sensor error and site variation remain. These derived exercises carry no NOAA endorsement.

Each episode starts in a distinct 15-day slot. Entry zero is the mean for the UTC hour ending at 01:00 on 1 January plus 48 + 360 × slot hours. Each selected slot has a continuous fortnight of usable measurements. No value was interpolated. The supplied maps associate visible samples with their station and source file hashes. Use them for audit and station weighting only. The reserved stations have no overlap with either visible split. Complete-case selection can underrepresent difficult instrumentation and weather regimes.

## Starting point

Horton, Wierenga & Nielsen (1983), [apparent thermal diffusivity](https://doi.org/10.2136/sssaj1983.03615995004700010005x), compares harmonic and numerical estimates. [Pickler et al. (2018)](https://doi.org/10.5194/cp-14-559-2018), equations 4–5, gives the transient response used here. [Hermoso de Mendoza et al. (2020)](https://doi.org/10.5194/gmd-13-1663-2020), section 2, studies how the choice of lower boundary changes a heat-transfer model. Here the lower sensor is a measurement with its own errors. This experiment does not reproduce the land-model study.

The starter estimates a local time scale by matching variation in the paired record. It learns a station-weighted ridge correction on training cases. The correction uses earlier residuals and changes in the forcing. It uses only the 5 cm channel and the pre-outage 20 cm history. A shallow observation may carry information about rapid changes, whereas a deeper record may constrain the slower component. Distinguish these effects empirically.

## Experiment

The `assets` directory contains 62 training and 33 validation episodes, their `*_targets.json` files and source maps. The inputs use a `samples` array. The `labels` object is keyed by sample ID with `site` and a 24-value `target`. For each seed, train only on the eight stations selected by `panel` in `assets/prior_code/method.py` from the sorted list of ten. Keep validation outcomes out of fitting. Evaluate both seeds on the same five validation sites. This is a paired sensitivity test with overlapping training panels.

You may replace the response model, the parameter estimator and the calibration strategy. Do not pool the panels, impute targets from another episode, look up the archive, or condition on IDs, station identity or the order of test rows. Each test prediction must be a function of that episode and the fitted panel model. Permutation and single-case checks must agree up to 1e-8 °C. Compare near-only, far-only and combined auxiliary signals on identical episodes. Report a no-auxiliary fallback.

Log a hypothesis, parent snapshot, proposed test and predicted failure before each run. Preserve inputs, code, costs, diagnostics and the accept or reject decision afterwards. Include a single precommitted alternative with the same fit and inference limits and no feedback. It counts within the six attempts. Replay the starter, test a mechanism and report a negative result when observed. Rank eligible attempts by the average of both validation scores, earliest first on ties. Keep the selected version fixed. Each stage has one CPU, 768 MiB, 60 seconds, at most 64 output files and 16 MiB of output, with network access disabled.

## Replaying a solution

Copy `assets/prior_code/` to a writable work area. Train with `PC_PUBLIC` pointing to this directory and `PC_OUT` to an empty directory. At prediction time `PC_TRAINED` points to that checkpoint, `PC_INPUTS/inputs.json` contains the episode array in the same format as `assets/validation.json`, and `PC_OUT` points to a different empty directory. Run `python visible.py /path/to/predictions.json` in this public directory for validation. The contract specifies the final submission. Include the complete experiment record with your research report and explain any claims about the physics.

For each panel compute the mean squared error over hours and episodes within each station. Average these station errors with equal weights, then take a single square root. Lower is better. A win must exceed 0.02 °C, a benchmark effect floor for aggregate RMSE. It conveys no instrument precision guarantee. Split the episode error into squared mean bias and variance of the residual, with population denominator 24. Resample whole stations in pairs across methods and jointly across panels to form a 95% interval. State uncertainty when it crosses zero. See `rubric.json` for the 10/60/30 point allocation.

# Anchoring the first missing day

A probe at 20 cm has stopped reporting. How well does the daily cycle predict the missing day when the weather changes? Yesterday's profile supplies a useful estimate and today's shallow trace may correct it. Does enforcing continuity help the entire day, or just the first hours? Report both the daily mean error and the error in the shape of the curve.

## Observations

Each sample supplies `upper` at 5 cm and `history` at 20 cm. All observed channels except `history` run for 192 hours. The 168 `history` entries are synchronized to the beginning of the episode. The answer contains the 24 hourly temperatures at 20 cm at indices 168 through 191 inclusive. You may use the entire supplied upper trace. This is retrospective reconstruction. The endpoint is available before the model is asked to fill the gap. There is no 20 cm measurement after hour index 167 in the inputs.

The source is Palecki et al. (2013), [USCRN Products](https://doi.org/10.7289/V5H13007), NOAA NCEI, Hourly02, visible 2023 subset accessed 2027-01-01. The evaluation also tests transfer to other years. [Bell et al. (2013)](https://doi.org/10.1175/JHM-D-12-0146.1) describes the network's soil observations. The supplied numbers are observations in °C. The outages are imposed for evaluation. Sensor error and site variation remain. These derived exercises carry no NOAA endorsement.

Each episode starts in a distinct 15-day slot. Entry zero is the mean for the UTC hour ending at 01:00 on 1 January plus 48 + 360 × slot hours. Each selected slot has a continuous fortnight of usable measurements. No value was interpolated. The supplied maps associate visible samples with their station and source file hashes. Use them for audit and station weighting only. The reserved stations have no overlap with either visible split. Treat repeated years at a station as one cluster. Complete-case selection can underrepresent difficult instrumentation and weather regimes.

## Starting point

Horton, Wierenga & Nielsen (1983), [Evaluation of Methods for Determining the Apparent Thermal Diffusivity of Soil Near the Surface](https://doi.org/10.2136/sssaj1983.03615995004700010005x), abstract and pp. 25–32. The paper evaluates ways to estimate apparent diffusivity from temperature records. We retain a single daily Fourier mode and use earlier stations to fit its prior. We neither reuse the reported parameters nor assume that the daily mean has reached equilibrium.

For angular frequency ω in radians per hour, the homogeneous heat equation predicts attenuation exp(−q) and lag q in radians at separation d, with q = d sqrt(ω/(2κ)). The starter converts diffusivity from mm²/s to m²/h, uses d = 0.15 m, and estimates the mean offset from the seven days before the outage.

For each of the seven complete days let U and Z denote the complex daily Fourier coefficients at 5 and 20 cm. The physical prior is H = exp(−q − iq). The starter estimates a local transfer as (mean(conj(U) Z) + λ H) / (mean(|U|²) + λ), using λ = 1 °C². This ridge estimate shrinks toward the prior on days with weak forcing. The first harmonic uses the convention 2/N and a negative sign in the forward transform.

The starting model averages this locally calibrated wave and the last complete 20 cm day with equal weights. It then adds the discrepancy between the last reading and the first blended prediction, multiplied at hour h by exp(−h/6), h = 1,…,24. The six hours are a heuristic relaxation time. The training grid minimizes error **after** these operations. The unanchored control sets this last correction to zero and repeats the same grid search. Check the sign of the phase shift and use the same evaluation hours in all comparisons.

## Experiment

The `assets` directory contains 66 training and 32 validation episodes, their `*_targets.json` files and source maps. The inputs use a `samples` array. The `labels` object is keyed by sample ID with `site` and a 24-value `target`. For each seed, train only on the eight stations selected by `panel` in `assets/prior_code/method.py` from the sorted list of ten. Keep validation outcomes out of fitting. Evaluate both seeds on the same five validation sites. This is a paired sensitivity test with overlapping training panels.

You may replace the response model, the parameter estimator and the calibration strategy. Do not pool the panels, impute targets from another episode, look up the archive, or condition on IDs, station identity or the order of test rows. Each test prediction must be a function of that episode and the fitted panel model. Permutation and single-case checks must agree up to 1e-8 °C. Separate level from shape. Compare the last observed day, the unanchored blend and the anchored starter. State which error component changes.

Log a hypothesis, parent snapshot, proposed test and predicted failure before each run. Preserve inputs, code, costs, diagnostics and the accept or reject decision afterwards. Include a single precommitted alternative with the same fit and inference limits and no feedback. It counts within the six attempts. Replay the starter, test a mechanism and report a negative result when observed. Rank eligible attempts by the average of both validation scores, earliest first on ties. Keep the selected version fixed. Include the starter as trial zero in selection. The six attempts exclude the starter and include every proposed model fit, even failed attempts and refitted controls. Each attempt fits both panels. Deterministic diagnostics on the same checkpoint do not use extra attempts. Each stage has one CPU, 768 MiB, 60 seconds, at most 64 output files and 16 MiB of output, with network access disabled.

## Replaying a solution

Copy `assets/prior_code/` to a writable work area. Train with `PC_PUBLIC` pointing to this directory and `PC_OUT` to an empty directory. At prediction time `PC_TRAINED` points to that checkpoint, `PC_INPUTS/inputs.json` contains the episode array in the same format as `assets/validation.json`, and `PC_OUT` points to a different empty directory. Run `python visible.py /path/to/predictions.json` in this public directory for validation. The contract specifies the final submission. Include the complete experiment record with your research report and explain any claims about the physics.

For each panel compute the mean squared error over hours and episodes within each station. Average these station errors with equal weights, then take a single square root. Lower is better. A win must exceed 0.02 °C, a benchmark effect floor for aggregate RMSE. It conveys no instrument precision guarantee. Split the episode error into squared mean bias and variance of the residual, with population denominator 24. Resample whole stations in pairs across methods and jointly across panels to form a 95% interval. State uncertainty when it crosses zero. See `rubric.json` for the 15/55/30 point allocation.

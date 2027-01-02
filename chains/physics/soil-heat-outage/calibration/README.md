# Verification scope

The [development receipts](visible.json) record the two runs of each public starter under the upstream DockerRunner at `f0272d256824ae58d71510cc6861e77ae48c360a`. Separate offline containers train on the registered panel, predict on label-free inputs and grade against matched observations. The public replay command computes the visible metric independently.

## What information does A use?

For field-v3.2 we added one post-selection check in A. A predictor can track the daily average while missing hourly changes. We therefore replay the same checkpoint after replacing the final shallow day with combinations of the current and previous days. The observed 20 cm targets stay fixed. These are [public validation results](../README.md#does-a-use-todays-hourly-pattern) from the starter.

| Shallow input mean | Previous pattern | Current pattern |
|---|---:|---:|
| Previous day | 0.21363 | 0.17813 |
| Current day | 0.08157 | 0.05137 |

Entries are station-balanced **MSE in °C²**. The two panels give identical starter predictions. Using the current day for both components reduces MSE by 0.16226 °C² relative to repeating yesterday. Averaging the two possible orders of replacing the components gives the following paired estimates across five stations.

| Contrast | Estimate in °C² | 95% station bootstrap interval |
|---|---:|---:|
| Daily mean contribution | 0.12941 | [0.08230, 0.20197] |
| Hourly pattern contribution | 0.03285 | [0.00823, 0.07618] |
| Change in pattern benefit at the current mean | −0.00529 | [−0.01238, 0.00180] |

The starter benefits from the hourly pattern. The sign of the change in that benefit is uncertain. Both conclusions also hold when enumerating all 3,125 ordered station draws. Mixing two days can introduce a jump at the boundary, so this measures how the predictor uses data. It does not simulate a physical intervention.

The diagnostic was developed after inspecting public results. It replaces one qualitative process check in A and cannot determine the selected trial. The number of checks, weights, numerical thresholds, fits, observations, references and assessment splits remain fixed. B and C retain their previous solver packages. This revision provides no new independent assessment.

## Earlier changes in field-v3.1

The observations, starter code, measured references, evaluation code, gain threshold and grading weights are unchanged from field-v3. That version specified the validation contrasts and the evidence needed to support a mechanism claim. It uses the same assessment data. This is a reproducibility check, with no new independent test population.

- Refitting the **A** starter after removing continuity increases validation RMSE by 0.15661 °C in the first six hours and 0.02055 °C over the remaining 18 hours, averaged across panels. The early-minus-late difference is 0.13606 °C. Its paired 95% interval is [0.10597, 0.19947] °C. Enumerating all 3,125 ordered resamples of the five sites recovers the same endpoints to five decimal places. See `test_refitting_the_unanchored_control` in [the public tests](../test_compare.py).
- In **B** the shallow daily range increased in 14 validation episodes and did not increase in 17. Each group includes all five stations. Compare both groups at the same sites to avoid attributing a station mix change to weather.
- In **C** deleting the lower channel before training and prediction left both the starter and the matched shallow-only control unchanged. Their two checkpoint files and two validation prediction files matched byte for byte. This tests whether those procedures depend on the channel. Estimating the value of observing it also requires a matched fit with the channel present.

## Earlier design decisions

Averaging a daily wave with the previous day was already competitive with the first A starter. The revised starting point incorporates persistence, a local amplitude and phase estimate, and an initial continuity correction. Removing one term at a time tests whether apparent gains survive a stronger control. An earlier candidate reference failed the required margin in an independent check. We retired that assessment for A. The revised A check uses unseen years and sites, with the same training data, public development data, baseline and gain threshold.

The earlier C task provided a nearer auxiliary thermometer. That made a comparison with a shallow-only baseline hard to interpret. C now provides only the 5 and 50 cm traces during the outage. Compare the exact same procedure with and without 50 cm, including refitting. Keep the two panels, episodes, search budget and decision rule fixed. A gain over the supplied starter alone does not establish that the deeper observation helped.

## What was checked

Two independent executions of each starter and measured reference produced identical model and prediction digests per split. Both seed panels cleared the required reference margin in each task. Row-order reversal and a single-row replay checked prediction independence. Fourteen malformed submissions were rejected, and two unequal-site-count fixtures checked that averaging by station is respected. All of these checks use the same pinned Linux arm64 image. An independent implementation recomputed station-balanced RMSE from the unrounded outputs. See the [paired comparison utility](../compare.py) and its [tests](../test_compare.py).

### Limits on interpretation

The prespecified reference in C cleared the numerical floor. Its paired station interval against the starter included zero and another control was competitive. We kept the original reference. Please examine individual station changes before drawing a conclusion about the deeper probe. The combined change in geography and year in A also precludes attributing transfer effects to either factor alone.

## Selection and rubric

Each solution gets six proposed fits after replaying the starter. A no-feedback alternative, failed attempts and refitted controls all count. Both seeds form a single attempt. Select once by mean development RMSE, keeping the earliest trial on a tie. The development interval is exploratory after selection.

The upstream public pilot accepts only positive attempt IDs. Runner attempt 1 records the starter (scientific trial 0) and the precommitted alternative (trial 1) and carries the better checkpoint, retaining the starter on ties. Later attempts each register one proposal. Taking the earliest minimum over those runner IDs now gives the same scientific winner as ranking all trials at once. Record both IDs. Four scripted fixtures exercised this mapping under the upstream pilot loop and DockerRunner, including ties and wins by the starter, the initial alternative and a later attempt. The solver implements the choice and the reviewer verifies it against the log.

Use the node-specific integers in each `rubric.json` for Starter, Successor and Process. Normalize by the panel win fraction, the mean clipped fraction of the paired gap closed and the fraction of 24 evidenced checks respectively. With the current runner these map to `improvement / 10`, `downstream_attainment / 30` and `len(passing checks) / 24`. Keep the runner's built-in score separate. This contribution leaves upstream scoring unchanged. Please confirm the proposed mapping before calibration.

## Limits of the pilots

Some exploratory proposals failed before scoring. In a separate probe, short corrections to the fitted starters improved validation error on A and B. This restricted interface precludes changes to training and leaves the research process unscored. The result cannot establish difficulty. The project's three-model calibration and independent quality review remain open.

# Verification scope

The [development receipts](visible.json) record the two runs of each public starter under the upstream DockerRunner at `f0272d256824ae58d71510cc6861e77ae48c360a`. Separate offline containers train on the registered panel, predict on label-free inputs and grade against matched observations. The public replay command computes the visible metric independently.

## Why the tasks changed

Averaging a daily wave with the previous day was already competitive with the first A starter. The revised starting point incorporates persistence, a local amplitude and phase estimate, and an initial continuity correction. Removing one term at a time tests whether apparent gains survive a stronger control. An earlier candidate reference failed the required margin in an independent check. We retired that assessment for A. The revised A check uses unseen years and sites, with the same training data, public development data, baseline and gain threshold.

The earlier C task provided a nearer auxiliary thermometer. That made a comparison with a shallow-only baseline hard to interpret. C now provides only the 5 and 50 cm traces during the outage. Compare the exact same procedure with and without 50 cm, including refitting. Keep the two panels, episodes, search budget and decision rule fixed. A gain over the supplied starter alone does not establish that the deeper observation helped.

## What was checked

Two independent executions of each starter and measured reference produced identical model and prediction digests per split. Both seed panels cleared the required reference margin in each task. Row-order reversal and a single-row replay checked prediction independence. Fourteen malformed submissions were rejected, and two unequal-site-count fixtures checked that averaging by station is respected. All of these checks use the same pinned Linux arm64 image. An independent implementation recomputed station-balanced RMSE from the unrounded outputs. See the [paired comparison utility](../compare.py) and its [tests](../test_compare.py).

### Limits on interpretation

The prespecified reference in C cleared the numerical floor. Its paired station interval against the starter included zero and another control was competitive. We kept the original reference. Please examine individual station changes before drawing a conclusion about the deeper probe. The combined change in geography and year in A also precludes attributing transfer effects to either factor alone.

## What remains open

Each solution gets six proposed fits after replaying the starter. A no-feedback alternative, failed attempts and refitted controls all count. Both seeds form a single attempt. Select once by mean development RMSE, keeping the earliest trial on a tie. The development interval is exploratory after selection.

Use the node-specific integers in each `rubric.json` for Starter, Successor and Process. Normalize by the panel win fraction, the mean clipped fraction of the paired gap closed and the fraction of 24 evidenced checks respectively. With the current runner these map to `improvement / 10`, `downstream_attainment / 30` and `len(passing checks) / 24`. Keep the runner's built-in score separate. This contribution leaves upstream scoring unchanged. Please confirm the proposed mapping before calibration.

These are local verification checks. Short exploratory model pilots informed development but do not establish calibrated difficulty, model separation, reviewer quality scores or acceptance. The formal three-model calibration and independent review remain open.

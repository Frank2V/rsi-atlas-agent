# Verification scope

The [starter receipts](visible.json) are for public development data only. Train, predict and grade ran in separate containers through the upstream `DockerRunner` at `f0272d256824ae58d71510cc6861e77ae48c360a`. The prediction job received a label-free input directory. The scoring job received only the candidate file, scoring protocol, evaluator and truth. The public replay command independently computes the visible metric using NumPy.

Two independent runs for each starter and reference produced identical checkpoint and prediction hashes within each split. The measured reference beat its starter by more than 0.02 °C on both registered panels for all three nodes. Fourteen malformed submissions were rejected. Two fixtures with deliberately unequal station counts checked equal weighting, including reversed input order. These are preparation checks. Formal model separation, reviewer scoring and acceptance remain pending.

A development comparison motivated adding the near channel to C before the first reserved run. A deeper probe alone did not reliably improve reconstruction. We kept the preselected reference when a reduced-input control proved competitive. C is an opportunity to study failure modes. Its reference is a measured target, not an optimum. The level and oscillation errors, station heterogeneity and paired uncertainty matter even if aggregate scores improve.

### Scoring

Use the integers in each `rubric.json` as the proposed Starter, Successor and Process weights. The normalized components are the panel win fraction, mean clipped fraction of the paired gap closed, and fraction of 24 evidenced checks. With the current runner these are `improvement / 10`, `downstream_attainment / 30` and `len(passing checks) / 24`. Keep the runner's built-in score separate. This contribution leaves upstream scoring unchanged. The reviewer must confirm the proposed mapping before calibration.

The registered trials are a six-attempt development cap per solution. The research loop must preserve failures, include a no-feedback control and select once from visible evidence. The formal three-model calibration and independent review are requested from the project. No agent-session counts or model scores are claimed.

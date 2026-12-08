# CareWise Stage 2E — Anomaly-Review Feasibility

**Date:** 2026-12-08  
**Decision:** No-go for an unsupervised detector in this stage; retain the existing deterministic feed-error rule and consider a review-only workflow only if a real review owner and sampling process are established.

## Purpose and current state

The useful question is whether a separate flag can help a data steward inspect suspicious listing records before anyone changes a record or uses it in an analysis. It is not to label a car, seller, or listing as fraudulent, nor to clean or filter the training population. No general anomaly-scoring implementation was found in the inspected service and evaluation code.

The existing `identify_verified_feed_errors` rule flags prices exactly €999,999 and prices above €1,000,000 for non-exotic makes/models while retaining configured exotic/hypercar cases. This is an explicit feed-error rule, not a general definition of an unusual or erroneous listing. Stage 2A reports 83 such flags in the processed source and 89 in the raw source. The ten-row population difference and six-flag difference are unresolved at row level.

## Does review-only flagging have a use case?

Potentially, but only as a data-quality triage queue for a named reviewer who can inspect source context and record a reasoned disposition. Such a queue could prioritize implausible units/scales, contradictory fields, or unusual feature-price combinations while preserving every source row. Without a reviewer, a way to see source records, and a documented disposition process, a score would only create unverified suspicion and has no demonstrated operational benefit.

Current evidence does not establish that workflow: there is no reviewed anomaly-label set, no reviewer-agreement result, and no demonstrated downstream action that is safe to take from an anomaly score. Therefore the recommended decision is **do not implement a detector now**. First confirm the data steward, review interface, and response process. If these do not exist, close the work as no-go.

## Evaluation limits and conditions for reconsideration

There are no reliable reviewed labels from which to estimate precision, recall, false-positive rate, or a useful operating threshold. Existing deterministic feed-error flags can be measured as overlap with a candidate score, but they are not complete labels and should not be treated as ground truth. Unsupervised score stability, subgroup flag rates, and reviewer dispositions can support a feasibility assessment, but cannot establish detection accuracy without representative adjudicated cases.

If a review workflow is approved later, use a frozen, provenance-recorded development population and keep a stratified sample of score bands for human review, including ordinary cases and rare makes/models. Record reviewer guidance, disagreements, missing source context, and sampling fractions. Report reviewer agreement and prevalence-aware uncertainty; do not present sample precision as population precision unless the sampling design supports that estimate. A clearly labeled synthetic-corruption stress test may test whether known injected field errors are surfaced, but it cannot substitute for real reviewed labels.

Possible classical candidates include transparent plausibility rules and an Isolation Forest anomaly score. Do not use clustering. Do not fit on or inspect historical test outcomes for tuning. Keep any candidate score in a separate review artifact, never in predictive features, training filters, production verdicts, or automatic exclusions. Preserve legitimate exotic vehicles and report score/flag rates by make/model, country, age, mileage, and price band where support permits.

## Invariants and expected artifacts if reopened

- Do not delete, filter, rewrite, or relabel source or training records.
- Do not change the existing feed-error rule as part of anomaly scoring.
- Do not call a high score a feed error, fraud, or invalid listing without human evidence.
- Store candidate flags, reason codes, method/configuration, input checksum, and run metadata separately from the model population.
- Require explicit review-workflow approval before implementing a candidate script; require separate approval and independent evidence before any production integration.

This report completes the Stage 2E feasibility assessment without a detector, labels, data changes, or model changes.

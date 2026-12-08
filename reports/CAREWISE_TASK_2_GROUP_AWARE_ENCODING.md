# CareWise Task 2 — Group-Aware Target Encoding

**Audit date:** 2026-12-08
**Scope:** a tested experimental candidate; no production pipeline or model artifact changes.

## Finding in the existing path

Module 1's `src/models/baselines.py` uses scikit-learn `TargetEncoder`; its `fit_transform` performs internal cross-fitting by rows. `src/models/train_price_models.py` fits the model pipeline on `X_train` and `y_train` without passing normalized listing groups to the encoder. The outer model split is group-aware, but that does not make the encoder's inner row folds group-aware. Repeated rows in the same normalized listing group can therefore land on opposite sides of an encoder fold. This is a potential within-training encoding leakage path, not a claim that the frozen production artifact is invalid.

The local scikit-learn is 1.9.1, but the candidate does not depend on metadata routing or an undocumented group-aware TargetEncoder API. It uses only the documented `TargetEncoder.fit` and `transform` methods and explicitly creates its own group-disjoint folds.

## Candidate implementation

`src/models/group_aware_target_encoder.py::GroupAwareTargetEncoder` is a standalone experimental component. It is not wired into `baselines.py`, the training script, service inference, or the saved model.

For each deterministic fold it fits category-to-target mappings on the other folds' training rows, then transforms only that fold's held-out rows. It asserts group disjointness before each fold. After producing the out-of-fold training matrix, it fits a final mapping over all supplied training rows; `transform` uses that mapping for inference. Unseen categories use scikit-learn's documented global target mean behavior. The encoded output preserves the input feature names and order.

Missing group values are treated as unique singleton groups. This prevents unknown records from being joined together based on missing identity; it cannot prevent leakage between records whose real-world identity is unknown. Group IDs are split metadata only and are never encoded as features. The component rejects target, identifier, timestamp, seller asking price and price-derived columns listed in its guard set.

## Validation and boundary

The focused synthetic tests verify deterministic assignments, group-disjoint folds, repeated-group integrity, and a regression fixture where shuffled row-wise KFold does split repeated groups. They also verify missing groups, mandatory group input, forbidden seller-price columns, output schema, and finite encodings for unseen categories.

No baseline or candidate model was trained or compared. This keeps the candidate at the evaluation-foundation stage and leaves the existing production estimator and artifact frozen. The candidate is ready for a controlled development-only grouped-CV experiment after a reviewer checks the frozen split manifest and feature schema. It is not production-ready and has no performance evidence yet.

The grouping key (`normalized_listing_group_id`) is an exact normalized listing tuple proxy and includes asking price for grouping. It is not physical-vehicle identity. Avoid describing these folds as vehicle-disjoint or as future-market validation.

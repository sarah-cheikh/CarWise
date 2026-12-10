# CareWise redesign implementation roadmap

Proposal only; no implementation is included. Roadmap order reflects dependencies and includes explicit validation gates.

## Target application structure

1. **Market Insights** — central M2 FP-Growth discovery and interactive rule exploration.
2. **Vehicle Evaluation** — M1, M3, M5, with M8 Configuration A only after its independent readiness gate.
3. **Negotiation Assistant** — M6 session, evidence-based preparation and typed offer history.
4. **Price Scenarios** — M4 conditional age/mileage assumptions.

Dashboard/history can remain navigation utilities; they are not counted as the four analytical experiences. Preserve existing M1–M6 functions while changing their hierarchy and labels. M7 stays exploratory and out of the main experience.

## 1. Essential for the academic project

### Gate 0 — Approve policy and evidence semantics (no code dependency)

- Approve M2 as the principal unsupervised contribution; M8 as additional/conditional; M1 supervised complement; M3–M6 supporting components.
- Retain Configuration A, including `seller_country`, as the application candidate; Configuration B is research-only. No new experiment is needed while retaining A's feature set. Any change to that feature set requires a new controlled experiment before using its results.
- Obtain explicit approval for an application threshold selected using training-only evidence (the experiment compared 0.5%, 1% and 2%). No threshold is approved by the current experiment; do not select an arbitrary threshold.
- Resolve M1 interval wording and currency provenance. Seller country does not establish currency compatibility. Until provenance is verified, block cross-list M3 price statistics and unsupported M5/M6 price comparisons; do not invent or claim currency conversion.
- Define M6 status meanings: evidence available, insufficient, conflicting, and service failure. Agree that suggestion text is guidance, not measurement or predicted seller behavior.

### Regression Gate — Baseline and continuing regression checks

**Must be completed and recorded before implementation begins.** Preserve the command, date, environment (Python, pytest, OS and dependencies), collected/passed/failed/skipped counts, missing dependencies, and whether the run was focused or full-suite. Repeat the relevant regression suites after each major phase (Phases 1, 2 and 3, and Phase 4 if authorized); investigate regressions before advancing. Include existing M1–M6 behavior, PDF generation, Streamlit pages and backend adapters where supported by available dependencies. A focused run is not a full-suite pass; never report the project suite as passing unless it was run and passed.

**Recorded pre-redesign focused baseline:** on 2026-12-10, Windows `carwise` Conda, Python 3.11.18, pytest 9.2.0. Exact command:

```powershell
$env:PYTHONDONTWRITEBYTECODE='1'
& 'C:/Users/Sarah/anaconda3/envs/carwise/python.exe' -m pytest -p no:cacheprovider `
  tests/test_similarity_engine.py `
  tests/test_carwise_service.py `
  tests/test_depreciation_forecasting_service.py `
  tests/test_deal_intelligence_service.py `
  tests/test_negotiation_session_manager.py `
  tests/test_negotiation_intelligence_service.py `
  tests/test_negotiation_explanation_service.py `
  tests/test_streamlit_live_pages.py `
  tests/test_streamlit_backend_adapter.py
```

Result: 219 collected; 218 passed, 1 failed, 0 skipped, 0 collection errors. The PDF-generation test failed at import because `pypdf` is absent. This is a focused baseline, not a full-suite result. The broader project suite was not run; the existing recorded run does not by itself establish every M2 page/service regression. Before changing M2 code/pages, locate its relevant existing tests and record their exact baseline command/result; do not infer a pass from the 219-test run. At implementation start, confirm the recorded command/environment remains usable and add supported M2 and other relevant existing tests to each phase's regression scope. Record the separate 10-test M8 result only as focused M8 coverage, not as full-suite success.

### Phase 1 — Shared contracts and workflow foundations

**Dependencies:** approved Gate 0 terminology; no M8 artifact required.

- Define a versioned vehicle-evaluation snapshot containing feature inputs, separately optional seller ask, module outputs, source/version, status, reasons and creation time.
- Permit feature-only M1/M2/M3/M4 analysis and optional M8 without a seller ask. Require a valid seller ask for M5 and for creating/resuming full M6 negotiation; there is no ask-free M6 mode. Keep ask out of M1/M2/M3/M4 feature payloads and out of all M8 inference inputs.
- Separate M3 vehicle-similarity results from price-comparison eligibility. Require verified compatible price-unit/currency and market provenance between the relevant ask/model/comparables before any price comparison; require verified currency and market provenance for cross-list statistics. Seller country alone does not establish currency. If provenance is missing, expose an insufficient-price-evidence state while preserving valid non-price similarity. M5/M6 must not consume unsupported M1/M3 price comparisons. Do not implement or imply currency conversion.
- Separate orchestration job status from result/evidence status. Pending, completed-with-insufficient-evidence, failed and usable results must render differently.
- Keep M6 sessions session-scoped; specify create/resume, close and confirmed reset. Close preserves read-only history only within the extant session; reset clears active session/events. Browser/session-state loss, process loss or restart loses sessions, events and message drafts. Keep editable suggested text separate from analytical offer events; do not imply database persistence.
- Test input validation, feature/ask boundary, async ordering, failure isolation, stale/pending state, and independent result pages.

### Phase 2 — Build the four experiences from existing services

**Dependencies:** shared status/snapshot contracts.

1. **Market Insights first:** promote current saved-rule explorer, show pinned run ID, snapshot, transaction population and mining floor; clarify that filters browse saved mined outputs. Keep legacy/unverified runs apart. Add page-level tests for filters, scope, metric explanation and run identity.
2. **Vehicle Evaluation:** reorganize M1, M3 and M5 evidence; make ask a separate optional stage. M8 stays hidden/unavailable until Phase 4. Preserve verified/exploratory listings and identify M5’s actual signal sources. Show M5 as deterministic rules without observed deal-outcome validation. Tests cover missing/failed evidence, compatible-price gating and input isolation.
3. **Negotiation Assistant:** implement the lifecycle and evidence/guidance changes below. It consumes an immutable Vehicle Evaluation snapshot. M6 must not silently recompute M1/M3 or change the evidence revision.
4. **Price Scenarios:** rename/reframe M4; preserve annual mileage/horizon controls, support limits and no-interval limitation. Test unsupported horizons and ensure M4 cannot change M5's current verdict.

### Phase 3 — M6 Negotiation Assistant redesign

**Dependencies:** immutable evaluation snapshot, stable M1/M3 result statuses, valid original seller ask, M5 supplementary context, currency/market compatibility gate and agreed session-scoped lifecycle.

- **Lifecycle:** provide explicit create/resume/close/start-new/reset actions tied to evaluation ID and evidence revision. Full session creation requires a valid original ask; no ask-free negotiation mode. Confirm destructive reset; preserve closed read-only history for the lifetime of the current Streamlit session only. A changed ask/vehicle creates a new evaluation and linked session. Current manager close exists, but page-level controls do not.
- **Persistence:** this redesign remains session-scoped. Label sessions accordingly; state loss, process loss or restart loses sessions, typed events and drafts. Do not claim durable or cross-browser history.
- **Evidence:** M1/M3 are evidence sources and M5 is supplementary context. Display M1 interval and M3 vehicle similarity separately from verified compatible price-comparable count/statistics. Require currency and market provenance for price comparisons; seller country alone is insufficient. If compatibility is unavailable, show insufficient price evidence but retain non-price vehicle information. Tag each reference with source, status and timestamp. Show M3-only or M1-only basis explicitly only when that price evidence is eligible; conflict/missing evidence remains insufficient/conflicting.
- **Calculation contract:** make P25/median/P75 mappings explicit and avoid naming them discount/fair price/acceptance. Keep buyer target/budget as personal constraints, not evidence. Reuse the exact reference object across recommended approach, offer checks, history and PDF.
- **Offer lifecycle:** validate finite positive offers, enforce typed event kinds and chronological movement, capture constraints/evidence revision at each event, support correction/void with history if policy allows, and never infer acceptance.
- **Language and validation:** separate analytical evidence rows from deterministic recommendations and generated/drafted language. Each factual claim cites M1, M3, M2-context or buyer input. M2 is not price proof. Suggested messages stay editable and visibly generated; editing/copying does not create an offer event; do not auto-send. M6 has no observed seller-response, acceptance or negotiation-savings validation; suggested offers are not proven optimal or likely accepted.
- **Insufficiency:** suppress numeric opening/target advice when reference gates fail. Offer neutral inspection questions or a clear “not enough comparable/model evidence” explanation. Do not imply M3-only strategies use M1.
- **Tests:** service tests for P25/median/P75 and boundaries; budget/target validation; reference mismatch/conflict; M1-only/M3-only/none; event ordering and movement; close/reset/resume; evidence snapshot immutability; suggestion source assertions; UI tests proving evidence and generated wording are visibly distinct; timeline/PDF consistency.

### Phase 4 — M8 readiness and integration (separate approval gate; not authorized now)

**Dependencies:** retained Configuration A policy or approved alternative; if the feature set changes, a new controlled experiment and review before using changed results; reproducible fitted artifact; explicitly approved training-only threshold; Phase 1 status/input and compatibility contracts.

1. **Feature policy:** retain Configuration A, including seller country, as the current application candidate and disclose vehicle plus seller-market context. Configuration B remains research-only. If a future feature-set change is approved, run a new controlled experiment before using that changed model's results; do not transfer old metrics.
2. **Training package:** no fitted serving artifact was saved. Reproduce Configuration A offline from the exact frozen development training population/fold, preprocessing and seed, then serialize the fitted preprocessing and Isolation Forest with feature schema/order, dependency versions, data/manifest/fold hashes and training/reference population information. Verify replayed scores/flags against saved experiment outputs. This is an artifact build of the retained experiment, not a changed-feature experiment. If exact reproduction/parity cannot be established, stop; do not silently retrain at app startup or use a changed population/configuration.
3. **Preprocessing parity:** inference must load the saved transform fitted on training only, with exact column order, imputation and unknown-category handling. Test parity by replaying saved held-out examples and matching scores/flags within defined numerical tolerances.
4. **Threshold/reference policy:** obtain explicit approval for one threshold derived only from training evidence, then freeze it with the training score distribution and reference-data version. The existing 0.5%, 1% and 2% sensitivity levels do not by themselves select a product threshold. User inputs cannot update the threshold or training distribution.
5. **Safe inference:** allow only an explicit whitelist of non-price inputs; changing or supplying ask must not change output. Test missing required inputs, median imputation disclosure, unseen categories, invalid numeric values, all-unknown categories, empty/unsupported cases and model-load failure.
6. **Independent UX:** explain relative unusualness, not risk probability or valuation. M8 failure is non-blocking. Optional M3 comparable investigation can follow a flag, but prove with a contract test that M3 output never enters M8 scoring/threshold logic and cannot change the flag.
7. **Evaluation boundary:** no accuracy/precision/recall/fraud/overpricing claim without ground-truth labels. Configuration B stays experimental and unused in the UI.

## 2. Important for usability

- Distinguish population-level Market Insights from per-vehicle matched rules.
- Use progressive entry: vehicle facts, optional seller ask, record-only notes.
- Keep Overview stage-aware; show evidence basis and reasons.
- Add plain-language metric/help text at the point of use.
- Make session-only persistence visible and provide navigation back to all four experiences.
- For M6, show source-linked evidence separately from editable generated suggestions and personal constraints.

## 3. Optional improvements

- Durable account-based history, only after privacy/retention design.
- Export Market Insights results with snapshot/run provenance.
- Validated M8 local explanation/contrast view; avoid unsupported per-feature causation.
- M7 only after exploratory price-history work has an approved validated scope.
- Clean environment launch, end-to-end browser walkthrough and artifact manifest before deployment-readiness claims.

## Dependency sequence summary

```mermaid
flowchart TD
 G0[Approve terminology, retain Configuration A, threshold approval policy, currency/status and M6 session policy] --> R0[Record exact regression baseline]
 R0 --> CORE[Shared evaluation/status contracts]
 CORE --> R1[Regression gate after Phase 1]
 R1 --> P2[Phase 2: Market Insights M2, Vehicle Evaluation M1/M3/M5, Price Scenarios M4]
 P2 --> R2[Regression gate after Phase 2]
 R2 --> M6[Phase 3: Negotiation Assistant redesign]
 M6 --> R3[Regression gate after Phase 3]
 R3 --> M8DEC{M8 feature set}
 M8DEC -->|retain Configuration A incl. seller_country| M8RETAIN[Existing experiment feature set retained]
 M8DEC -->|change feature set| M8EXP[Run and review new controlled experiment]
 M8RETAIN --> M8ART[Package fitted Configuration A pipeline]
 M8EXP --> M8ART
 M8ART --> M8THRESH[Explicitly approve training-only threshold/reference]
 M8THRESH --> M8TEST[Inference parity, no-price, missing/unseen, safe/non-blocking tests]
 M8TEST --> M8READY[Deployment readiness review and separate approval]
 M8READY --> M8UI[Possible optional M8 card]
 M8UI --> R4[Regression gate after Phase 4]
 R4 --> M8DEPLOY[Optional non-blocking M8 deployment]
 M8UI -. optional post-flag evidence only .-> M3INV[M3 investigation; no score/flag feedback]
```

Each phase requires its own approval before implementation. This roadmap is a complete proposal, not an implementation authorization.

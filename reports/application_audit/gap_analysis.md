# Current-to-proposed application gap analysis

## Agreed four-experience target

| Experience | Target role | Main modules |
|---|---|---|
| **A. Market Insights** | Central academic experience for interactive FP-Growth rule exploration and interpretation | M2 |
| **B. Vehicle Evaluation** | Complementary analysis of one vehicle; M8 only after deployment gate | M1, M3, M5, conditional M8 |
| **C. Negotiation Assistant** | Evidence-based offer preparation, session management/history, guidance clearly separated from evidence | M6 using M1/M3 evidence |
| **D. Price Scenarios** | Conditional age/mileage assumptions, with no unsupported depreciation prediction | M4 |

Dashboard and History remain utility routes; they do not replace the four main experiences.

## Keep, redesign, move and de-emphasize

| Current page/feature | Proposed treatment | Reason |
|---|---|---|
| Dashboard | Keep; redesign hierarchy | Snapshot charts/session summaries remain useful; give Market Insights the primary CTA and call the data a dataset snapshot. |
| Market Associations | Keep and promote/rename to Market Insights | Closest existing page to principal M2 experience. Preserve filters but show final-run scope and separate legacy records. |
| New Analysis | Keep; redesign the form | Current ask is mandatory; target redesign separates vehicle features, optional ask and record-only notes. Feature-only Vehicle Evaluation works without an ask; M5 and full M6 require a valid ask. |
| Analysis Overview | Keep; make status-aware | Useful synthesis, but pending results can appear as empty/unavailable values. Show the M5 decision basis. |
| Price Estimate | Keep as summary/deep detail | Preserve M1 estimate, but qualify interval language and advertised-price target. |
| Market Patterns | Keep; move under Market Insights/Vehicle Evaluation | Per-vehicle M2 context is different from population-level rule exploration. |
| Similar Vehicles | Keep | Preserve verified/exploratory separation, distance/coverage, no relevance-label caveat. |
| Future Value | Keep; rename/reframe to Price Scenarios | Current output is a cross-sectional conditional scenario, not observed depreciation or validated forecast. |
| Deal Assessment | Keep within Vehicle Evaluation; make evidence inputs explicit | Rule-based M1/M3 signal; M2 context and M4 outlook do not drive today's verdict. |
| Negotiation Assistant | Elevate into its own experience; redesign lifecycle and evidence presentation | Existing M6 has useful session/offer services, but session controls/persistence are limited and analytical evidence must remain distinct from suggested language. |
| Analysis History | Keep with session-only label | No durable database; current helper can list in-progress records. |
| PDF exports | Keep; verify wording and data caveats | Ensure report text agrees with current interval/currency limitations. |
| M8 | No current page; possible future independent card | Configuration A, including `seller_country`, is the application candidate; Configuration B is research-only. No serving artifact/API or inference/UI tests exist. Keep optional/non-blocking and never connect M8 output to M5. |
| M7 | Keep outside main app | Exploratory, not validated as a completed module. |

No feature is proposed for deletion in this audit. De-emphasis means placement/copy only.

## Backend and data gaps

1. M2 is the principal academic contribution but the current dashboard/action hierarchy favors one-vehicle analysis.
2. The current form requires an ask for all stages. Redesign should allow feature-only M1/M2/M3/M4 and optional M8 without an ask; M5 and full M6 require a valid ask. M6 has no ask-free mode.
3. M8 is not deployable from current outputs: no saved fitted estimator/preprocessor/inference contract. Retain Configuration A including `seller_country`; Configuration B stays research-only. No new experiment is required while retaining A's feature set; any feature-set change requires a new experiment before using its results.
4. Async orchestration can mark a returned structured `error`/`unavailable` result as completed. UI should distinguish orchestration state from evidence usability. Negotiation is marked complete before its session is lazily created.
5. M6 manager/session data and history are in-memory. There is no visible close/reset/start-new flow. `close_session` exists in the manager but is not exposed in the page; changes to the editable suggested-message draft are not stored as session events. No durable persistence/reopen behavior exists. Full session creation requires the original valid seller ask; M1/M3 are evidence, M5 is supplementary context. Session loss/restart loses the state; the redesign must not promise durable history.
6. M6 reference arithmetic is source-defined: eligible M3 P25/median/P75 become opening/target/ceiling if comparable evidence is eligible and known disagreement/ask mismatch does not suppress it. M1 interval is a separate check and can be unavailable while M3 references remain eligible. UI must label the actual source used and avoid implying every recommendation uses both.
7. EUR labels lack verified currency provenance. Seller country does not prove currency compatibility. Do not use cross-list M3 price statistics or cross-market price comparisons in M5/M6 unless currency and market provenance are independently verified compatible; otherwise report insufficient price evidence while preserving non-price similarity/context. M1 interval copy (“90% historical coverage”) should be reconciled with the saved-artifact quantile and validation caveat.
8. Source paths and selected tests do not establish a successful clean app runtime. Current `.venv` lacks Streamlit and some test packages; no launch was performed in this audit.
9. M3 lacks relevance labels; M4 has no longitudinal vehicle-level outcomes or future interval; M5/M6 have no observed deal/seller outcomes.

## M6 negotiation redesign gaps

| Area | Current implementation evidence | Proposed gap to close |
|---|---|---|
| Session creation | Lazy per-analysis creation on opening Negotiation; analysis/ask validation; feature/result snapshot | Explicit start/resume state and visible evaluation identity; a changed evaluation should create a linked new session, not silently change the evidence snapshot |
| Update/close/reset | Constraint update and close methods exist; no page controls for close or reset | UI-supported close and confirmed reset/new session; specify what is discarded vs preserved |
| Persistence/history | Session manager and ID map in Streamlit session memory; typed events exist | Keep session-scoped; implement create/resume, close and confirmed reset. Close keeps read-only history only while session state exists; session/process loss or restart loses events and drafts. Do not promise durable history |
| M1/M3 evidence | Model interval and verified-comparable quartiles are passed; evidence-quality metadata is recorded | Reuse a single traceable calculation object in cards, offer evaluations, timeline and exports; identify M1-only/M3-only/conflicting/insufficient states |
| Currency/market compatibility | EUR labels exist, but source currency/market provenance is unresolved | Separate vehicle similarity from price-comparison eligibility; block cross-list price statistics/comparisons until compatible provenance is verified; return explicit insufficient price evidence while retaining valid non-price evidence |
| Recommendation arithmetic | Strategy uses M3 P25/median/P75 when comparable-eligible and no known conflict/ask mismatch; no M1 availability requirement for M3-only strategy | Make source and calculation explicit; test boundary behavior and consistency across every surface; never call quartiles discounts/fair value/accepted prices |
| Suggested arguments | Lower-priced verified listings, M2 descriptive patterns, optional feature differences and M4 context can be emitted | Keep each claim tied to evidence; M2 is context only; do not infer seller motivation/condition/availability or acceptance |
| Guidance vs evidence | Page separates price evidence/talking points and editable suggested message; no auto-send | Strengthen visual hierarchy and labels; save user-edited text only with explicit action and distinguish it from system evidence |
| Insufficient evidence | Comparable strategy is suppressed when M3 eligibility/conflict gates fail; limitations are available | Provide neutral next steps/questions; clearly show when M1 or M3 alone supports a check; no numeric target when the basis is inadequate |

## UI and testing gaps

Implementation must follow the named Regression Gate in the roadmap: use the recorded exact focused baseline, add supported M2 coverage, then rerun relevant existing suites after each major phase. This gate records focused versus full-suite status and environment gaps; it does not assert that the project-wide suite has passed.

- Separate global M2 exploration from vehicle-specific matched patterns.
- Let Vehicle Evaluation show feature-only results without an ask; M5 and full M6 require a valid seller ask. No ask-free M6 mode.
- Gate M3 price statistics, M5 comparisons and M6 price evidence on verified compatible currency and market provenance; seller country alone is insufficient.
- Avoid interpreting pending stage outputs as “no matches.”
- Make distinction between listing snapshot, development evidence and current user input explicit.
- Test page-level routing, async ordering/failure, ask-feature separation, status rendering, session-only behavior, M2 filters/run identity, PDFs and (later) M8 unknown/missing values and price isolation.
- For M6, test lifecycle/create-close-reset/resume semantics, immutable evidence snapshot, constraints/offer sequence validation, P25/median/P75 arithmetic and boundary cases, M1-only/M3-only/conflicting/insufficient evidence, prior-offer movement, consistency between summary/evaluation/history/PDF, and explicit separation/source attribution for suggestions.
- Test that session state loss clears M6 session/history/drafts as documented and that draft edits do not create analytical offer events.
- Test that M3 similarity remains available when price provenance fails, while price quartiles/comparisons and M5/M6 unsupported price evidence become explicitly insufficient; verify seller country alone does not pass the compatibility gate.
- No architecture diagram was found among current assets. The companion architecture document provides a source-grounded Mermaid diagram, not a captured UI or verified deployment diagram.

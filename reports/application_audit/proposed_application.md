# Proposed CareWise application

This is a redesign specification, not a description of the current navigation and not authorization to implement. It preserves existing capabilities while grouping them into four clear experiences.

## Four main experiences

### A. Market Insights — central academic experience

**Purpose:** Explore M2 FP-Growth associations across the observed listing population. This is the principal unsupervised contribution.

Promote the current `market_associations` explorer. Keep global/within-manufacturer scope, price/non-price rule type, support/confidence/lift thresholds, fuel/transmission/price filters, search/sort, frequent itemsets, charts and rule tables. Put definitions beside results:

- **Support:** fraction of transactions containing the full item combination.
- **Confidence:** fraction of transactions containing the antecedent that also contain the consequent.
- **Lift:** observed confidence relative to the consequent's overall transaction frequency.

These are descriptive associations, not causes, individual probabilities or price predictions. Show the final run ID, data snapshot, 975,463 listing-group transactions, 2% minimum support and mining scope. Explain that interactive controls filter saved FP-Growth outputs; they do not start a new mining run. Keep legacy/unverified experiments visually separate and marked as non-selection evidence.

Keep `market_patterns` as a compact “Patterns matching this vehicle” panel within Vehicle Evaluation; it can deep-link to Market Insights. Do not conflate matching a saved rule to one vehicle with discovering a rule in the population.

### B. Vehicle Evaluation

**Purpose:** Review one vehicle through complementary evidence modules.

- **M1:** estimate advertised asking price and show its interval with the saved-validation caveat. Do not call this a transaction-price estimate.
- **M3:** retrieve similar listings; preserve verified/exploratory distinction, counts, distances and feature coverage. Clearly separate vehicle similarity from eligibility for price comparison. Do not calculate cross-list price quartiles or compare prices unless currency and market provenance are verified compatible. Seller country alone does not establish currency compatibility. Currency provenance is unresolved; when compatibility is unknown, show explicit insufficient price evidence and retain valid non-price vehicle information. Do not invent or imply a currency conversion. Retrieval relevance is not validated by labels.
- **M5:** require a valid seller asking price. Compare it only with usable price evidence whose unit/currency provenance is verified compatible with the ask; M3 cross-list price evidence additionally requires verified compatible market provenance. Current M1/M3 price provenance is not independently verified. Where compatibility is unverified, show insufficient price evidence and retain non-price context. Expose the exact deterministic rule/evidence basis. M2 remains descriptive context; M4 does not change today's assessment. M5 has no observed deal-outcome validation.
- **M8:** possible independent unusualness card, conditional on deployment readiness (see the gate below). It must not influence M5.

Restructure the current input flow as vehicle facts first, with seller ask as a distinct optional step. Feature-only Vehicle Evaluation (M1/M3 and, if deployable, M8) works without an ask. M5 requires a valid ask. Full M6 also requires the valid original ask to create a negotiation session, consistent with `NegotiationSessionManager`; there is no ask-free M6 mode in this redesign. M6 uses M1/M3 as evidence and M5 as supplementary context. Validate inputs per stage. Show stage status so pending/failed/unavailable results are not rendered as “no match.” Keep record-only notes visibly separate from model inputs.

#### M8 deployment gate and proposed behavior

**Retain Configuration A, including `seller_country`, as the current application candidate. Configuration B remains research-only and is not used by the application.** Configuration A currently uses vehicle age, mileage, horsepower, make, model, fuel, transmission, body type and seller country. Do not describe it as strictly vehicle-specification-only. Country is listing/market context. No new experiment is required if this existing feature set is retained. If the feature set changes, require a new controlled experiment before using results for that changed configuration.

1. Keep the current feature policy for this candidate: vehicle plus seller-market characteristics. Any later change to the feature set requires a new controlled experiment; prior results do not transfer.
2. The current M8 output did not save a fitted Isolation Forest, feature builder, imputer and encoder as a serving artifact. Reproduce Configuration A offline from the exact frozen development training population/fold, preprocessing and seed, then serialize the fitted components with feature schema, dependency/version data, training manifest/hash, reference-population definition, score convention and threshold. Verify replayed scores/flags against saved experiment outputs. This is a reproducible artifact build of the retained feature set, not a changed-feature experiment. If exact reproduction/parity cannot be established, stop; do not retrain silently at app startup or use a changed population/configuration.
3. Freeze the reference population and group split used for fitting. Obtain explicit approval for one application threshold selected using training-only evidence (the experiment compared 0.5%, 1% and 2%; no product threshold has been approved). Do not choose an arbitrary threshold. Persist the approved threshold and training reference metadata with the model artifact. Never tune on user inputs or calibration/historical-test data.
4. Reuse exactly the training-fitted transformation at inference. No separate UI-side encoding or refreshed category vocabulary. Test parity on saved development examples before accepting new inputs.
5. Never pass, read or derive an M8 feature from advertised price. Configuration B remains out of the UI. An ask may exist separately for M5, but must not enter the M8 function contract.
6. Handle missing and unseen fields explicitly. The experiment's median imputer and `OneHotEncoder(handle_unknown="ignore")` are training-fitted; this behavior has not been validated in a serving UI. Decide which fields are required, make imputation/unknown categories visible, provide safe insufficiency for unsupported inputs, and ensure the estimator receives a finite transformed matrix. Current make/model controls restrict the user to a catalogue; direct service tests must also cover unseen values.
7. Explain a flag as “unusual under this model relative to its development training profiles.” Do not call it a probability, quality/reliability score, fraud finding, overpricing prediction or proof of an erroneous listing. Avoid per-feature causal explanations without a validated explanation method.
8. A flag may offer an optional M3 comparable investigation. M3 results are downstream supporting evidence only and must never be passed into or used to alter the M8 anomaly score or flag.
9. Keep M8 unavailable as a non-blocking state if model artifact loading, feature support or inference fails. M1/M3/M5 and the rest of Vehicle Evaluation should continue; the M8 state and reason should be shown separately.

M8 has no ground-truth anomaly labels; there is no accuracy/precision/recall claim. These are prerequisites, not completed implementation facts.

### C. Negotiation Assistant — M6

**Purpose:** Help a buyer prepare and compare offers using available evidence, while separating the evidence from suggested language.

#### Proposed experience

1. **Create or resume a full session** only with a valid original seller asking price and one immutable vehicle-evaluation snapshot. M1/M3 are the evidence sources; M5 is supplementary context. Show analysis identity/time, ask, and which evidence versions are available. A changed vehicle/ask creates a new linked evaluation/session rather than mutating the old evidence snapshot. There is no ask-free negotiation mode.
2. **Show analytical evidence first:** M1 point estimate and interval; M3 vehicle similarity separately from verified price-comparison eligibility, comparable count and any eligible price statistics; explicit status for missing/ineligible/conflicting data. Do not compare M3 prices unless currency and market provenance are verified compatible. Show M2 patterns as population context only, and do not frame them as bargaining proof. Keep M4 scenarios outside an immediate offer recommendation.
3. **Calculate references consistently:** identify whether a proposed opening/target is based on M3 P25/median/P75, M1 interval, or a buyer-entered constraint. Keep buyer budget and target separate from market evidence. Reuse one verified calculation object across summary, offer evaluation, timeline, and export; display the formula/source and status. Do not describe quartiles as discounts, fair value or likely accepted prices.
4. **Present guidance separately:** deterministic evidence-backed talking points and any generated/drafted message should be in a different visual area from measured/modelled facts. Each claim should link to its source and caveat. Clearly mark suggestions as editable draft language; never send them automatically. Do not fabricate condition, seller motivation, market urgency, or acceptance likelihood.
5. **Support insufficient evidence:** if M1/M3 is missing, conflicting or currency/market-incompatible, suppress unsupported price recommendations, show what is missing and offer neutral questions/inspection prompts rather than a numeric target. M3 may be eligible when M1 is unavailable only if its price evidence is itself compatible; identify the source. If only M1 exists, show interval comparison without presenting it as a negotiation strategy. M5 context does not replace price-evidence gates.
6. **Manage session-scoped history:** show typed, ordered buyer-initial, seller-counter and buyer-revised analytical offer events, amounts, constraints at event time and calculations. Provide explicit create/resume, close, start-new and confirmed reset within the available Streamlit session. Close preserves read-only history while that session state exists; confirmed reset clears active session/events. Loss of session state, process state or app restart loses sessions, events and message drafts. Do not promise durable or cross-session history. Keep edited suggested-message drafts separate from analytical offer events; editing or copying language does not create an offer event.

M6 has no observed seller-response, offer-acceptance or negotiation-savings validation. Recommendations and suggested offers are not proven optimal or likely to be accepted. Deterministic calculations, descriptive price evidence and generated language must remain clearly distinguished.

#### Current behavior vs proposed behavior

Current source already has `NegotiationSessionManager.create_session/get_session/update_buyer_constraints/submit_offer/close_session`, typed offer events, a frozen analysis snapshot, in-memory history, M1/M3 references and M2/M4 contextual arguments. Strategy is eligible when comparable evidence is eligible and known disagreement/ask conflict does not suppress it; opening=P25, target=median and evidence ceiling=P75. The M1 interval is separately shown/tested and disagreement can suppress automatic M3 references. The page separates price evidence/talking points from a suggested message and lets the user edit that message. The service returns no acceptance forecast.

Current gaps: no UI close/reset/new-session controls; no durable session persistence; workflow completion can precede session creation; the edited draft is not recorded as a typed session event; status and calculations are not audited as one reusable UI contract. Recommendations can be based on M3 even if M1 is unavailable, so the interface must label their source. Existing services/tests do not establish all desired lifecycle and rendering behavior.

### D. Price Scenarios — M4

Keep age/mileage assumptions and horizon controls in a separate experience. Explain that output applies the cross-sectional M1 relationship to hypothetical age/mileage; unsupported projections are withheld; there is no future prediction interval. Do not claim observed vehicle-level depreciation, validated future accuracy, or guaranteed resale/transaction prices.

## Proposed relationship map

```mermaid
flowchart LR
 MI[Market Insights] --> M2[M2 FP-Growth]
 VE[Vehicle Evaluation] --> M1[M1 advertised-price estimate]
 VE --> M3[M3 similar listings]
 VE --> M5[M5 deal intelligence]
 VE -. conditional; separate result .-> M8[M8 Configuration A unusualness]
 M3 --> SIM[Vehicle similarity results]
 M1 --> PRICEGATE{Verified price-unit and market compatibility for this comparison?}
 M3 --> PRICEGATE
 PRICEGATE -->|eligible evidence only| M5
 PRICEGATE -. no compatible price evidence .-> M5
 ASK[Optional seller ask; valid ask required] --> M5
 M2 -. descriptive context .-> M5
 M8 -. optional investigation after flag .-> M3
 M3 -. never input to anomaly score .-> M8
 NA[Negotiation Assistant] --> M6[M6 negotiation intelligence]
 ASK -->|valid original ask required| M6
 M1 --> PRICEGATE
 PRICEGATE -->|eligible evidence only| M6
 M5 -. supplementary context .-> M6
 PF[Price Scenarios] --> M4[M4 conditional scenarios]
 M1 --> M4
 M6 --> SESS[Session and typed offer history]
```

The reverse M3→M8 edge is explicitly prohibited: the optional M3 investigation may follow an M8 flag, but it cannot affect the anomaly score or flag. M8 remains unavailable when its independent readiness checks fail. The M3 compatibility gate governs price evidence only; vehicle-similarity results remain available as non-price evidence. M5/full M6 require a valid seller ask; M6 uses M1/M3 evidence and M5 as supplementary context.

## Cross-cutting design principles

- M2 is the principal unsupervised contribution; M8 is additional and conditional. M1 is complementary supervised learning; M3–M6 are supporting decision-intelligence components.
- Keep evidence, analytical status, recommendation calculation and suggested language visually distinct.
- Show source, scope, data status and limitations at point of use.
- Preserve current M1–M6 capabilities while changing hierarchy and wording.
- Keep M7 exploratory and outside these four main experiences unless it is separately validated and approved.

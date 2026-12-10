# CareWise UI/UX Audit and User Journey

**Audit date:** 10 December 2026  
**Scope:** Streamlit interface under `app/`, shared UI modules, navigation/session routing, and the serving-data adapters called by the pages.  
**Method:** Read the implementation of every route registered in `app/app.py`, the shared components and relevant adapters, then attempted a local Streamlit render. This document records the current experience and improvement opportunities; it does not propose or implement a replacement interface.

## Audit status and evidence limits

The app's local browser render showed an exception before the page UI appeared: `ImportError: cannot import name 'experience_for_page' from 'app.utils.navigation'`, raised while importing `app/components/workflow_navigation.py`. A direct Python import of `app.utils.navigation` immediately afterward did expose `experience_for_page`, so the browser failure was observed but not reproduced by that simpler import check. Treat it as a startup problem that needs reproduction in a clean app process, not as a confirmed persistent source defect. Because the app did not reach a rendered screen, visual observations below are based on the implemented layout, CSS and Streamlit calls; responsive appearance and actual chart legibility were not verified in a browser. No files under `app/` or `.streamlit/` were modified.

The working tree already contained unrelated untracked report assets and directories before the audit. They were left untouched. This audit is the only file added for this task.

## A. Application overview

### Entry point and structure

- **Entry point:** `app/app.py`, launched as `python -m streamlit run app/app.py`.
- **Routing:** custom `st.session_state` routing. Streamlit's native multipage navigation is disabled in `.streamlit/config.toml`; `cw_current_page` chooses a renderer from `PAGE_RENDERERS`.
- **Shared shell:** global CSS, left sidebar, contextual page header, workflow strip, asynchronous job-status notice, and (on selected analysis stages) a vehicle context bar are rendered before each page.
- **Routes registered:** dashboard, new analysis, analysis overview, price estimation, vehicle market matches, market associations, similar vehicles, price scenarios, deal assessment, negotiation, and analysis history.
- **Persistence:** evaluations, active selection, job status and negotiation sessions live in Streamlit browser-session state. There is no durable app database. Closing/restarting the browser session loses this workspace history.
- **Serving inputs:** M1 uses a saved model bundle; M3 and the vehicle catalog use the processed similarity pool; M2 reads a pinned audited set of saved rule/itemset artifacts; M4 calls the forecasting service; M5/M6 consume the analysis result and asking price. M8 is an optional experimental score. The dashboard's market snapshot also reads the similarity-pool parquet. PDF exports are generated on demand.

### Main navigation as implemented

The sidebar has four experience buttons, in this order:

1. **Market Insights** → `market_associations`
2. **Vehicle Evaluation** → `dashboard`
3. **Negotiation Assistant** → `negotiation`
4. **Price Scenarios** → `depreciation_forecast`

The page header supplies one page-specific CTA. On Vehicle Evaluation pages, the top workflow strip shows Overview, Price Estimate, Similar Cars and Deal Assessment. It deliberately filters out Market Matches, Price Scenarios and Negotiation, even though workflow metadata numbers these as stages 2, 4 and 6. Market Matches is reached from the Market Insights page and Price Scenarios/Negotiation are separate sidebar experiences. Analysis Overview and Analysis History are reached through CTAs and in-page buttons rather than the primary sidebar.

### Shared visual system and components

- `.streamlit/config.toml` selects a light Streamlit theme with teal accent, navy sidebar and sans-serif font.
- `app/components/styles.py` injects a custom navy/teal/white system, pale gray application canvas, card borders/shadows, badges, chips, responsive adjustments at 850 px, and larger base typography.
- Reusable UI includes branded sidebar and active-vehicle summary (`sidebar.py`), page title/breadcrumb/action header (`header.py`), contextual workflow buttons (`workflow_navigation.py`), vehicle bar/photo/chips (`vehicle_banner.py`), KPI/info/section cards (`metric_cards.py`), status badges (`status_badges.py`), tables (`data_tables.py`), comparable cards (`vehicle_card.py`) and Plotly chart builders (`charts.py`).
- Several pages also construct their own HTML and inline styles, and dashboard/association charts use page-local Plotly styling. The palette is broadly consistent but component implementation and spacing are not fully centralized.

## B. Page-by-page interface inventory

### 1. Vehicle Evaluation dashboard (`dashboard`)

**Identity and user.** Default landing route and home of the Vehicle Evaluation experience. It serves first-time buyers who need orientation, and returning users reopening session evaluations.

**Visual structure.** The common header and page CTA sit above a large gradient hero with a small uppercase product label, the headline “Evaluate any listing before you negotiate,” and a short explanation of estimates, comparables, patterns and scenarios. Three horizontally aligned actions follow: **Analyze a vehicle**, **Explore Market Associations**, and either **Open latest analysis** or **View session history**. With no evaluation, a bordered “How the evaluation works” area contains a three-link guide (Price Estimate, Similar Cars and Deal Assessment) and a notice listing the expected inputs. A market snapshot follows: median and interquartile asking prices, listing count, a price histogram, switchable fuel/transmission mix, median-price bars for common manufacturers, and a mileage-price scatter. If session evaluations exist, three KPIs and a recent-evaluations action table appear after the market snapshot.

**Function and data.** Analyze navigates to the input form; Market Associations opens the M2 explorer; latest/recent rows open the selected evaluation overview; history opens the session history. The powertrain selector switches which saved aggregate bar chart is displayed. Snapshot values come from `data/processed/similarity_pool.parquet`, filtered to €500–€300,000 asking prices; the histogram and scatter have narrower visible ranges, the scatter is a reproducible sample of up to 2,500, and the manufacturer chart includes the 14 most represented makes with at least 100 listings. This is a dataset snapshot, not a live market feed. Recent evaluations are live backend results held in session state.

**Assessment and improvement opportunities.** The hero states the product's decision-support role well and presents two meaningful starting paths. The first-run message says to have an EUR asking price ready even though that field is optional, which conflicts with the form and may deter vehicle-only analysis. The empty-state workflow explains the modules but does not say clearly that only three appear in the top workflow navigation. The dashboard combines a task-oriented landing surface with a substantial market-analysis dashboard; this makes a first-time user scroll through several charts before reaching analysis history. The chart snapshot labels the data boundary, but the view still needs clearer sample/population notes and compact units at chart level. The “Below Market Range” KPI aggregates statuses and may sound more decisive than the underlying evidence status warrants.

**Content assessment.** It communicates the product purpose, session activity and a useful static market profile. It does not explain the snapshot's date, source-market composition or meaning of the “below market” count in the dashboard itself; the market charts overlap conceptually with the deeper Market Associations destination.

### 2. New Analysis (`new_analysis`)

**Identity and user.** Data-entry step in Vehicle Evaluation. Intended for a buyer with a listing's specifications, with or without a seller price.

**Visual structure.** Three bordered form sections are arranged into multi-column rows. Section 1 groups make, model family and year; mileage, fuel and transmission; then power, body type and seller country. Section 2 separates optional EUR asking price, with the currency selector shown only after an amount is entered. Section 3 contains optional engine capacity, drivetrain, doors, seats, owners, accident history and service history. Submit and Cancel actions close the page.

**Function and data.** Make dynamically filters model-family choices using the vehicle catalog loaded from the similarity pool. Year and mileage are bounded numeric inputs. Required inputs are make, model, registration year, mileage, fuel and transmission; power and body type are optional in code despite copy saying they enable confirmed comparable matching. Their omission still permits analysis but reduces/blocks confirmed matching. Asking price accepts positive EUR up to €2,000,000 and gates M5/M6. Extra condition/history fields are stored for the record but do not change the estimate. Submit validates fields, builds the feature payload without price/currency, starts the live analysis job and routes directly to Price Estimation; Cancel returns to the dashboard.

**Assessment and improvement opportunities.** Separating seller price from model features is an important and clearly explained research boundary. The form is long and dense, with three sections, many fields and small help text; on narrow screens its many three-column rows will need rendered verification. Labels and copy disagree on which fields are mandatory: the heading says required fields use `*`, but power and body type help text also call them required for a confirmed comparable result without an asterisk. Fuel and transmission offer “Not specified” yet are marked required. The default values are preselected (e.g. make, year, mileage, fuel, transmission, country), so a new user could submit plausible-looking but unintended defaults. Optional ownership/condition fields are labelled record-only, but there is no visible explanation of how they appear in exported summaries. Price parsing rejects common thousands separators and currency symbols with a generic validation error. The form offers no review/confirmation summary before submission.

**Content assessment.** The form covers core market-matching inputs and several buyer-record fields, but has no trim/variant, seller listing URL, condition scale or explicit data-source field. The interface correctly says record-only details do not affect the model; it could better state which fields affect each downstream module.

### 3. Analysis Overview (`analysis_overview`)

**Identity and user.** Summary page for a selected successful analysis, reached after work completes or by opening a recent/history row. Intended as the decision-oriented synthesis for a buyer.

**Visual structure.** A bordered vehicle hero pairs a representative or placeholder image with vehicle name/spec chips and a colored “Our verdict” panel. Three KPI cards show seller ask, estimated price and an interval labelled “Likely price range.” A price-position chart follows, then a plain-language “What this means for you” panel, an experimental Listing Unusualness card, three next-step actions (similar cars, deal assessment, negotiation), a collapsed evidence-details expander, and two PDF report actions.

**Function and data.** This is a readout of the saved backend result. Summary text explains ask vs estimate, confirmed comparable count/median eligibility, M2 context and M4 availability. The chart brings together M1 interval and eligible M3 statistics. M8 can display a numeric score and a clear statement that it is not a probability or fraud/mechanical signal. Buttons navigate to other analysis pages. Expander shows model/comparable signal, decision basis/reasons and price boundaries. Buttons generate full or buyer-summary PDF downloads; full PDF can include negotiation state.

**Assessment and improvement opportunities.** This is the clearest page for translating several modules into buyer language, and the optional M8 caveat is responsibly stated. The KPI subtitle “Most similar cars are listed in this range” is attached to the M1 prediction interval, so it conflates a historical prediction interval with comparable cars. It is also called “Likely price range,” a phrase that could imply an individual probability despite the later caveat. The header subtitle calls this an executive summary, but the page body introduces multiple module boundaries and exports, making it relatively long. Export buttons first generate a PDF and then render a separate download button; this interaction is not self-evident before clicking. If no ask is supplied, the first KPI is “Unavailable,” although vehicle-only analysis is supported. Next-step Negotiation is still offered when no valid ask exists and then leads to a warning-only page. The research boundary about advertised rather than sale prices appears only in expanded details, below the verdict.

**Content assessment.** It summarizes the main M1/M2/M3/M4 and optional M8 outputs, verdict basis and limitations. It does not surface the individual vehicle's condition/trim uncertainty near the top, while price evidence and caveats are repeated on later module pages.

### 4. Price Estimation (`price_estimation`)

**Identity and user.** First analytical step after submission. Intended to explain the M1 estimate and its uncertainty.

**Visual structure.** The shared selected-vehicle header and contextual strip appear above a section title naming the vehicle. Four KPI cards show estimated asking price, interval, seller ask and difference. A bordered chart compares ask, model point estimate, 90% interval and eligible comparable evidence. Three explanatory cards define what the estimate represents, what the interval means and the distinction between advertised and transaction prices.

**Function and data.** Reads M1 and M3 summary fields from the live analysis. While processing or failed, it displays a state/error and returns without rendering the remaining content. The comparison chart combines references but uses no page-local interactive controls. The navigation strip buttons can go to other displayed stages.

**Assessment and improvement opportunities.** Good local explanation of estimate scope and interval coverage; the ask is explicitly shown separately. A frequentist historical coverage statement is careful, but “Likely Price Range” remains stronger language than the page's historical-coverage explanation. The price-position chart appears even when only some evidence is available, with missing series omitted; its legend/context needs to make absence distinguishable from zero or hidden data. The fourth KPI can be redundant with ask and estimate already plotted. There is no obvious direct next action inside the page beyond the top strip, and that strip skips the M2 step.

**Content assessment.** It explains what M1 estimates and what its interval means, and distinguishes listing from transaction prices. It offers little explanation of why this particular car received its estimate or which input features the model uses beyond broad specifications.

### 5. Vehicle Market Matches (`market_patterns`)

**Identity and user.** Vehicle-specific M2 surface under the Market Insights experience. Intended for users who want to contextualize a selected car against saved association rules.

**Visual structure.** The common header/active vehicle strip is followed by an **Explore all Market Insights** button, three KPIs (pattern availability, matched rules, matched attributes), chips for matched attributes and muted chips for omitted attributes, a three-column guide to commonness/confidence/lift, a strongest-patterns horizontal bar chart, then tabs for non-empty rule groups: global and within-brand price patterns and global and within-brand attribute co-occurrences. Each tab contains a rules table and one plain-language example.

**Function and data.** Uses saved rule matches returned by the backend, based on characteristics that could be encoded from the current analysis. The button opens the all-market association explorer. Tabs switch rule tables; there are no user-controlled filters on this page. `render_module_state_notice` short-circuits for pending/failed module states.

**Assessment and improvement opportunities.** It identifies exactly which attributes matched and which were omitted, which helps explain missing results; it also states that rules are not causal or a price estimate. The four rule groups may be difficult for buyers to distinguish, and table terms such as antecedent/consequent still require careful translation. The “strongest patterns” chart and tabs may show overlapping information. The route is absent from the main Vehicle Evaluation workflow strip even though the app calls it stage 2, and it belongs to Market Insights in the sidebar; this split makes its location hard to predict.

**Content assessment.** It communicates which saved rules matched this vehicle and their support/confidence/lift in accessible language. It does not explain why a matched association is useful for the buyer's decision, and appropriately avoids claiming a price impact or causal explanation.

### 6. Similar Vehicle Analysis (`similar_vehicles`)

**Identity and user.** M3 comparable listing evidence step within Vehicle Evaluation.

**Visual structure.** Four KPI cards report confirmed listing count, eligible typical price, eligible range and incomplete-detail count. Price-provenance warnings can appear. An evidence/retrieval diagnostic card shows candidate funnel counts, missing query attributes, reason codes and similarity diagnostics. If there are priced rows, a comparison distribution chart appears. Layout radio, sort selector and seller-country selector precede two large sections: confirmed listings and listings with missing details, displayed as two-column cards or a detailed table. A footer caption defines distance and coverage.

**Function and data.** Reads verified and exploratory neighbors, evidence counts, price evidence and price statistics from the M3 result. Price summaries are withheld unless at least five tight confirmed priced records and compatibility checks permit them. Users can switch cards/table, sort by distance/price/mileage/year, and filter country. The filter affects both sets. Cards show price, difference vs asking price, year/mileage/power/fuel/transmission, distance and evidence tier. Detailed tables include seller country and coverage fields. Missing-detail listings are explicitly excluded from price stats.

**Assessment and improvement opportunities.** Strong separation of fully confirmed listings and incomplete matches protects the integrity of price comparisons; diagnostics make missing evidence visible. The page has a high density of KPIs, retrieval counters, diagnostics, chart, controls and potentially many cards. A “Confirmed Listings” KPI says all recorded technical specs match, but the confirmation rules depend on required attributes and do not guarantee trim/condition equivalence; the explanation later caveats this. “Distance” and “coverage” are specialized metrics and their meaning sits at the very bottom. Sort and country selectors are global but their relationship to the two distinct listing groups is implicit. Table view and cards repeat much of the same information after the chart.

**Content assessment.** It offers observable listing attributes, asking prices and match diagnostics, with explicit thresholds for benchmark eligibility. The cards do not expose a direct source listing link/date in the inspected renderer, limiting users' ability to verify current availability or inspect seller details; condition and trim remain unmodeled.

### 7. Price Scenarios (`depreciation_forecast`)

**Identity and user.** M4 scenario experience, separately exposed in the sidebar as Price Scenarios; conceptually a future-ownership aid for a selected vehicle.

**Visual structure.** Scenario assumptions card with annual kilometres numeric input and 1–5-year horizon slider; four KPI cards show today's estimate, last supported horizon estimate, projected change and support status. A chart compares the chosen mileage assumption to the stored baseline when different. A year-by-year table lists age, mileage, status, price, change, retained percentage and support notes. An expander gives dataset age/mileage support and methodology limitations.

**Function and data.** Annual mileage/horizon controls trigger a fresh call to the depreciation service for the selected feature map and horizon values. Rows beyond observed support are marked unsupported. The chart and summary use current M1 point prediction, user scenario and persisted baseline forecasts. No asking price is required. Active analysis is required.

**Assessment and improvement opportunities.** The page repeatedly labels these as conditional estimates and shows support limits, which is valuable. Its display title says Price Scenarios while workflow metadata calls the stage “Future Value” and the page file calls it a depreciation forecast; that terminology drift weakens orientation. The action is separate from Vehicle Evaluation, and the workflow strip omits it, although metadata says stage 4. The table, chart and KPI can repeat the same scenario information. The final KPI silently uses the last supported row, which may be earlier than the selected horizon; “Year N Projection” helps but deserves a clear explanation when support runs out.

**Content assessment.** It communicates how selected annual mileage and ownership horizon change conditional advertised-price estimates and shows where observed data support ends. It does not show future observed sales or validated individual depreciation; this is disclosed in text but the cross-sectional limitation is not prominent in the main KPI area.

### 8. Deal Assessment (`deal_intelligence`)

**Identity and user.** M5 evidence-based current ask assessment. Intended for a buyer with a valid EUR asking price.

**Visual structure.** A bordered Section A presents a question headline, status badge, three KPIs (ask, model reference, confirmed-listing reference), an optional positioning chart, evidence basis and reason messages. Section B is separately bordered and contains projection status, a table of supported future scenarios and limitations.

**Function and data.** Compares asking price against M1 and eligible M3 evidence. If both sources conflict, it labels mixed/conflicting signals. It states reasons and suggestions such as verifying history or checking condition. Future ownership outlook is displayed as separate cross-sectional scenarios and is explicitly excluded from today's verdict. The route requires active analysis; missing ask is reflected in insufficient evidence rather than a hidden conversion.

**Assessment and improvement opportunities.** Explicitly separates today's asking-price assessment from future scenarios, a strong conceptual distinction. A user can still arrive without a usable ask and see an assessment page whose headline asks whether the seller's price is reasonable; this context is potentially confusing. Status language like “underpriced” or “overpriced” can overstate a comparison of asking prices and model intervals; the page adds caveats but the headline status gets most visual weight. Section B duplicates the separate Price Scenarios route. There is no form here to add an asking price or link back to edit the evaluation.

**Content assessment.** It presents M1/M3 price evidence, rationale, evidence basis and M4 outlook. It does not assess vehicle condition, actual sale prices or deal outcomes, and should not be read as determining a verified fair transaction value.

### 9. Negotiation Assistant (`negotiation`)

**Identity and user.** Separate workspace for offer planning based on a selected analysis with a valid EUR ask. Intended for a buyer preparing a conversation, not for predicting seller behaviour.

**Visual structure.** Before the main page, the user may see a reset prompt, closed-session/history state, or active-session close/reset controls. Main view begins with four KPI anchors (ask, estimate, comparable reference or withheld, buyer budget), then a two-column personal-limits / recommended-approach area. A broad facts/talking-points section presents price evidence, cheaper similar listings, optional market context expander, notes, editable seller message and limitations expander. Bottom columns contain offer type/amount evaluator and latest result on the left, offer timeline and PDF export on the right.

**Function and data.** On first visit, the page creates a session manager record associated with the analysis, held only in session state. User can set max budget, target and initial offer; update constraints; edit the suggested message; test initial/counter/revised offers; inspect assessment against budget, M1 interval and comparable evidence; review chronological offer history; close a session read-only; or explicitly confirm reset (which clears offers/draft). PDF report is generated on demand. A valid asking price is required; M1/M3 evidence can still be withheld. Copy explicitly says acceptance probability and hidden reservation prices are not predicted.

**Assessment and improvement opportunities.** Strong ethical/epistemic boundary-setting, editable copy, offer event history and personal affordability controls. The page is long and has multiple state-dependent branches before the main content, then four dense sections. The text area draft appears editable, but persistence behavior is not obvious; reset clearing it suggests session state, but the saved session and widget draft may diverge. “Update buyer constraints” requires a separate explicit button after numeric edits; the report doesn't distinguish an unsaved edit state. There is no valid-ask action to fix the missing input from this page. The KPI “Similar Cars Price — Withheld” could explain its specific reason more directly in the immediate card rather than generic small text.

**Content assessment.** It turns available evidence and buyer-set limits into discussion points and offer checks. It clearly disclaims acceptance prediction and realized savings; the message and examples can still sound prescriptive unless the evidence basis and limitations remain visible alongside each suggestion.

### 10. Analysis History (`analysis_history`)

**Identity and user.** Search and reopening surface under Vehicle Evaluation, reachable from dashboard and form header CTAs. It is session history, not durable account history.

**Visual structure.** A bordered control row contains text search, deal-status selector, sort selector and New Analysis button. Three KPIs appear when analyses exist. A bordered table then lists vehicle, ask, estimate, difference, deal/analysis status, date and Open action.

**Function and data.** Search covers make/model/year/fuel/country. Status and sort filters recalculate matching records. Sort modes are newest first, asking low-to-high/high-to-low, and estimate high-to-low. Open selects the analysis and routes to its overview. All records are session state.

**Assessment and improvement opportunities.** Search/sort/reopen are useful and minimal. “Saved evaluations” copy in the routing metadata risks implying persistence beyond a browser session; the page notes session-only storage in smaller copy. The status filter uses deal verdicts even when ask/evidence may be unavailable, and currently reports only completed/live records. Newest-first relies on record ordering rather than a visible sort on the creation timestamp. The action table is made from columns and HTML rather than a semantic Streamlit table, which can be harder to navigate with assistive technology and narrow viewports.

**Content assessment.** It communicates the current browser-session analysis list with headline price/status details, but not a complete run history, durable archive, failed submissions or exported reports. This scope should be prominent in the page title/description.

### 11. Market Associations (`market_associations`)

**Identity and user.** Global/within-manufacturer M2 FP-Growth explorer, exposed as the Market Insights sidebar experience. Intended for research-oriented users exploring descriptive market co-occurrences.

**Visual structure.** An uppercase unsupervised-discovery kicker and explanatory info callout lead into an optional selected-vehicle pattern link. A long “Experiments & Model Selection” section follows: selected configuration and six metrics, methodological explanations, experiment table, warning about older runs, incomplete-attempt expander, configuration-comparison line charts and confidence/lift box plots, experiment selector, confidence/search controls, and Rules/Frequent Itemsets tabs. The general rule explorer then has scope, manufacturer and association-type selectors; support/confidence/lift sliders; fuel/transmission/price multi-selects; sort selector; six summary metrics; a strongest-lift chart beside a rule-network chart; support-confidence-lift scatter; and a long explanatory rule table. Frequent itemsets adds size/search/sort/row-limit controls, a bar chart and table. Two expanders describe interpretation and transaction construction.

**Function and data.** Loads a pinned, audited development-only rule run plus rule/itemset tables, metadata and preparation audit. Interactive thresholds and filters only filter stored outputs; they do not mine new rules. User can compare selected and historical sensitivity runs and inspect rules or itemsets. Historical runs lacking verified lineage are visibly excluded from current model selection. The rule network is deterministic and displays up to 12 selected rules. The itemset list can show 100, 250, 500 or all rows. If saved artifacts fail to load, the page reports an error and stops; if experiment history verification fails, the audit-rule explorer remains available.

**Assessment and improvement opportunities.** This is the most methodologically transparent surface: it explains support/confidence/lift, transaction construction, data partitions, brand handling and historical-run caveats. It also contains by far the largest amount of technical and experimental material in one route. A buyer looking for a simple market insight is presented with research model-selection tables and multiple charts before the familiar market explorer. A large number of thresholds and selectors create a high learning burden; selected configuration, historical comparison and live filters are interleaved. The experiment's control changes are read-only filters but could look like model retraining controls. Dense long rule labels and the bipartite graph need browser verification for label overlap, mobile legibility and keyboard/screen-reader use. The sidebar label “Market Insights” is more approachable than the page's algorithm-first description, but users still need to know the module is descriptive and not a price recommender.

**Content assessment.** It communicates the selected M2 discovery configuration, audit/history constraints, individual descriptive rules and frequent itemsets. It does not offer market causal claims, which is appropriate. The experimental history is research governance content and competes with the user's immediate question about observed market patterns.

## C. Reconstructed user journey

### First visit

1. `cw_current_page` initializes to Vehicle Evaluation dashboard. The user sees the branded navy sidebar with four experience buttons, “No Active Vehicle,” a session-only scope note, page breadcrumb/title/CTA and dashboard hero.
2. They can read a market dataset snapshot, open Market Insights, or start a new evaluation. The default dashboard also contains charts, so the primary task sits beside a market-overview destination rather than in a minimal start screen.
3. New Analysis presents preselected vehicle values plus a long set of required, recommended and record-only fields. The user enters or confirms the vehicle and may optionally add an EUR asking price.
4. Submission begins an asynchronous job and routes straight to Price Estimation. The job-status notice is globally rendered. The user's first visible result may be processing, an estimate, or a failure state. The entry form sets active analysis selection to `None` before submitting, so the chosen analysis context changes during this transition.
5. Once the result is available, the user sees estimate/interval/ask and chart. The top workflow buttons go to Price Estimate, Similar Cars and Deal Assessment, with Overview; they omit the M2 vehicle match step, Price Scenarios and Negotiation even though stage metadata numbers them 2/4/6.
6. The analysis overview synthesizes evidence and offers direct links to Similar Cars, Deal Assessment and Negotiation. If an asking price was omitted, negotiation is still offered, but it resolves to a warning that a valid EUR ask is required.
7. Similar Cars provides confirmed and incomplete evidence, with filtering and sorting. Market Matches is accessed indirectly from global Market Insights or the Market Insights page's selected-vehicle button. It is not an obvious next step from Price Estimation or the Overview CTA trio.
8. Deal Assessment compares the ask with model and comparable evidence and also repeats future scenario results. Price Scenarios can also be reached at any time through the separate sidebar experience and requires an active analysis.
9. Negotiation Assistant requires an ask and builds a per-analysis session. The buyer edits limits, message and offers. Offer history/session are ephemeral. Full analysis/report export is available on Overview; negotiation export is also available in the assistant.
10. Dashboard/Analysis History permit reopening evaluations while the browser session remains alive. There is no durable saved-analysis handoff across sessions.

### Market research route

From the sidebar or dashboard, the user opens Market Insights, sees the FP-Growth explanation, experiment/model-selection details and rule exploration controls. They filter saved rules and frequent itemsets, then may jump to matches for the currently active vehicle. That selected-vehicle page is classified as Market Insights in the sidebar, but the workflow metadata classifies it as step 2 of Vehicle Evaluation.

### Current navigation and flow diagram

```mermaid
flowchart TD
  D[First visit: Vehicle Evaluation dashboard]
  D -->|Analyze a vehicle| N[New Analysis form]
  D -->|Explore Market Associations| MA[Market Associations explorer]
  D -->|Open latest / history| AO[Analysis Overview]
  N -->|Submit; async analysis| PE[Price Estimation]
  PE --> AO
  PE -. top strip .-> SV[Similar Vehicle Analysis]
  PE -. top strip .-> DI[Deal Assessment]
  AO -->|Similar cars| SV
  AO -->|Deal detail| DI
  AO -->|Prepare negotiation| NEG[Negotiation Assistant]
  AO -->|PDF reports| PDF[PDF downloads]
  MA -->|Selected vehicle patterns| MP[Vehicle Market Matches]
  MP -->|Explore all insights| MA
  DI -->|Displays M4 outlook| PS[Price Scenarios]
  D -. sidebar experience .-> PS
  D -. sidebar experience .-> NEG
  PS -. requires active analysis .-> AO
  NEG -. requires valid EUR ask .-> AO
  D --> AH[Analysis History]
  AH -->|Open| AO
  SV --> AO
  DI --> AO
```

The diagram shows implemented destinations and key gating, not a mandatory linear sequence. There is no explicit previous/next navigation for every route, and much of the journey depends on remembering the four sidebar labels plus several isolated header or page buttons.

### What the user carries across pages

Vehicle input, backend outputs, module states, current selection, analysis history and negotiation sessions remain in Streamlit session state. Selected analysis identity and summary appear in the sidebar and a vehicle bar on selected pages. Price Scenarios controls are keyed per analysis. The buyer does not carry state across a new browser session, and most route changes are not represented in a URL/deep-link.

### Confusing or disconnected points

- The user sees four top-level “experiences,” a contextual three-link step strip, page-specific CTAs and additional in-content buttons. These systems overlap but do not describe one consistent hierarchy.
- Workflow numbering skips 2, 4 and 6 in the visible strip; the hidden/omitted functions are neither disabled nor explained there.
- M2 vehicle matches live inside Market Insights as a main experience, while the evaluation metadata calls it a numbered evaluation step.
- Price Scenarios is framed as a standalone experience, yet it depends on an active vehicle and duplicates outlook information on Deal Assessment.
- Analysis Overview is the main synthesized result but is not in the primary sidebar and is not the first route after submission.
- A no-price analysis is supported, but the dashboard first-run checklist implies an ask is needed and the overview still advertises negotiation.
- “Analysis History” and “saved” language sit alongside session-only retention, which can produce a false expectation of durable storage.

## D. Information architecture assessment

1. **Clear central purpose?** Mostly. The dashboard and application title describe used-car decision support, but sidebar experiences elevate Market Insights, Negotiation and Price Scenarios alongside Vehicle Evaluation without explaining how these relate.
2. **Logical hierarchy?** Partly. An evaluation pipeline exists in metadata, but the actual top strip shows only three modules and the pages are split between experiences and in-flow tools.
3. **Related functions grouped?** Partly. M2's global and vehicle-specific explorers are adjacent by sidebar classification, while M4 is separated from evaluation and M5 repeats some future-value content.
4. **Too many pages?** Eleven routes is not intrinsically excessive, but their destinations and access mechanisms are fragmented. The deep research content inside Market Associations increases perceived complexity.
5. **Important functions hidden?** Yes. Analysis Overview and History require header or in-page actions; Market Matches requires a cross-experience link; price scenarios depend on sidebar navigation.
6. **Purpose of each page clear?** Technical pages are generally explicit. Naming shifts (Price Scenarios/Future Value/depreciation forecast; Deal Check/Deal Assessment; Similar Cars/Similar Vehicles) weaken wayfinding.
7. **Coherent progression from market understanding to decision?** The modules support such a progression, but the current first route starts with evaluation and snapshot, then sends users through only a partial strip. Market discovery, similar listings, deal assessment and negotiation are not consistently joined.
8. **Market intelligence vs prediction framing?** The product copy presents broader decision support, and the app includes substantial M2/M3/M4/M5/M6. In the actual hierarchy, the Vehicle Evaluation dashboard and M1 are first; standalone market intelligence is one sidebar experience and research detail is technically dense. This may cause users to perceive the product as a price-estimation tool plus optional add-ons.

## E. Prioritized design and usability problems

### Critical

- **Observed local startup failure (needs reproduction).** The attempted local render failed on an import error before any page appeared. A direct import afterward succeeded, so persistence is unknown; until resolved, users may be blocked from all functionality in affected runs.

### High

- **Navigation hierarchy conflicts.** Four sidebar experiences, an incomplete/number-skipping workflow strip and unlisted pages create competing mental models; users cannot infer the next page or where it belongs.
- **Optional price is presented as expected/required in some entry points.** The dashboard says to prepare an EUR ask; the form correctly supports blank price. Negotiation CTA remains available without the data required to proceed.
- **Ephemeral storage resembles persistent history.** “Saved” language and a History page suggest durable records, although analyses and negotiations persist only for the current browser session.
- **M1 interval is described as a likely/comparable range.** On the overview, the interval card says most similar cars fall in that range, although the interval is a model prediction interval and M3 is separate.
- **First-run form has prefilled values and unclear requiredness.** A user can mistake defaults for entered facts, and asterisks/help text disagree on power/body/fuel/transmission requirements.
- **Market Associations page has high cognitive load.** Experiment verification/history, model selection, comparison plots, rule filters, itemsets and methodology all occupy one route ahead of a simple user-facing insight.

### Medium

- **Long, dense analysis screens.** New Analysis, Similar Vehicles, Negotiation and Market Associations require substantial scrolling and present many controls, cards, notices or tables.
- **Duplicated or repeated evidence.** Ask/model/comparable values recur on dashboard, sidebar, vehicle bar, Overview, Price Estimation, Deal Assessment and Negotiation. Future outlook appears both on Deal Assessment and Price Scenarios.
- **Terminology drift.** Similar Cars/Similar Vehicles/Comparables; Market Insights/Market Matches; Future Value/Price Scenarios/Depreciation Forecast; Deal Check/Deal Assessment appear in different labels for related destinations.
- **Conditional/unavailable behavior is sometimes misleading.** Overview routes to Negotiation without an ask, and pages can show empty or withheld values without a nearby explanation of exactly which evidence gate failed.
- **Technical metrics have delayed explanations.** Comparable distance/coverage explanation is below listing grids; evidence and missingness use several status terms. M2 terms are explained, but not always adjacent to the controls/output.
- **Action table semantics and narrow-screen behavior are unverified.** The custom analysis table uses Streamlit columns and HTML instead of a table widget. Several layouts assume multiple columns.
- **Dataset scope is easy to overlook.** Dashboard explicitly says the snapshot is not live, but the displayed distributions are visually prominent and can be read as current market coverage.

### Low

- **Inconsistent component construction.** Similar cards use shared components, local inline HTML or native Streamlit metrics. This produces small typography, padding and color variations.
- **Color carries some status meaning.** Badges pair tone and text but accessibility/contrast has not been measured. The CSS has text labels, which reduces reliance on color alone.
- **Decorative complexity.** Gradient/radial app background, shadows, rounded cards and the market dashboard add polish but can compete with dense analytical content; this is a preference unless it reduces scanability on real screens.
- **Page-local chart styling differs.** Dashboard and Market Associations create charts outside shared builders, so axis, legend, margins and hover conventions vary.

## F. Page-by-page improvement opportunities

These are redesign opportunities only, not changes made in this audit.

| Page | Opportunity | Reason |
|---|---|---|
| Vehicle Evaluation dashboard | Clarify that asking price is optional; make the primary evaluation action and market snapshot's dataset scope easier to distinguish; decide whether the snapshot belongs on the landing route. | Aligns first-time expectation and reduces task competition. |
| New Analysis | Reconcile required/recommended labels; make prefilled values unmistakably defaults; show which analyses are reduced by omitted inputs; reduce perceived form length or group record-only details later. | Prevents accidental submissions and makes evidence tradeoffs understandable. |
| Analysis Overview | Separate the M1 prediction interval label from M3 comparable range; explain missing ask behavior; condition the negotiation action on eligibility; make export's generate/download sequence clear. | Preserves meaning and prevents dead-end actions. |
| Price Estimation | Use consistent interval language, state unavailable evidence next to its legend/metric, and surface a clear next action. | Helps users interpret uncertainty and progress without reconciling repeated cards. |
| Vehicle Market Matches | Put the match route in a consistent hierarchy; group rule types with simpler labels; avoid repeating chart/table facts; explain omitted inputs close to each affected result. | Reduces route ambiguity and translation burden. |
| Similar Vehicle Analysis | Bring similarity and coverage definitions near controls/cards; make filters' scope explicit; reduce repeated diagnostics and listing fields; consider progressive disclosure for retrieval diagnostics. | Preserves rigor while making comparable evidence scannable. |
| Price Scenarios | Align naming with the sidebar and module metadata; explain when a selected horizon exceeds support and why headline year changes; make the connection to a selected evaluation explicit. | Connects scenario output to the actual chosen car and prevents apparent contradiction. |
| Deal Assessment | Keep reference signals and confidence boundaries visually balanced; clarify no-ask state and edit path; prevent future-scenario section from competing with separate scenario experience. | Avoids stronger interpretation than evidence supports and route duplication. |
| Negotiation Assistant | Make session state/unsaved edits explicit; surface constraint-save outcome and evidence gate reasons; break long preparation and offer-testing tasks into easier scanning groups. | Supports practical use without implying seller-response prediction. |
| Analysis History | Label it as browser-session history everywhere; make newest sort explicit and ensure status filters have plain meanings; retain accessible table semantics on small screens. | Sets persistence expectations and improves retrieval. |
| Market Associations | Separate end-user rule exploration from research/model-selection detail or make the distinction obvious; group filters and result scope; keep methodology close to derived metrics; check long labels and graph for responsive/accessibility behavior. | Serves both buyers and research readers without overloading a single route. |

## G. Global redesign considerations

1. **One navigation model:** decide whether CareWise is organized as task stages, product experiences, or both, then make names, order, numbering and CTA destinations agree. Preserve a direct way to return to the selected vehicle overview.
2. **Evidence-first language:** distinguish model estimate, prediction interval, comparable listing distribution, association pattern and conditional scenario. Avoid presenting an advertised-price reference as a verified fair value or expected transaction amount.
3. **Progressive disclosure:** the research/model provenance is valuable, but first-time buyers and research evaluators have different information needs. Keep method detail available without making it the first interaction on the market page.
4. **Explicit capability gates:** explain when missing price, technical attributes, comparable count or data support disables/withholds an output; provide a clear path back to add the missing input when editing is possible.
5. **State and persistence clarity:** consistently identify the active analysis, processing state, session-only storage, unsaved changes and offer-session lifecycle.
6. **Use one vocabulary and status scale:** standardize page titles, navigation labels, status meanings and module terminology. Define terms such as support, confidence, lift, distance and coverage next to first use.
7. **Manage information density:** set an intentional limit for above-the-fold KPIs, chart/table repetition and card use. Use a shared chart grammar and consistent notes on population, units, sample and unavailable evidence.
8. **Accessibility and responsive validation:** check keyboard order, screen-reader names for custom HTML, color contrast, chart alternatives, status cues beyond color, multi-column collapse and table/card behavior at common widths. The stylesheet contains a single 850 px adjustment, but the actual rendered behavior was not verified.
9. **Respect the distinction between interface and research claim:** clearly state that the feed is a saved listing pool, asking prices are not sale prices, M2 is descriptive, M4 is cross-sectional, M5 lacks deal-outcome validation, M6 has no acceptance/savings validation, and M8 is score-only experimental unusualness.

## Source map

- Shell/navigation: `app/app.py`, `app/utils/navigation.py`, `app/utils/constants.py`, `app/components/sidebar.py`, `app/components/header.py`, `app/components/workflow_navigation.py`, `.streamlit/config.toml`.
- Pages: `app/pages/dashboard.py`, `new_analysis.py`, `analysis_overview.py`, `price_estimation.py`, `market_patterns.py`, `market_associations.py`, `similar_vehicles.py`, `depreciation_forecast.py`, `deal_intelligence.py`, `negotiation.py`, `analysis_history.py`.
- Shared presentation/data adapters: `app/components/styles.py`, `metric_cards.py`, `charts.py`, `data_tables.py`, `status_badges.py`, `vehicle_banner.py`, `vehicle_card.py`, `app/utils/backend.py`, `app/utils/market_overview.py`, `app/utils/vehicle_catalog.py`.
- Product and evidence boundaries cross-checked against `README.md`; runtime data location/limitations in `data/README.md` and the serving service interfaces under `src/services/`.

# CareWise figure audit

Compared with the supplied report and repository state through 2026-12-10. The main late-day change is M8's optional score-only integration: Configuration A is packaged and parity-checked; it remains experimental, has no selected serving threshold, and produces no anomaly flags.

| Figure | Current status | Problem | Required action | Priority |
|---|---|---|---|---|
| Raw advertised-price distribution | KEEP | Caption and clipping caveat match the raw D2 snapshot. | Reuse existing asset. | P2 |
| D2 data-processing pipeline | KEEP | Caption correctly distinguishes shared and module-specific preparation. | Reuse existing asset. | P2 |
| Raw missing-value overview | KEEP | Blank-string limitation is explicitly described. | Reuse existing asset. | P2 |
| D1 price / segment composition | CREATE (blocked) | The prior-project Zenodo record was located; it lists a 548.6 MB CSV and reports about 120,000 listings. A full download and validation did not complete, so there are still no checked D1 statistics. | Keep the claim qualified and cite the source; generate the chart only after full D1 fields and records are checked. | P1 |
| Snapshot and historical partition counts | KEEP | Caption limits the graphic to row counts and notes omitted populations. | Reuse existing asset. | P2 |
| M2 frequent itemsets | KEEP | Matches the frozen 975,463-transaction M2 run. | Reuse existing asset. | P1 |
| M2 association-rule metrics | KEEP | Correctly describes support, confidence, and lift without causal claims. | Reuse existing asset. | P1 |
| Historical M1 model comparison | KEEP | Caption identifies test-set reuse and selection limitation. | Reuse existing asset. | P2 |
| M1 grouped cross-validation | KEEP | Caption identifies the five-fold development protocol and omitted comparator. | Reuse existing asset. | P2 |
| M1 actual versus predicted | KEEP | Caption discloses that the source split is unrecorded. | Reuse existing asset. | P3 |
| M1 residual diagnostics | KEEP | Caption discloses that the source split is unrecorded. | Reuse existing asset. | P3 |
| M1 conformal diagnostics | KEEP | Caption limits interpretation to the historical protocol, not deployed coverage. | Reuse existing asset. | P2 |
| Module relationships | UPDATE | Diagram placeholder says M8 has no serving dependency and describes only a proposed M8-to-M3 path. M8 now supplies an optional score; M3 remains a separate investigation. | Replace with verified current dependencies and a clearly marked research-only investigation link. | P1 |
| M3 retrieval illustration | KEEP | Caption separates feature similarity from price-comparison eligibility. | Reuse existing asset. | P2 |
| M4 conditional scenarios | KEEP | Caption correctly says these are not individual depreciation forecasts. | Reuse existing asset. | P3 |
| M5 evidence summary | KEEP | Caption carries the currency-compatibility qualification. | Reuse existing asset. | P2 |
| M5 scenario sweep | KEEP | Caption describes deterministic verdicts, not outcome prediction. | Reuse existing asset. | P3 |
| M6 offer history | KEEP | Caption identifies constructed events and the currency qualification. | Reuse existing asset. | P3 |
| Current application architecture | UPDATE | Existing architecture graphic predates the optional M8 backend stage and artifact. | Update to show non-blocking, price-excluding M8 scoring and its score-only output. | P1 |
| Genuine current application screenshot | CREATE (blocked) | The local Streamlit server starts, but the computer-use helper refused access to Google Chrome, so no genuine UI screenshot could be captured. | Capture later after browser control is approved; do not substitute a mockup. | P2 |
| Proposed four-experience architecture | UPDATE | Placeholder and text say M8 is only a future integration candidate. | Replace with a proposed UX diagram that marks optional experimental M8 scoring and preserves the proposed/current distinction. | P2 |
| M8 contamination sensitivity and investigation outcomes | CREATE | The report has tables but no compact visual summary of candidate sensitivity and the limited M3 evidence yield. | Generate a compact evidence-based figure from the frozen M8 experiment outputs; state that no threshold is selected for serving. | P1 |

## Recent evidence checked

- `8ea3bec` adds the M8 experiment, optional app integration, and the report image set.
- `91961ad` packages the Configuration A inference artifact and records exact score parity for 238,336 candidate rows.
- `c2258cd` updates repository documentation and dependency constraints.
- The live backend runs M8 independently of core M1/M2/M3 stages and records its status separately. The UI labels its output experimental and explains that the score is not a probability.
- The packaged artifact excludes asking price, applies no threshold or flag, passed runtime input checks, and is pinned to the recorded scikit-learn 1.9.1 compatibility build.
- The prior-project D1 source is [the AutoScout24 Zenodo record](https://zenodo.org/records/17643343). The record reports approximately 120,000 listings and a 548.6 MB CSV. A full fetch was attempted but was too slow to finish in this run; the incomplete temporary file was removed. No D1 statistics or plot were produced.
- The generated PNG names now match the report references: `fig5_1.png`, `fig6_1.png`, `fig6_2_four_experiences.png`, and `m8_sensitivity_and_evidence.png`.

No figures are marked REMOVE: the supplied report contains no clearly redundant figure once the two outdated placeholders and the missing M8 evidence are addressed.

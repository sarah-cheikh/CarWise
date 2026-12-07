# CarWise Architecture and Streamlit Integration Contract

## Six-module service flow

```text
Vehicle input
  └─ CarWiseService.evaluate_vehicle
       ├─ Module 1: price estimate + current conformal interval
       ├─ Module 2: descriptive market patterns
       ├─ Module 3: verified/exploratory comparable listings
       ├─ Module 4: conditional depreciation projection
       └─ Module 5: current deal assessment + separate future outlook
             └─ NegotiationSessionManager (Module 6)
                  ├─ create one session from the analysis snapshot
                  ├─ submit buyer/seller offer events and constraint updates
                  └─ return grounded explanation and offer history
```

The frontend should call these services and display their structured results. It should not duplicate prediction, retrieval, decision, or negotiation rules. Load/cache `CarWiseService` once per application process/session resource; create one negotiation session per active buyer workflow and reuse its upstream analysis. Do not rerun model/retrieval for each offer.

## Evidence boundaries for the user journey

- Present today’s model estimate/interval and comparable asking-price range as separate evidence.
- Present Module 2 patterns as descriptive co-occurrence, never causal claims.
- Label Module 4 as a conditional cross-sectional advertised-price projection. Display horizon, annual mileage, support status, and limitations. Do not display a future interval or guaranteed resale value.
- Keep Module 5’s `current_deal_assessment` separate from `future_ownership_outlook`. Future projections do not change the current deal verdict or become a direct offer discount.
- Keep Module 6 affordability and offer movement separate from market evidence; cite only evidence available in its report.

## Application status

`app/app.py` is empty in this checkout. The service layer supports the intended six-step journey, and its integration contract is defined above. A Streamlit frontend, form validation, state persistence, resource caching, accessibility, and deployment configuration are not implemented or tested here.

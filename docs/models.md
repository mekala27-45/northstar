# Model evidence and decisions

All model outcomes are computed by the question pipeline and stored in the question manifest, with heldout rows and model scorecards alongside the charts. Fixed model settings live in source code; observed scores belong in the generated report.

## Forecast

The forecast excludes calendar weeks that are incomplete or delivery-censored. All eligible weeks remain in chronological order. Naive, seasonal naive, moving average, damped ETS and LightGBM receive the same rolling origins. Early origins select the method and calibrate absolute-error intervals. Later origins measure empirical coverage. A baseline can win and retains its name in the report. The seasonal-naive fallback period is explicit when a full annual history is unavailable.

Source comparability is a separate rule. A complete calendar week must have at least ten accepted purchases on every day before it can support comparison or forecasting. The same daily floor applies to monthly comparisons. This fixed coverage floor rejects sparse opening periods and the closing collection tail without choosing dates or optimizing forecast scores. It cannot distinguish source coverage from genuinely low demand. Observed GMV remains in the output table with separate source-sparse and delivery-censoring flags; excluded periods are not evidence of a business collapse.

The forecast's effective origin is the last observable week. Its first future weeks may overlap the recent censored tail of the source snapshot. Scenario multiplication is an assumption applied to forecast output, not a refitted model.

## Logistics

The target is delivered after the promise date. Purchase features are state, distance, category, weight, freight, purchase weekday, promise length, and previously completed seller deliveries. The historical lookup searches completion events that occurred before the current purchase, rather than taking a window over purchase order. Missing history remains missing information, represented by a zero completion count.

Temporal training and calibration labels must have arrived before the next partition starts. Logistic and LightGBM candidates are compared with a base-rate baseline. Candidate selection uses calibration-period Brier loss. Platt calibration fits on that period; the final temporal partition supplies reported ranking and probability metrics. Every promotion gate has an adversarial failure test, and a failed gate leaves the model unpromoted.

Delivery-time regression publishes a median baseline, heldout absolute error, and conformal coverage. LightGBM's native contribution method returns exact TreeSHAP contributions in raw log-odds space. These explain the tree candidate, even when a different candidate is selected.

## Reviews

The review driver regression uses seller-clustered intervals and adjusts its family of coefficient tests with Benjamini-Hochberg. The propensity-weighted lateness comparison remains observational. Its bootstrap is over orders, so its interval may understate seller dependence. A locally computed normal-approximation sample-size calculation documents a prospective randomized intervention; no external calculator was claimed to have run.

Text features fit only on early unique comments. Later unique comments supply heldout exact-star labels. Majority prediction is the baseline. Local multilingual weights and BERTopic are reported unavailable until actually configured and scored. NMF topic labels are discovered terms, and example comments retain their original Portuguese. English term glossaries are labeled as glossaries rather than full translations.

## Customer value

RFM quintiles use deterministic tie-breaking, but named segments rely on actual repeat counts. BG/NBD fits on an earlier calendar and is scored against a subsequent mature return window. Gamma-Gamma only scores monetary value for the repeating minority. Estimated future GMV is a purchase-value proxy, not profit or unrestricted lifetime revenue.

## Seller inactivity

Snapshots include sellers active in the trailing demand window. Their target becomes available only after a complete subsequent quarter. Temporal partitioning purges labels that would not yet be observed. Delivery and review features are recomputed using maturity relative to each snapshot, and live rankings have no future labels yet. Health-score weights express a documented operational preference.

## Discovery methods

Basket association rules require observed support, confidence and lift, but are discovery candidates without experimental validation. Anomaly scores use robust seasonal residuals and are screening values rather than p-values. PELT change dates arise from the explicit penalized objective, without a hand-selected holiday list. Cohort no-return survival is monotone by definition; monthly activity retention is not assumed monotone.

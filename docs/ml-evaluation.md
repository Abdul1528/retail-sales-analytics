# Model evaluation report

**Retail Sales Analytics · 17 December 2026**  
[Project](../README.md) · [Data definitions](data-dictionary.md) · [Model operations](../dashboards/MODEL_OPERATIONS.md)

## Decision summary

| Decision | Evidence | Recommended use |
|---|---|---|
| Segment identified buyers | Two clusters gave the strongest separation among K = 2–8. | Describe spend concentration. Confirm stability across dates. |
| Prioritize inactivity risk | Calibrated Gradient Boosting had the lowest comparison Brier score, narrowly ahead of logistic regression. | Review ranked buyers. Probabilities still run high. |
| Forecast sales | A four-week mean won validation and the last four weeks. It missed the holiday surge. | Show a planning baseline and disclose seasonal uncertainty. |
| Estimate customer revenue | Recent spending had lower buyer-level error than the two-part model. | Use the baseline for exploration. Avoid treating it as lifetime profit. |
| Recommend products | Hybrid beat popularity substantially and cosine narrowly. | Trial basket suggestions. Evaluate customer-history mode separately. |

## Evidence and scope

The evaluation uses verified artifacts from release `20261217T065059Z-7ef325a9` for clustering, churn, calibration, forecasts, customer value and basket counts. The registry stores the live recommendation index. Recommendation metrics come from the earlier on-demand benchmark. This review used existing results without retraining or rerunning the benchmark.

The data spans 1 December 2010–9 December 2011. The training runtime used Python 3.13.3, pandas 3.1.1, NumPy 2.5.5, SciPy 1.18.1, scikit-learn 1.9.1 and joblib 1.6.0. Monetary results are GBP. Future periods beyond the cutoff have no ground truth. Results describe this dataset. No randomized business experiment or external validation has been performed.

## 1. Customer clustering

[Implementation](../dashboards/retail_clusters.py) · [Dashboard](http://127.0.0.1:8501/Machine_Learning)

For 4,338 identified buyers, transform recency days, invoice count and gross spend with log(1 + x), then standardize. K-Means uses 20 initializations per K and seed 42. RFM segment labels are held aside for interpretation. Silhouette measures within-group cohesion relative to other groups, ranging from −1 to 1. Inertia is the sum of squared distances to cluster centres and tends to decline with K.

| K | Silhouette ↑ | Inertia ↓ | Smallest group |
|---:|---:|---:|---:|
| 2 | 0.4325 | 6,476.51 | 1,668 |
| 3 | 0.3372 | 4,858.08 | 762 |
| 4 | 0.3339 | 3,925.27 | 731 |
| 5 | 0.3182 | 3,269.07 | 344 |
| 6 | 0.3146 | 2,840.65 | 295 |
| 7 | 0.3103 | 2,532.98 | 230 |
| 8 | 0.3021 | 2,325.08 | 217 |

At K = 2 the higher-spending group had 1,668 buyers, six median invoices and £2,058.17 median spend. The second group had 2,670 buyers, one median invoice and £362.01 median spend. These are in-sample profiles. Group numbers are assigned by median spend within a fit and can change after retraining.

## 2. Purchase inactivity and calibration

[Original model](../dashboards/retail_churn.py) · [Comparison](../dashboards/churn_comparison.py)

At each cutoff, use identified buyers active in the preceding 180 days, including that cutoff. Rebuild RFM with only those purchases. The positive outcome is no eligible purchase in the following 60 days. A buyer can occur in multiple snapshots. This tests a later time window for existing customers.

| Feature cutoff | Outcome window | Buyers | Inactive |
|---|---|---:|---:|
| 12 Jun 2011 | 13 Jun–11 Aug | 2,630 | 58.6% |
| 11 Aug 2011 | 12 Aug–10 Oct | 2,798 | 54.0% |
| 10 Oct 2011 | 11 Oct–9 Dec | 3,007 | 46.9% |

**Original churn page.** Logistic regression trains on the first two snapshots. On the third, ROC AUC was 0.7123 versus 0.614 for ranking by recency alone. Brier score was 0.22017. Average estimated risk was 55.1% versus 46.9% observed. At the 70% threshold, 713 true positives, 384 false positives, 696 false negatives and 1,214 true negatives gave 65.0% precision and 50.6% recall.

After evaluation, refitting on all three snapshots flagged 847 of 3,477 eligible buyers for 10 December 2011–7 February 2012. Those flags are unverified estimates.

**Separate model comparison.** Train each estimator on June, freeze it, fit sigmoid calibration on August and evaluate on October. This different allocation explains the different logistic regression scores. AUC measures ranking. Brier is mean squared probability error, where zero is best.

| Model | AUC | Raw Brier | Calibrated Brier | Calibrated mean risk | Gap in percentage points |
|---|---:|---:|---:|---:|---:|
| Logistic Regression | 0.71193 | 0.22451 | 0.21755 | 53.52% | +6.66 |
| Random Forest | 0.70709 | 0.22608 | 0.21913 | 53.54% | +6.69 |
| Gradient Boosting | 0.71326 | 0.22417 | 0.21708 | 53.53% | +6.67 |

Calibration improved probability error for all three. The best two differ by only 0.00047 Brier. Inactivity declined across periods, and calibration left a substantial gap. The original page still uses logistic regression. Confirm any change on a fresh period with business costs for missed buyers and false alarms.

### Permutation importance

Mean increase in calibrated test Brier after ten shuffles of each feature. Larger increases show greater model reliance. Correlated inputs can share importance.

| Feature | Logistic | Forest | Boosting |
|---|---:|---:|---:|
| Recency | 0.00002 | 0.00502 | 0.00574 |
| Frequency | 0.03787 | 0.02233 | 0.03117 |
| Monetary | 0.00828 | 0.01343 | 0.01039 |

Frequency ranked first for every model. This does not establish a causal effect of increasing purchase frequency.

## 3. Weekly sales forecasting

[Implementation](../dashboards/retail_forecast.py)

Use 52 Monday–Sunday weeks from 6 December 2010 through 4 December 2011. Skip the partial opening and reporting weeks. The week starting 27 December 2010 has no transactions and contributes zero recorded sales. Missing data and a closure cannot be distinguished from transactions alone.

Five expanding training windows each predict four weeks after a one-week gap. Choose the lowest validation MAE across 20 weekly predictions, then test once on 7 November–4 December 2011. The gap matches the incomplete reporting week. Exponential smoothing chooses a weight within each training fold. Ridge uses four standardized weekly lags and recursive predictions.

| Net model | Validation MAE | Test MAE | Test RMSE | Test WAPE |
|---|---:|---:|---:|---:|
| Four-week average | £39,550 | £85,188 | £89,561 | 25.24% |
| Exponential smoothing | £43,058 | £94,969 | £98,912 | 28.14% |
| Last week | £45,493 | £100,142 | £103,888 | 29.67% |
| Ridge autoregression | £52,295 | £115,128 | £117,680 | 34.11% |

MAE averages absolute misses. RMSE gives large errors more weight. WAPE divides summed absolute errors by summed absolute observations. Bias averages forecast minus actual. All four models underestimated every final test week. The winning net model predicted £1,009,413.87 against £1,350,164.25 recorded. The gross four-week average also won, with £78,042 test MAE and 22.38% WAPE.

Refitting on all complete weeks projected £1,350,164.25 net and £1,394,573.73 gross for 12 December 2011–8 January 2012. The flat average repeats the previous four-week total by construction. The shaded range uses the 90th percentile of absolute validation errors. Its coverage is unverified.

## 4. Customer value

[Implementation](../dashboards/retail_clv.py)

Use the same three cutoffs and 180-day RFM inputs. The first two periods train the model. The target is total spending over the next 60 days, including zeros. The final evaluation covers 3,007 buyers with £1,940,559.48 observed gross purchases.

| Method | Predicted total | MAE per buyer | Underestimate |
|---|---:|---:|---:|
| Recent spending divided by three | £1,376,819.99 | £502.56 | 29.1% |
| Logistic purchase probability × Gamma conditional spend | £1,127,174.52 | £530.27 | 41.9% |

The page defaults to the smaller error on this one test. A new period is needed to independently assess that choice. The subsequent simulation for 3,477 buyers estimates £1,761,725.80 from the baseline and £1,705,441.91 from the fitted model. Neither includes margins, acquisition costs or full customer lifetimes.

## 5. Basket rules and recommendations

[Frequent itemsets](../dashboards/retail_baskets.py) · [Recommendation engine](../dashboards/retail_recommend.py)

Apriori and FP-Growth agreed on 829 single products, 894 pairs and 258 triples at minimum support 1% over 19,773 baskets. The 2,562 directional rules cover one suggested item per rule. Agreement validates counting consistency. It cannot measure incremental sales.

For evaluation, train only on invoices before 11 October 2011. Reveal one randomly chosen product per later multi-product basket using seed 42. Rank five products, excluding the revealed item. Compare against the hidden items in 4,614 baskets. Cosine requires at least three joint invoices. Hybrid weights average cosine and strongest positive-lift rule confidence equally. Popular items fill gaps.

| Method | Precision@5 | Recall@5 | Hit rate |
|---|---:|---:|---:|
| Popular | 7.07% | 1.74% | 26.44% |
| Cosine | 17.69% | 7.40% | 51.63% |
| Hybrid | 17.79% | 7.48% | 51.78% |

Precision averages hits divided by five. Recall averages hits divided by hidden items. Hit rate is the share of baskets with at least one match. The 0.10 percentage-point precision advantage over cosine is small. Test multiple seeds and later windows. Customer-history mode needs a separate next-purchase test that excludes previously purchased items.

## Reproduction and governance

Use the [evaluation pages](dashboard-guide.md) to inspect the metrics. For recommendations, enable **Show historical basket test**. Compare the version displayed in the sidebar with this report. The [trainer](../dashboards/train_models.py) verifies computational consistency and the [operations guide](../dashboards/MODEL_OPERATIONS.md) describes publication. Preserve this report when results change. Record the new data cutoff, model version and evaluation windows in the next review.

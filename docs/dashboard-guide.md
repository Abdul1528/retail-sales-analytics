# Dashboard user guide

[Project setup](../README.md) · [Definitions](data-dictionary.md) · [Evaluation report](ml-evaluation.md)

## Open and navigate

Start the app using the README and visit [Sales overview](http://127.0.0.1:8501/). The links below point to the local Windows server. If the sidebar is hidden, open it using the upper-left control. Choose a page under Business performance, Customers or Merchandising. The logo returns to Sales overview.

The data covers December 2010 through 9 December 2011. Dates beyond the cutoff are forecasts. Each page has its own controls. Selecting a country on Sales overview leaves the other pages unchanged. To inspect a chart, hover over a point or bar. On a narrow screen the KPI cards stack. Use the dataframe fullscreen control for wide tables.

## A five-minute walkthrough

1. Open **Executive summary** and confirm £9,748,131.07 net sales and 19,960 orders. Find November 2011 in the monthly chart.
2. On **Sales overview**, select United Kingdom in Markets. Compare its net sales with the all-market figure. Remove the selection to restore all markets.
3. On **Product analysis**, enter WHITE and rank by Units. Clear the search before reviewing cancellations across the full catalogue.
4. On **Customer analytics**, find the December 2010 cohort at M1. Switch between Share and Buyers to see 36.6% and 324 buyers.
5. On **Market basket analysis**, select Pairs, search for 22386 and set minimum confidence to 60%. Then open **Product recommendations** and compare methods with that code.

## Business performance

### [Executive summary](http://127.0.0.1:8501/Executive_Summary)

Use the four full-period KPIs to orient the analysis. The chart ranks complete calendar months. The business priority cards show market concentration, cancellation value relative to gross sales and average order value. Select **Review products** or **Explore baskets** to investigate. Expand **Monthly figures and definitions** to include partial months.

### [Sales overview](http://127.0.0.1:8501/)

Select **MySQL** in the sidebar for the database or **Local snapshot** for the processed CSV. Set both invoice dates and choose zero or more markets. An empty market selection means all markets. Compare gross, net and cancellations in the time series. Change **Rank by** to reorder the top eight markets. The market table includes the full filtered selection.

### [Product analysis](http://127.0.0.1:8501/Product_Analysis)

Select invoice months, search a code or product description, and choose Net, Gross, Units or Cancelled. The top-ten chart and table use the same filters. Codes retain their original case. Descriptions are representative when names vary. This page includes service charges. A cancellation appears in the month recorded.

### [Sales forecasting](http://127.0.0.1:8501/Sales_Forecasting)

Choose net or gross sales and a forecast model. The selector starts with the lowest validation error. Read the next four full weeks in the table. Switch **Evaluation period** between Validation and Final test to see whether rankings persisted. Negative bias means underprediction. The shaded band summarizes prior error and offers no guaranteed coverage. The reporting week is intentionally skipped.

## Customers

### [Customer analytics](http://127.0.0.1:8501/Customer_Analytics)

Compare segments by buyers, gross spend or orders. Open **Segment rules and buyer details** to filter customer records. RFM stands for recency, frequency and monetary value. The customer KPIs exclude unknown IDs.

Read the retention heatmap across a row. M0 is the original cohort. M1 is the next calendar month. A buyer can return after skipping a month. A zero means nobody returned in an observable month. A blank indicates a future month. An asterisk flags partial data. Use the cohort table for exact values.

### [Customer clustering](http://127.0.0.1:8501/Machine_Learning)

Change K to compare two through eight groups when the data supports them. Open **Compare model scores** and inspect silhouette, inertia and group sizes. Read the median profiles before assigning a business label. Switch the scatter plot between Days and Orders. The heatmap compares learned groups with RFM rules. Group 1 always ranks highest by median spending within that fit.

### [Customer lifetime value](http://127.0.0.1:8501/Customer_Lifetime_Value)

Choose Recent spending or Two-part RFM. Select one or more segments to narrow the forecast. Compare observed spend, next-60-day estimates and projected totals. In the two-part method, probability multiplied by conditional spending gives expected purchases. Segments use the last 180 days. The test section remains fixed across segments. This estimate covers gross revenue only.

### [Churn prediction](http://127.0.0.1:8501/Churn_Prediction)

Move the risk threshold and open **Inspect flagged buyers**. At 70%, the reference forecast flags 847 buyers. Raising the threshold can reduce false alarms and miss more inactive buyers. Compare precision and recall in the historical test. Inactivity means no purchase over 60 days. It can be temporary.

### [Model comparison](http://127.0.0.1:8501/Model_Comparison)

Select Logistic Regression, Random Forest or Gradient Boosting. Lower Brier scores indicate smaller probability errors. Higher ROC AUC indicates better ranking. On the calibration chart, points below the diagonal indicate overprediction. Hover to check sample size. The permutation chart shows how much shuffling a feature worsens predictions. Changing this selector does not replace the model on Churn prediction.

## Merchandising

### [Market basket analysis](http://127.0.0.1:8501/Market_Basket_Analysis)

Choose Pairs, Triples or Both. Filter support, confidence and lift. Search the starting product and choose a ranking. Inspect a rule to see its suggested product and shared invoices. Support measures reach, confidence measures the conditional purchase rate and lift compares that rate to overall popularity. Reversing a pair changes confidence. Reduce filters if the result is empty.

### [Product recommendations](http://127.0.0.1:8501/Product_Recommendations)

In Basket mode, select up to ten products. In Customer history mode, choose an identified buyer. The latest invoice provides the starting products and earlier purchases are excluded. Choose Hybrid, Cosine or Popular and request 3–15 suggestions. The Evidence column explains each match. Popular fallbacks have no score. Check stock separately before offering items.

Enable **Show historical basket test** to compare five recommendations per basket. The benchmark stays fixed when the live selection changes. It evaluates basket completion only.

## Export a report

Open **Export this table**, then choose **Download CSV** or **Download Excel**. The export panel builds one aggregate table per page. Check the active filters and record the data cutoff alongside the export. Keep customer-level detail private, including any files obtained from a table toolbar.

| Page | Export contents |
|---|---|
| Executive summary | Monthly sales including partial months |
| Sales overview | Sales by selected markets and dates |
| Product analysis | Filtered product ranking |
| Sales forecasting | Four weeks of estimates and error ranges |
| Customer analytics | Cohort retention in selected display mode |
| Customer clustering | Profiles for the selected K |
| Customer lifetime value | Selected customer segment totals |
| Churn prediction | Historical confusion matrix at selected threshold |
| Model comparison | Model and calibration scores |
| Market basket analysis | Filtered rules with percentages |
| Product recommendations | Historical benchmark, available after enabling the test |

## Refresh and troubleshoot

| Symptom | What to check |
|---|---|
| Local link will not open | Start Streamlit from the project root. Confirm the launch port matches the link. |
| Slow first visit | Database reads and model checks can take tens of seconds. Wait for loading to finish. Cached revisits are usually faster. |
| MySQL unavailable | Confirm the local service and CLI configuration. Use Local snapshot on Sales overview if available. Avoid sharing terminal output containing account information. |
| Numbers differ across pages | Clear page filters. Check full versus partial periods, all purchases versus identified buyers, and all codes versus merchandise. |
| Data appears stale | Use the page’s sidebar refresh control. Query caches generally last five minutes. Refreshing data does not reload the warehouse. |
| Live calculation message | The saved inputs did not match or an artifact could not be verified. The app uses the existing calculation and requests a check. Open **Model versions** and revisit after completion. |
| Historical results differ from the report | Compare the active release and data dates. See [model operations](../dashboards/MODEL_OPERATIONS.md) for task status and recovery. |

Closing a browser tab leaves the local server running. Stop it from its launching terminal with Ctrl+C when finished.

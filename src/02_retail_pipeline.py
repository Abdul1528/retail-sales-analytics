"""Reproducible retail profiling, classification and analytical outputs."""
from pathlib import Path
import argparse, json
import pandas as pd
import numpy as np

ROOT = Path(__file__).resolve().parents[1]

def transform(raw):
    required = ['InvoiceNo','StockCode','Description','Quantity','InvoiceDate','UnitPrice','CustomerID','Country']
    missing = set(required) - set(raw.columns)
    if missing:
        raise ValueError(f'Missing source columns: {sorted(missing)}')
    if raw.empty:
        raise ValueError('Source workbook has no records')
    d = raw[required].copy()
    d.insert(0, 'line_id', np.arange(1, len(d)+1))
    d['duplicate_flag'] = d.drop(columns='line_id').duplicated()
    for c in ['InvoiceNo','StockCode','Description','Country']:
        d[c] = d[c].astype('string').str.strip().replace('', pd.NA)
    d['CustomerID'] = d['CustomerID'].astype('Int64').astype('string')
    d['Quantity'] = pd.to_numeric(d['Quantity'], errors='coerce')
    d['UnitPrice'] = pd.to_numeric(d['UnitPrice'], errors='coerce')
    d['InvoiceDate'] = pd.to_datetime(d['InvoiceDate'], errors='coerce')
    d['amount'] = (d.Quantity*d.UnitPrice).round(4)
    cancel = d.InvoiceNo.str.upper().str.startswith('C').fillna(False)
    valid = d.InvoiceDate.notna() & d.InvoiceNo.notna() & d.StockCode.notna() & d.Quantity.notna() & d.UnitPrice.notna()
    d['transaction_type'] = np.select(
        [x.fillna(False).to_numpy(dtype=bool) for x in (~valid, d.UnitPrice.le(0), cancel & d.Quantity.lt(0), ~cancel & d.Quantity.gt(0))],
        ['invalid','nonpositive_price','cancellation','sale'], default='adjustment')
    # Exact repeats are flagged, not deleted from the source. Exclude from core metrics as a documented assumption.
    return d

def analyze(d):
    eligible = d.loc[~d.duplicate_flag]
    sales = eligible.loc[eligible.transaction_type.eq('sale')].copy()
    returns = eligible.loc[eligible.transaction_type.eq('cancellation')].copy()
    if sales.empty:
        raise ValueError('No eligible positive sales; cannot calculate sales KPIs')
    sales['month'] = sales.InvoiceDate.dt.to_period('M').astype(str)
    returns['month'] = returns.InvoiceDate.dt.to_period('M').astype(str)
    monthly = sales.groupby('month').agg(gross_sales=('amount','sum'),orders=('InvoiceNo','nunique'),units=('Quantity','sum')).join(
        returns.groupby('month').amount.sum().mul(-1).rename('cancellation_value'), how='outer').fillna(0).reset_index()
    monthly['net_sales'] = monthly.gross_sales-monthly.cancellation_value
    last_day = d.InvoiceDate.max()
    monthly['partial_month'] = monthly.month.eq(last_day.strftime('%Y-%m')) & (last_day.day != last_day.days_in_month)
    known = sales.dropna(subset=['CustomerID']).copy()
    snapshot = d.InvoiceDate.max().normalize()+pd.Timedelta(days=1)
    rfm = known.groupby('CustomerID').agg(last_purchase=('InvoiceDate','max'),frequency=('InvoiceNo','nunique'),monetary=('amount','sum')).reset_index()
    rfm['recency'] = (snapshot-rfm.last_purchase.dt.normalize()).dt.days
    for col, ascending in [('recency',False),('frequency',True),('monetary',True)]:
        rfm[col+'_score'] = np.ceil(rfm[col].rank(pct=True,ascending=ascending,method='average')*5).astype(int).clip(1,5)
    rfm['segment'] = np.select([rfm.recency_score.ge(4)&rfm.frequency_score.ge(4)&rfm.monetary_score.ge(4),rfm.recency_score.le(2)&rfm.frequency_score.ge(3),rfm.frequency.ge(2)],['Champions','At risk','Repeat'],default='Single order')
    known['cohort'] = known.groupby('CustomerID').InvoiceDate.transform('min').dt.to_period('M')
    known['activity'] = known.InvoiceDate.dt.to_period('M')
    known['month_offset'] = (known.activity.dt.year-known.cohort.dt.year)*12+known.activity.dt.month-known.cohort.dt.month
    cohort = known.groupby(['cohort','month_offset']).CustomerID.nunique().rename('active_customers').reset_index()
    cohort['cohort_size'] = cohort.groupby('cohort').active_customers.transform('first')
    cohort['retention'] = cohort.active_customers/cohort.cohort_size
    country = sales.groupby('Country', dropna=False).agg(gross_sales=('amount','sum'),orders=('InvoiceNo','nunique')).join(returns.groupby('Country', dropna=False).amount.sum().mul(-1).rename('cancellation_value'),how='outer').fillna(0).reset_index()
    country['net_sales']=country.gross_sales-country.cancellation_value
    product = sales.groupby('StockCode').agg(description=('Description','first'),gross_sales=('amount','sum'),units=('Quantity','sum')).join(returns.groupby('StockCode').amount.sum().mul(-1).rename('cancellation_value'),how='outer').fillna({'gross_sales':0,'units':0,'cancellation_value':0}).reset_index()
    product['net_sales']=product.gross_sales-product.cancellation_value
    metrics = dict(raw_rows=len(d),duplicate_rows=int(d.duplicate_flag.sum()),missing_customer=int(d.CustomerID.isna().sum()),missing_description=int(d.Description.isna().sum()),negative_quantity=int(d.Quantity.lt(0).sum()),zero_price=int(d.UnitPrice.eq(0).sum()),negative_price=int(d.UnitPrice.lt(0).sum()),min_date=str(d.InvoiceDate.min()),max_date=str(d.InvoiceDate.max()),gross_sales=round(float(sales.amount.sum()),2),cancellation_value=round(float(-returns.amount.sum()),2),net_sales=round(float(sales.amount.sum()+returns.amount.sum()),2),orders=int(sales.InvoiceNo.nunique()),customers=int(known.CustomerID.nunique()),units=int(sales.Quantity.sum()),average_order_value=round(float(sales.amount.sum()/sales.InvoiceNo.nunique()),2),repeat_customer_rate=float(rfm.frequency.ge(2).mean()) if len(rfm) else None,cancellation_invoice_count=int(returns.InvoiceNo.nunique()),sale_rows=len(sales),cancellation_rows=len(returns),excluded_other_rows=int(len(eligible)-len(sales)-len(returns)))
    return metrics, {'monthly':monthly,'customer_rfm':rfm,'cohort':cohort,'country':country,'product':product}

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--input',type=Path,default=ROOT/'data/raw/Online Retail.xlsx')
    p.add_argument('--output',type=Path,default=ROOT/'data/processed')
    a=p.parse_args()
    raw=pd.read_excel(a.input,engine='openpyxl',dtype={'InvoiceNo':'string','StockCode':'string'})
    d=transform(raw)
    m,tables=analyze(d)
    a.output.mkdir(parents=True,exist_ok=True)
    d.to_csv(a.output/'retail_lines.csv',index=False)
    for k,v in tables.items(): v.to_csv(a.output/(k+'.csv'),index=False)
    (a.output/'metrics.json').write_text(json.dumps(m,indent=2))
    print(json.dumps(m,indent=2))

if __name__=='__main__': main()

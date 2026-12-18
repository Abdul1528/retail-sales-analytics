import importlib.util
from pathlib import Path
import pandas as pd
spec=importlib.util.spec_from_file_location('pipeline',Path(__file__).resolve().parents[1]/'src/02_retail_pipeline.py')
p=importlib.util.module_from_spec(spec); spec.loader.exec_module(p)

def test_classification_and_revenue():
    raw=pd.DataFrame([['1','A','item',2,'2011-01-01',5,1,'UK'],['1','A','item',2,'2011-01-01',5,1,'UK'],['C2','A','item',-1,'2011-01-02',5,1,'UK'],['3','B','item',1,'2011-01-03',0,None,'UK'],['4','B','item',1,'2011-01-04',3,None,'UK']],columns=['InvoiceNo','StockCode','Description','Quantity','InvoiceDate','UnitPrice','CustomerID','Country'])
    d=p.transform(raw); m,t=p.analyze(d)
    assert len(d)==5 and d.duplicate_flag.sum()==1
    assert m['gross_sales']==13 and m['cancellation_value']==5 and m['net_sales']==8
    assert m['customers']==1 and m['orders']==2
    assert m['sale_rows']+m['cancellation_rows']+m['excluded_other_rows']+m['duplicate_rows']==len(d)
    assert t['cohort'].retention.iloc[0]==1

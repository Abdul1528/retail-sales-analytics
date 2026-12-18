import importlib.util
from pathlib import Path
import unittest
import pandas as pd
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('pipeline',ROOT/'src/02_retail_pipeline.py')
p=importlib.util.module_from_spec(spec);spec.loader.exec_module(p)
COLS=['InvoiceNo','StockCode','Description','Quantity','InvoiceDate','UnitPrice','CustomerID','Country']
def frame(rows):return pd.DataFrame(rows,columns=COLS)
class PipelineTests(unittest.TestCase):
    def test_classifications_and_totals(self):
        d=p.transform(frame([
            ['1','A','x',2,'2011-01-01',5,1,'UK'],
            ['1','A','x',2,'2011-01-01',5,1,'UK'],
            ['C2','A','x',-1,'2011-01-02',5,1,'UK'],
            ['3','B','x',1,'2011-01-03',0,None,'UK'],
            ['4','B','x',1,'2011-01-04',3,None,'UK'],
            ['5','B','x',-1,'2011-01-05',3,1,'UK'],
            ['', 'B','x',1,'2011-01-06',3,1,'UK']]))
        m,t=p.analyze(d)
        self.assertEqual(d.transaction_type.tolist(),['sale','sale','cancellation','nonpositive_price','sale','adjustment','invalid'])
        self.assertEqual((m['gross_sales'],m['cancellation_value'],m['net_sales']),(13,5,8))
        self.assertEqual((m['orders'],m['customers'],m['duplicate_rows']),(2,1,1))
        self.assertEqual(sum(m[k] for k in ['sale_rows','cancellation_rows','excluded_other_rows','duplicate_rows']),len(d))
        self.assertEqual(t['cohort'].retention.iloc[0],1)
    def test_cohort_repeat_invoice_grain_and_partial_month(self):
        d=p.transform(frame([
            ['1','A','x',1,'2011-01-01',5,1,'UK'],
            ['1','B','y',1,'2011-01-01',3,1,'UK'],
            ['2','A','x',2,'2011-02-28',5,1,'UK']]))
        m,t=p.analyze(d)
        self.assertEqual(m['orders'],2);self.assertEqual(m['repeat_customer_rate'],1)
        self.assertEqual(t['customer_rfm'].frequency.iloc[0],2)
        self.assertEqual(t['cohort'].retention.tolist(),[1.,1.])
        self.assertFalse(t['monthly'].partial_month.any())
    def test_missing_country_remains_in_revenue(self):
        d=p.transform(frame([['1','A','x',1,'2011-01-01',5,1,None]]))
        m,t=p.analyze(d);self.assertAlmostEqual(t['country'].net_sales.sum(),m['net_sales'])
    def test_source_contract(self):
        with self.assertRaises(ValueError):p.transform(pd.DataFrame({'Quantity':[1]}))
        with self.assertRaises(ValueError):p.transform(frame([]))
    def test_no_sales(self):
        d=p.transform(frame([['C1','A','x',-1,'2011-01-01',5,1,'UK']]))
        with self.assertRaisesRegex(ValueError,'No eligible'):p.analyze(d)
if __name__=='__main__':unittest.main()

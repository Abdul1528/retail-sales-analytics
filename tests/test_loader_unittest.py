from pathlib import Path
import importlib.util, unittest, tempfile, csv
from unittest.mock import Mock
spec=importlib.util.spec_from_file_location('loader',Path(__file__).resolve().parents[1]/'src/03_load_mysql.py')
p=importlib.util.module_from_spec(spec);spec.loader.exec_module(p)
class LoaderTests(unittest.TestCase):
    def test_nonempty_table_refused(self):
        conn=Mock();cur=conn.cursor.return_value
        cur.fetchone.side_effect=[('retail_sales_analytics','retail_loader@localhost'),(1,)]
        with self.assertRaisesRegex(RuntimeError,'not empty'):p.load(conn,Path('not-used'),{'raw_rows':1})
        conn.rollback.assert_called_once();conn.commit.assert_not_called();cur.executemany.assert_not_called()
    def test_wrong_identity_refused(self):
        conn=Mock();conn.cursor.return_value.fetchone.return_value=('retail_sales_analytics','root@localhost')
        with self.assertRaisesRegex(RuntimeError,'Unexpected'):p.load(conn,Path('not-used'),{'raw_rows':1})
        conn.rollback.assert_called_once();conn.commit.assert_not_called()
    def test_transaction_commit_or_rollback(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'lines.csv'
            with path.open('w',newline='') as f:
                w=csv.writer(f);w.writerow(p.COLS);w.writerow([1,'1','A','x',1,'2011-01-01 00:00:00',5,1,'UK','False',5,'sale'])
            for gross,success in [(5,True),(6,False)]:
                conn=Mock();cur=conn.cursor.return_value
                cur.fetchone.side_effect=[('retail_sales_analytics','retail_loader@localhost'),(0,),(1,1,gross,0)]
                metrics={'raw_rows':1,'gross_sales':5,'cancellation_value':0}
                if success:p.load(conn,path,metrics);conn.commit.assert_called_once();conn.rollback.assert_not_called()
                else:
                    with self.assertRaisesRegex(RuntimeError,'mismatch'):p.load(conn,path,metrics)
                    conn.rollback.assert_called_once();conn.commit.assert_not_called()
if __name__=='__main__': unittest.main()

"""Read-only verification against Python outputs using the saved retail_ai login.
Also supports a disposable in-memory SQLite reference validation (not MySQL certification).
"""
import argparse, csv, json, math, sqlite3, subprocess, shutil
from pathlib import Path
from datetime import datetime
ROOT=Path(__file__).resolve().parents[1]
QUERIES={
 'totals': """SELECT COUNT(*), COUNT(DISTINCT line_id), SUM(CASE WHEN duplicate_flag=1 THEN 1 ELSE 0 END) FROM retail_lines""",
 'sales': """SELECT SUM(amount),COUNT(DISTINCT InvoiceNo),COUNT(DISTINCT CustomerID),SUM(Quantity),COUNT(*) FROM v_sales""",
 'cancellations': """SELECT -SUM(amount),COUNT(DISTINCT InvoiceNo),COUNT(*) FROM v_cancellations""",
 'monthly': """SELECT DATE_FORMAT(InvoiceDate,'%Y-%m'), SUM(CASE WHEN transaction_type='sale' THEN amount ELSE 0 END), -SUM(CASE WHEN transaction_type='cancellation' THEN amount ELSE 0 END), SUM(amount),COUNT(DISTINCT CASE WHEN transaction_type='sale' THEN InvoiceNo END),SUM(CASE WHEN transaction_type='sale' THEN Quantity ELSE 0 END) FROM retail_lines WHERE duplicate_flag=0 AND transaction_type IN ('sale','cancellation') GROUP BY DATE_FORMAT(InvoiceDate,'%Y-%m')""",
 'country': """SELECT Country,SUM(CASE WHEN transaction_type='sale' THEN amount ELSE 0 END),-SUM(CASE WHEN transaction_type='cancellation' THEN amount ELSE 0 END),SUM(amount),COUNT(DISTINCT CASE WHEN transaction_type='sale' THEN InvoiceNo END) FROM retail_lines WHERE duplicate_flag=0 AND transaction_type IN ('sale','cancellation') GROUP BY Country""",
 'product': """SELECT StockCode,SUM(CASE WHEN transaction_type='sale' THEN amount ELSE 0 END),-SUM(CASE WHEN transaction_type='cancellation' THEN amount ELSE 0 END),SUM(amount),SUM(CASE WHEN transaction_type='sale' THEN Quantity ELSE 0 END) FROM retail_lines WHERE duplicate_flag=0 AND transaction_type IN ('sale','cancellation') GROUP BY StockCode""",
 'rfm': """SELECT CustomerID, DATEDIFF((SELECT MAX(InvoiceDate) FROM retail_lines),MAX(InvoiceDate))+1,COUNT(DISTINCT InvoiceNo),SUM(amount) FROM v_sales WHERE CustomerID IS NOT NULL GROUP BY CustomerID""",
 'cohort': """WITH first_purchase AS (SELECT CustomerID,MIN(InvoiceDate) first_date FROM v_sales WHERE CustomerID IS NOT NULL GROUP BY CustomerID),
 activity AS (SELECT s.CustomerID,DATE_FORMAT(f.first_date,'%Y-%m') cohort, (YEAR(s.InvoiceDate)-YEAR(f.first_date))*12+MONTH(s.InvoiceDate)-MONTH(f.first_date) month_offset FROM v_sales s JOIN first_purchase f ON s.CustomerID=f.CustomerID),
 sizes AS (SELECT cohort,COUNT(DISTINCT CustomerID) cohort_size FROM activity WHERE month_offset=0 GROUP BY cohort)
 SELECT a.cohort,a.month_offset,COUNT(DISTINCT a.CustomerID),z.cohort_size FROM activity a JOIN sizes z ON a.cohort=z.cohort GROUP BY a.cohort,a.month_offset,z.cohort_size""",
}
EXPECTED={
 'monthly': ('monthly.csv',['month'],['gross_sales','cancellation_value','net_sales','orders','units']),
 'country': ('country.csv',['Country'],['gross_sales','cancellation_value','net_sales','orders']),
 'product': ('product.csv',['StockCode'],['gross_sales','cancellation_value','net_sales','units']),
 'rfm': ('customer_rfm.csv',['CustomerID'],['recency','frequency','monetary']),
 'cohort': ('cohort.csv',['cohort','month_offset'],['active_customers','cohort_size']),
}
MONEY={'gross_sales','cancellation_value','net_sales','monetary'}
def mysql_executor(exe):
    def run(sql):
        cmd=[exe,'--no-defaults','--login-path=retail_ai','--database=retail_sales_analytics',
             '--default-character-set=utf8mb4','--batch','--skip-column-names','--raw','--execute='+sql]
        r=subprocess.run(cmd,capture_output=True,text=True,encoding='utf-8',check=True,timeout=180)
        return [tuple(line.split('\t')) for line in r.stdout.splitlines()]
    identity=run('SELECT DATABASE(), CURRENT_USER()')
    if identity != [('retail_sales_analytics','retail_ai@localhost')]:
        raise RuntimeError(f'Unexpected connection identity: {identity!r}')
    print('Verified local identity:',identity)
    grants=run('SHOW GRANTS')
    print('Grants:',grants)
    # Refuse unexpected privileges/roles; inspect before running data queries.
    for (grant,) in grants:
        u=grant.upper()
        read_only=(u.startswith('GRANT USAGE ON *.* TO ') or
                   (u.startswith('GRANT SELECT, SHOW VIEW ON ') or u.startswith('GRANT SELECT ON ')) and
                   'ON `RETAIL_SALES_ANALYTICS`.* TO ' in u)
        if not read_only or 'WITH GRANT OPTION' in u:
            raise RuntimeError('Unexpected grant; review local account before continuing')
    return run
def sqlite_executor(csvpath):
    db=sqlite3.connect(':memory:')
    db.execute('CREATE TABLE retail_lines(line_id INTEGER PRIMARY KEY, InvoiceNo TEXT, StockCode TEXT, Description TEXT, Quantity INTEGER, InvoiceDate TEXT, UnitPrice REAL, CustomerID TEXT, Country TEXT, duplicate_flag INTEGER, amount REAL, transaction_type TEXT)')
    columns=['line_id','InvoiceNo','StockCode','Description','Quantity','InvoiceDate','UnitPrice','CustomerID','Country','duplicate_flag','amount','transaction_type']
    def rows():
        with csvpath.open(encoding='utf-8',newline='') as f:
            for d in csv.DictReader(f):
                d['duplicate_flag']=int(d['duplicate_flag']=='True')
                yield tuple(None if d[k]=='' else d[k] for k in columns)
    db.executemany('INSERT INTO retail_lines VALUES (?,?,?,?,?,?,?,?,?,?,?,?)',rows())
    db.execute("CREATE VIEW v_sales AS SELECT * FROM retail_lines WHERE duplicate_flag=0 AND transaction_type='sale'")
    db.execute("CREATE VIEW v_cancellations AS SELECT * FROM retail_lines WHERE duplicate_flag=0 AND transaction_type='cancellation'")
    db.create_function('DATE_FORMAT',2,lambda value,fmt: datetime.fromisoformat(value).strftime(fmt) if value else None)
    db.create_function('YEAR',1,lambda v:int(v[:4]))
    db.create_function('MONTH',1,lambda v:int(v[5:7]))
    db.create_function('DATEDIFF',2,lambda a,b:(datetime.fromisoformat(a).date()-datetime.fromisoformat(b).date()).days)
    db.execute('PRAGMA query_only=ON')
    return lambda sql:db.execute(sql).fetchall(), db
def compare(output,run):
    m=json.loads((output/'metrics.json').read_text())
    actual={}
    def check(name,result,expected,tolerance):
        if not math.isclose(float(result),float(expected),rel_tol=0,abs_tol=tolerance):
            raise AssertionError(f'{name}: SQL {result} != Python {expected}')
    for name,fields,expected in [
        ('totals',['raw_rows','unique_ids','duplicate_rows'],[m['raw_rows'],m['raw_rows'],m['duplicate_rows']]),
        ('sales',['gross_sales','orders','customers','units','sale_rows'],[m[k] for k in ['gross_sales','orders','customers','units','sale_rows']]),
        ('cancellations',['cancellation_value','cancellation_invoice_count','cancellation_rows'],[m[k] for k in ['cancellation_value','cancellation_invoice_count','cancellation_rows']])]:
        row=run(QUERIES[name])[0]
        for f,v,e in zip(fields,row,expected):check(f,v,e,.01 if f in MONEY else 0)
        actual[name]=dict(zip(fields,row))
        print('PASS',name,actual[name])
    for name,(filename,keys,fields) in EXPECTED.items():
        def key(values):return tuple('' if x is None or x=='NULL' else str(x) for x in values)
        with (output/filename).open(encoding='utf-8',newline='') as f:
            exp={key([r[k] for k in keys]):[r[k] for k in fields] for r in csv.DictReader(f)}
        got={key(r[:len(keys)]):r[len(keys):] for r in run(QUERIES[name])}
        if got.keys()!=exp.keys():
            raise AssertionError(f'{name}: keys differ: {list(got.keys()-exp.keys())[:5]} / {list(exp.keys()-got.keys())[:5]}')
        for k,v in got.items():
            for f,value,e in zip(fields,v,exp[k]):check(f'{name} {k} {f}',value,e,.01 if f in MONEY else 0)
        print(f'PASS {name}: {len(exp):,} keyed rows; {len(fields)} measures')
        actual[name]={'rows_validated':len(exp),'measures':fields}
    return actual
def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,default=ROOT/'data/processed');p.add_argument('--engine',choices=['mysql','sqlite-reference'],default='mysql');p.add_argument('--mysql-exe');p.add_argument('--report',type=Path)
    args=p.parse_args(); db=None
    try:
        if args.engine=='mysql':
            exe=args.mysql_exe or shutil.which('mysql') or r'C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe'
            run=mysql_executor(exe)
        else:run,db=sqlite_executor(args.output/'retail_lines.csv')
        v=compare(args.output,run)
        report={'engine':args.engine,'status':'passed','results':v}
        if args.report:args.report.write_text(json.dumps(report,indent=2,default=str))
        print('ALL RECONCILIATION CHECKS PASSED:',args.engine)
    finally:
        if db:db.close()
if __name__=='__main__':main()

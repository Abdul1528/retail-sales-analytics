"""User-operated, limited-privilege loader. Never uses retail_ai or root."""
from pathlib import Path
from getpass import getpass
import argparse, csv, json
from decimal import Decimal
ROOT=Path(__file__).resolve().parents[1]
COLS=['line_id','InvoiceNo','StockCode','Description','Quantity','InvoiceDate','UnitPrice','CustomerID','Country','duplicate_flag','amount','transaction_type']
def load(conn,path,expected):
    cur=conn.cursor()
    sql='INSERT INTO retail_lines ('+','.join(COLS)+') VALUES ('+','.join(['%s']*len(COLS))+')'
    try:
        cur.execute('SELECT DATABASE(), CURRENT_USER()')
        if cur.fetchone()!=('retail_sales_analytics','retail_loader@localhost'):
            raise RuntimeError('Unexpected database or account; refusing to load.')
        cur.execute('SELECT COUNT(*) FROM retail_lines')
        if cur.fetchone()[0]: raise RuntimeError('Table not empty; refusing to overwrite or append. Review existing data first.')
        n=0; batch=[]
        with path.open(encoding='utf-8',newline='') as f:
            reader=csv.DictReader(f)
            if not set(COLS).issubset(reader.fieldnames or []):raise ValueError('Missing required CSV fields')
            for row in reader:
                if row['duplicate_flag'] not in ('True','False'):raise ValueError('Invalid duplicate flag')
                row['duplicate_flag']=int(row['duplicate_flag']=='True')
                batch.append(tuple(None if row[c]=='' else row[c] for c in COLS))
                if len(batch)==2000:
                    cur.executemany(sql,batch);n+=len(batch);batch=[]
            if batch:cur.executemany(sql,batch);n+=len(batch)
        if n!=expected['raw_rows']:raise RuntimeError('CSV count differs from Python metric')
        cur.execute("""SELECT COUNT(*), COUNT(DISTINCT line_id), 
        SUM(CASE WHEN duplicate_flag=0 AND transaction_type='sale' THEN amount ELSE 0 END),
        -SUM(CASE WHEN duplicate_flag=0 AND transaction_type='cancellation' THEN amount ELSE 0 END)
        FROM retail_lines""")
        count,unique,gross,cancel=cur.fetchone()
        if count!=n or unique!=n:raise RuntimeError('Database row count mismatch')
        for name,v in [('gross_sales',gross),('cancellation_value',cancel)]:
            if abs(Decimal(str(v))-Decimal(str(expected[name])))>Decimal('0.01'):
                raise RuntimeError(f'Database {name} mismatch; rollback')
        conn.commit();print(f'Committed {n} lines; unique IDs and gross/cancellation values verified.')
    except Exception:
        conn.rollback();raise
    finally:cur.close()
def main():
    p=argparse.ArgumentParser()
    p.add_argument('--input',type=Path,default=ROOT/'data/processed/retail_lines.csv')
    p.add_argument('--metrics',type=Path,default=ROOT/'data/processed/metrics.json')
    args=p.parse_args()
    expected=json.loads(args.metrics.read_text())
    import mysql.connector
    conn=mysql.connector.connect(host='localhost',port=3306,user='retail_loader',password=getpass('Loader password: '),database='retail_sales_analytics',autocommit=False)
    try:load(conn,args.input,expected)
    finally:conn.close()
if __name__=='__main__':main()

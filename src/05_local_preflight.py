"""Safe local readiness check; no writes to MySQL."""
import pathlib, shutil, subprocess, sys
ROOT=pathlib.Path(__file__).resolve().parents[1]
print("Python executable:",sys.executable)
print("Project root:",ROOT)
for name in ["data/raw/Online Retail.xlsx","data/processed/retail_lines.csv","src/04_validate_mysql.py","sql/02_schema.sql","reports/LOCAL_EXECUTION_GUIDE.md"]:
    p=ROOT/name
    print(("FOUND" if p.exists() else "MISSING"),name)
mysql=shutil.which("mysql") or r"C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe"
if not pathlib.Path(mysql).exists():
    print("BLOCKED: MySQL CLI unavailable in this environment.")
    sys.exit(2)
cmd=[str(mysql),"--no-defaults","--login-path=retail_ai","--database=retail_sales_analytics","--batch","--skip-column-names","--execute=SELECT DATABASE(), CURRENT_USER();"]
try:
    result=subprocess.run(cmd,capture_output=True,text=True,timeout=30,check=True)
    if result.stdout.strip()!="retail_sales_analytics\tretail_ai@localhost":
        raise RuntimeError("Unexpected database identity; refusing further queries.")
    print("Read-only database identity verified.")
    r=subprocess.run(cmd[:-1]+["--execute=SHOW GRANTS; SHOW TABLES;"],capture_output=True,text=True,timeout=30,check=True)
    print(r.stdout)
except (subprocess.SubprocessError,RuntimeError) as exc:
    print("BLOCKED:",type(exc).__name__,"; verify local MySQL login path in PowerShell without sharing credentials.")
    sys.exit(2)
print("If table and analytic views exist, run src/04_validate_mysql.py; otherwise use LOCAL_EXECUTION_GUIDE.md.")

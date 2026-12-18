"""Profile the immutable source workbook. No database writes."""
import argparse
from pathlib import Path
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]

def profile(path):
    if not path.is_file():
        raise FileNotFoundError(f"Workbook missing: {path}")
    with pd.ExcelFile(path, engine="openpyxl") as workbook:
        print("Available worksheets:", workbook.sheet_names)
        df = pd.read_excel(workbook, sheet_name=0, dtype={"InvoiceNo":"string","StockCode":"string"})
    print("\nDataset dimensions:", df.shape)
    print("\nColumn names:")
    print(df.columns.tolist())
    print("\nData types:")
    print(df.dtypes)
    print("\nDataset information:")
    df.info()
    print("\nMissing values:")
    print(df.isnull().sum())
    print("\nMissing value percentage:")
    print((df.isnull().mean() * 100).round(2))
    print("\nTotal duplicate records:")
    print(df.duplicated().sum())
    print("\nStatistical summary:")
    print(df.describe().to_string())
    print("\nDate range:", df["InvoiceDate"].min(), "to", df["InvoiceDate"].max())
    print("Distinct recorded countries:", df["Country"].nunique())
    print("Negative quantities:", df["Quantity"].lt(0).sum())
    print("Nonpositive prices:", df["UnitPrice"].le(0).sum())

if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--input",type=Path,default=ROOT/"data/raw/Online Retail.xlsx")
    args=parser.parse_args()
    profile(args.input)

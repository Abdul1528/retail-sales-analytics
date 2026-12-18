import pandas as pd
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent

DATA_PATH = PROJECT_ROOT / "data" / "raw" / "Online Retail.xlsx"

print("Dataset path:", DATA_PATH)
print("Dataset exists:", DATA_PATH.exists())

with pd.ExcelFile(DATA_PATH, engine="openpyxl") as excel_file:
    print("\nAvailable worksheets:")
    print(excel_file.sheet_names)

df: pd.DataFrame = pd.read_excel(
    DATA_PATH,
    sheet_name=0,
    engine="openpyxl"
)

print("\nFirst 5 records:")
print(df.head())

print("\nDataset dimensions:")
print("Total rows:", df.shape[0])
print("Total columns:", df.shape[1])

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
print(df.describe())
print("\nTransaction Period:")

print("Start Date:", df["InvoiceDate"].min())
print("End Date:", df["InvoiceDate"].max())
negative_quantity = df[df["Quantity"] < 0]

print("\nNegative Quantity Records:")
print(len(negative_quantity))

print("\nSample Negative Quantity Records:")
print(negative_quantity.head())
print("\nZero Unit Price Records:")
print((df["UnitPrice"] == 0).sum())

print("\nNegative Unit Price Records:")
print((df["UnitPrice"] < 0).sum())
cancelled_transactions = df[
    df["InvoiceNo"].astype("string")
    .str.startswith("C", na=False)
]

print("\nCancelled Transaction Records:")
print(len(cancelled_transactions))

print("\nSample Cancelled Transactions:")
print(cancelled_transactions.head())
print("\nTotal Countries:")
print(df["Country"].nunique())

print("\nTop 10 Countries by Transaction Count:")
print(df["Country"].value_counts().head(10))

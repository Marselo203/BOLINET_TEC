import pandas as pd

file_path = "SISTEMAS/INVENTARIO SISTEMAS 2025 V2 2026.ods"

try:
    xl = pd.ExcelFile(file_path, engine="odf")
    sheet_names = xl.sheet_names
    for sheet in sheet_names:
        df = xl.parse(sheet)
        print(f"=== Sheet: {sheet} ===")
        print(f"Columns: {list(df.columns)}")
        print(df.head(3).to_string())
        print("\n")
except Exception as e:
    print(f"Error: {e}")

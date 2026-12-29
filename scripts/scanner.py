import csv
import io
import os
import pandas as pd
import requests

WATCHLIST_FILE = "watchlist.csv"
NSE_EQUITY_URL = "https://archives.nseindia.com/content/equities/EQUITY_L.csv"

def load_fallback_symbols():
    symbols = []
    if not os.path.exists(WATCHLIST_FILE):
        return symbols
    with open(WATCHLIST_FILE, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            sym = row.get("symbol", "").strip()
            if sym:
                symbols.append(sym if sym.endswith(".NS") else f"{sym}.NS")
    return symbols

def fetch_all_nse_symbols():
    headers = {"User-Agent": "Mozilla/5.0", "Accept": "text/csv,*/*"}
    try:
        r = requests.get(NSE_EQUITY_URL, headers=headers, timeout=20)
        r.raise_for_status()
        df = pd.read_csv(io.StringIO(r.text))
        sym_col = "SYMBOL" if "SYMBOL" in df.columns else df.columns[0]
        series_col = " SERIES" if " SERIES" in df.columns else ("SERIES" if "SERIES" in df.columns else None)
        if series_col:
            df = df[df[series_col].astype(str).str.strip() == "EQ"]
        symbols = [f"{str(s).strip()}.NS" for s in df[sym_col].dropna().unique()]
        return sorted(symbols)
    except Exception:
        return load_fallback_symbols()

import csv
import json
import os
from datetime import datetime, timezone
import yfinance as yf
import pandas as pd

WATCHLIST_FILE = "watchlist.csv"
OUTPUT_FILE = "data.json"

def load_symbols():
    symbols = []
    if not os.path.exists(WATCHLIST_FILE):
        return symbols
    with open(WATCHLIST_FILE, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            sym = row.get("symbol", "").strip()
            if sym:
                symbols.append(sym)
    return symbols

def analyze_stock(symbol):
    try:
        ticker = yf.Ticker(symbol)
        # 5 वर्षांचा Weekly डेटा (200 SMA आणि 2-3 वर्षांचा base बघण्यासाठी)
        df = ticker.history(period="5y", interval="1wk")
        if df.empty or len(df) < 200:
            return None

        close = df["Close"]
        high = df["High"]
        low = df["Low"]
        volume = df["Volume"]

        # Weekly SMAs
        sma20 = close.rolling(20).mean().iloc[-1]
        sma50 = close.rolling(50).mean().iloc[-1]
        sma100 = close.rolling(100).mean().iloc[-1]
        sma200 = close.rolling(200).mean().iloc[-1]

        price = float(close.iloc[-1])
        info = ticker.info or {}

        # Market Cap (Crore मध्ये)
        mcap_raw = info.get("marketCap")
        mcap_cr = round(mcap_raw / 1e7, 0) if mcap_raw else None

        # Must-Have Filter 1: Price ₹80 - ₹1000
        if not (80 <= price <= 1000):
            return None

        # Must-Have Filter 2: Market Cap ₹2,000 - ₹20,000 Cr (किंवा data नसेल तर सोडू नका)
        if mcap_cr is not None and not (2000 <= mcap_cr <= 20000):
            return None

        # 2-3 वर्षांच्या High पासून Correction %
        high_3y = float(high.tail(156).max())  # ~3 years = 156 weeks
        correction_pct = round(((price - high_3y) / high_3y) * 100, 2)

        # Must-Have Filter 3: Correction / Base (High पासून किमान 15% खाली)
        if correction_pct > -15:
            return None

        # SMA Bundle Spread %
        smas = [sma20, sma50, sma100, sma200]
        sma_spread_pct = round(((max(smas) - min(smas)) / min(smas)) * 100, 2)
        dist_200_pct = round(((price - sma200) / sma200) * 100, 2)

        # Must-Have Filter 4: 200 SMA जवळ (-15% ते +20%) किंवा घट्ट bundle (<25%)
        near_200 = -15 <= dist_200_pct <= 20
        tight_bundle = sma_spread_pct <= 25
        if not (near_200 or tight_bundle):
            return None

        # Scoring (कमी-जास्त असलं तरी चालेल)
        score = 0
        reasons = []

        # 1. SMA Bundle Tightness
        if sma_spread_pct <= 12:
            score += 30
            reasons.append("Tight SMA Bundle")
        elif sma_spread_pct <= 20:
            score += 15
            reasons.append("Forming Bundle")

        # 2. 200 SMA Reclaim / Touch
        prev_close = float(close.iloc[-2])
        if price >= sma200 and prev_close < sma200:
            score += 25
            reasons.append("200 SMA Reclaim")
        elif -5 <= dist_200_pct <= 8:
            score += 15
            reasons.append("Near 200 SMA")

        # 3. Price Action (Weekly Bullish & Volume)
        last_open = float(df["Open"].iloc[-1])
        prev_high = float(high.iloc[-2])
        avg_vol_8w = float(volume.tail(9).iloc[:-1].mean())
        last_vol = float(volume.iloc[-1])

        if price > last_open and price > prev_high:
            score += 20
            reasons.append("Weekly Breakout")
        if avg_vol_8w > 0 and last_vol > (avg_vol_8w * 1.5):
            score += 15
            reasons.append("High Volume")

        # 4. Basic Fundamentals
        roe = info.get("returnOnEquity")
        de = info.get("debtToEquity")
        pe = info.get("trailingPE")
        if roe and roe > 0.10:
            score += 5
        if de is not None and de < 100:
            score += 5

        # Trap / Warning Flag (सोपा प्राथमिक अंदाज)
        flag = "GENUINE_WATCH"
        if avg_vol_8w > 0 and last_vol > (avg_vol_8w * 4) and price < last_open:
            flag = "TRAP_RISK"

        return {
            "symbol": symbol.replace(".NS", ""),
            "yahoo_symbol": symbol,
            "price": round(price, 2),
            "mcap_cr": mcap_cr,
            "correction_pct": correction_pct,
            "sma20": round(float(sma20), 2),
            "sma50": round(float(sma50), 2),
            "sma100": round(float(sma100), 2),
            "sma200": round(float(sma200), 2),
            "sma_spread_pct": sma_spread_pct,
            "dist_200_pct": dist_200_pct,
            "pe": round(pe, 1) if pe else None,
            "roe_pct": round(roe * 100, 1) if roe else None,
            "debt_eq": round(de / 100, 2) if de is not None else None,
            "score": score,
            "flag": flag,
            "reasons": reasons,
        }
    except Exception as e:
        print(f"Error {symbol}: {e}")
        return None

def main():
    symbols = load_symbols()
    results = []
    for sym in symbols:
        data = analyze_stock(sym)
        if data:
            results.append(data)

    results.sort(key=lambda x: x["score"], reverse=True)

    output = {
        "updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "total_scanned": len(symbols),
        "matched": len(results),
        "stocks": results,
    }
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2)
    print(f"Done: {len(results)} / {len(symbols)} matched.")

if __name__ == "__main__":
    main()

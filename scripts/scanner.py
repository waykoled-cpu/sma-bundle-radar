import csv
import io
import json
import os
import time
from datetime import datetime, timezone
import pandas as pd
import requests
import yfinance as yf

WATCHLIST_FILE = "watchlist.csv"
OUTPUT_FILE = "data.json"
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
        r = requests.get(NSE_EQUITY_URL, headers=headers, timeout=25)
        r.raise_for_status()
        df = pd.read_csv(io.StringIO(r.text))
        sym_col = "SYMBOL" if "SYMBOL" in df.columns else df.columns[0]
        series_col = (
            " SERIES"
            if " SERIES" in df.columns
            else ("SERIES" if "SERIES" in df.columns else None)
        )
        if series_col:
            df = df[df[series_col].astype(str).str.strip() == "EQ"]
        symbols = sorted({f"{str(s).strip()}.NS" for s in df[sym_col].dropna().unique()})
        return symbols if symbols else load_fallback_symbols()
    except Exception as e:
        print(f"NSE fetch failed, using fallback: {e}")
        return load_fallback_symbols()


def chunked(lst, size=100):
    for i in range(0, len(lst), size):
        yield lst[i : i + size]


def build_reason(price, mcap_cr, corr_pct, spread_pct, dist_200_pct, flag, reasons):
    mcap_txt = f"₹{int(mcap_cr)} Cr" if mcap_cr is not None else "MCap N/A"
    parts = [
        f"₹{price}",
        mcap_txt,
        f"3Y {corr_pct}%",
        f"SMA {spread_pct}%",
        f"200SMA {dist_200_pct:+.1f}%",
    ]
    if reasons:
        parts.append(", ".join(reasons))
    if flag == "TRAP_RISK":
        parts.append("Trap/Pump-Dump तपासा")
    else:
        parts.append("Order block & FII/DII manual तपासा")
    return " | ".join(parts)


def scan_batch_weekly(symbols, batch_size=100):
    candidates = []
    for batch in chunked(symbols, batch_size):
        try:
            data = yf.download(
                tickers=" ".join(batch),
                period="5y",
                interval="1wk",
                group_by="ticker",
                threads=True,
                progress=False,
            )
        except Exception as e:
            print(f"Batch error: {e}")
            continue

        for sym in batch:
            try:
                if len(batch) == 1:
                    df = data
                else:
                    if not hasattr(data, "columns") or sym not in data.columns.get_level_values(0):
                        continue
                    df = data[sym]
                if df is None or df.empty:
                    continue
                df = df.dropna(subset=["Close", "High", "Low"])
                if len(df) < 200:
                    continue

                close = df["Close"]
                high = df["High"]
                vol = df["Volume"] if "Volume" in df.columns else pd.Series([0] * len(df))

                price = float(close.iloc[-1])
                if not (80 <= price <= 1000):
                    continue

                sma20 = float(close.rolling(20).mean().iloc[-1])
                sma50 = float(close.rolling(50).mean().iloc[-1])
                sma100 = float(close.rolling(100).mean().iloc[-1])
                sma200 = float(close.rolling(200).mean().iloc[-1])

                high_3y = float(high.tail(156).max())
                corr_pct = round(((price - high_3y) / high_3y) * 100, 2)
                if corr_pct > -15:
                    continue

                smas = [sma20, sma50, sma100, sma200]
                spread_pct = round(((max(smas) - min(smas)) / min(smas)) * 100, 2)
                dist_200_pct = round(((price - sma200) / sma200) * 100, 2)

                if not (-15 <= dist_200_pct <= 20 or spread_pct <= 25):
                    continue

                prev_close = float(close.iloc[-2])
                last_open = float(df["Open"].iloc[-1])
                prev_high = float(high.iloc[-2])
                avg_vol_8w = float(vol.tail(9).iloc[:-1].mean())
                last_vol = float(vol.iloc[-1])

                score = 0
                reasons = []
                if spread_pct <= 12:
                    score += 30
                    reasons.append("Tight SMA Bundle")
                elif spread_pct <= 20:
                    score += 15
                    reasons.append("Forming Bundle")

                if price >= sma200 and prev_close < sma200:
                    score += 25
                    reasons.append("200 SMA Reclaim")
                elif -5 <= dist_200_pct <= 8:
                    score += 15
                    reasons.append("Near 200 SMA")

                if price > last_open and price > prev_high:
                    score += 20
                    reasons.append("Weekly Breakout")
                if avg_vol_8w > 0 and last_vol > (avg_vol_8w * 1.5):
                    score += 15
                    reasons.append("High Volume")

                flag = (
                    "TRAP_RISK"
                    if (avg_vol_8w > 0 and last_vol > (avg_vol_8w * 4) and price < last_open)
                    else "GENUINE_WATCH"
                )

                candidates.append(
                    {
                        "symbol": sym.replace(".NS", ""),
                        "yahoo_symbol": sym,
                        "price": round(price, 2),
                        "corr_pct": corr_pct,
                        "spread_pct": spread_pct,
                        "dist_200_pct": dist_200_pct,
                        "score": score,
                        "flag": flag,
                        "reasons": reasons,
                    }
                )
            except Exception:
                continue
    return candidates


def enrich_fundamentals(candidates, limit=80):
    final_list = []
    candidates.sort(key=lambda x: x["score"], reverse=True)
    for item in candidates[:limit]:
        mcap_cr = None
        pe = None
        roe_pct = None
        debt_eq = None
        try:
            info = yf.Ticker(item["yahoo_symbol"]).info or {}
            mcap_raw = info.get("marketCap")
            if mcap_raw:
                mcap_cr = round(mcap_raw / 1e7, 0)
                if not (2000 <= mcap_cr <= 20000):
                    continue
            pe_raw = info.get("trailingPE")
            roe_raw = info.get("returnOnEquity")
            de_raw = info.get("debtToEquity")
            pe = round(pe_raw, 1) if pe_raw else None
            roe_pct = round(roe_raw * 100, 1) if roe_raw else None
            debt_eq = round(de_raw / 100, 2) if de_raw is not None else None

            score = item["score"]
            if roe_raw and roe_raw > 0.10:
                score += 5
            if de_raw is not None and de_raw < 100:
                score += 5
            item["score"] = score
        except Exception:
            pass
        time.sleep(0.15)

        reason = build_reason(
            item["price"],
            mcap_cr,
            item["corr_pct"],
            item["spread_pct"],
            item["dist_200_pct"],
            item["flag"],
            item["reasons"],
        )
        final_list.append(
            {
                **item,
                "mcap_cr": mcap_cr,
                "pe": pe,
                "roe_pct": roe_pct,
                "debt_eq": debt_eq,
                "reason": reason,
            }
        )
    final_list.sort(key=lambda x: x["score"], reverse=True)
    return final_list


def main():
    symbols = fetch_all_nse_symbols()
    print(f"Loaded symbols: {len(symbols)}")
    candidates = scan_batch_weekly(symbols, batch_size=100)
    stocks = enrich_fundamentals(candidates, limit=80)
    output = {
        "updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "total_scanned": len(symbols),
        "candidates": len(candidates),
        "matched": len(stocks),
        "stocks": stocks,
    }
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)
    print(f"Done: {len(stocks)} matched out of {len(symbols)}")


if __name__ == "__main__":
    main()

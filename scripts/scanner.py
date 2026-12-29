import yfinance as yf
import pandas as pd

def chunked(lst, size=100):
    for i in range(0, len(lst), size):
        yield lst[i:i + size]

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
                df = data[sym] if len(batch) > 1 else data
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

                flag = "TRAP_RISK" if (avg_vol_8w > 0 and last_vol > (avg_vol_8w * 4) and price < last_open) else "GENUINE_WATCH"

                candidates.append({
                    "symbol": sym.replace(".NS", ""),
                    "yahoo_symbol": sym,
                    "price": round(price, 2),
                    "corr_pct": corr_pct,
                    "spread_pct": spread_pct,
                    "dist_200_pct": dist_200_pct,
                    "score": score,
                    "flag": flag,
                    "reasons": reasons,
                })
            except Exception:
                continue
    return candidates

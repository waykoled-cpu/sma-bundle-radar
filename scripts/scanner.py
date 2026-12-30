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


def safe_pct(curr, prev):
    try:
        if curr is None or prev is None or prev == 0:
            return None
        return round(((curr - prev) / abs(prev)) * 100, 1)
    except Exception:
        return None


def get_fundamentals_report(yahoo_symbol, sector_peers_map):
    ticker = yf.Ticker(yahoo_symbol)
    info = {}
    try:
        info = ticker.info or {}
    except Exception:
        info = {}

    mcap_raw = info.get("marketCap")
    mcap_cr = round(mcap_raw / 1e7, 0) if mcap_raw else None

    pe_raw = info.get("trailingPE")
    pe = round(float(pe_raw), 1) if pe_raw else None

    roe_raw = info.get("returnOnEquity")
    roe_pct = round(float(roe_raw) * 100, 1) if roe_raw is not None else None

    de_raw = info.get("debtToEquity")
    debt_eq = round(float(de_raw) / 100, 2) if de_raw is not None else None

    rev_growth_yoy = info.get("revenueGrowth")
    rev_yoy_pct = round(float(rev_growth_yoy) * 100, 1) if rev_growth_yoy is not None else None

    earn_growth_yoy = info.get("earningsGrowth")
    profit_yoy_pct = round(float(earn_growth_yoy) * 100, 1) if earn_growth_yoy is not None else None

    sector = info.get("sector") or "General"
    industry = info.get("industry") or "NSE Equity"

    profit_qoq_pct = None
    ocf_status = "Unknown"
    fcf_status = "Unknown"
    debt_trend = "Unknown"

    try:
        q_inc = ticker.quarterly_income_stmt
        if q_inc is not None and not q_inc.empty:
            net_rows = [r for r in q_inc.index if "Net Income" in str(r)]
            if net_rows:
                s = q_inc.loc[net_rows[0]].dropna()
                if len(s) >= 2:
                    profit_qoq_pct = safe_pct(float(s.iloc[0]), float(s.iloc[1]))
    except Exception:
        pass

    try:
        q_cf = ticker.quarterly_cashflow
        if q_cf is not None and not q_cf.empty:
            ocf_rows = [r for r in q_cf.index if "Operating Cash Flow" in str(r)]
            fcf_rows = [r for r in q_cf.index if "Free Cash Flow" in str(r)]
            if ocf_rows:
                v = float(q_cf.loc[ocf_rows[0]].dropna().iloc[0])
                ocf_status = "Positive" if v > 0 else "Negative"
            if fcf_rows:
                v = float(q_cf.loc[fcf_rows[0]].dropna().iloc[0])
                fcf_status = "Positive" if v > 0 else "Negative"
    except Exception:
        pass

    try:
        q_bs = ticker.quarterly_balance_sheet
        if q_bs is not None and not q_bs.empty:
            d_rows = [r for r in q_bs.index if "Total Debt" in str(r)]
            if d_rows:
                ds = q_bs.loc[d_rows[0]].dropna()
                if len(ds) >= 2:
                    diff = safe_pct(float(ds.iloc[0]), float(ds.iloc[1]))
                    if diff is not None:
                        if diff < -2:
                            debt_trend = f"कमी होतोय ({diff}%)"
                        elif diff > 5:
                            debt_trend = f"वाढतोय (+{diff}%)"
                        else:
                            debt_trend = f"स्थिर ({diff:+.1f}%)"
    except Exception:
        pass

    if debt_trend == "Unknown" and debt_eq is not None:
        if debt_eq < 0.5:
            debt_trend = "कमी कर्ज (Low Debt)"
        elif debt_eq < 1.2:
            debt_trend = "मध्यम कर्ज"
        else:
            debt_trend = "जास्त कर्ज"

    sym_clean = yahoo_symbol.replace(".NS", "")
    peers = [p for p in sector_peers_map.get(sector, []) if p != sym_clean][:5]

    good_points = []
    bad_points = []
    f_score = 50

    if rev_yoy_pct is not None:
        if rev_yoy_pct >= 12:
            f_score += 12
            good_points.append({"title": f"Sales/Revenue YoY +{rev_yoy_pct}%", "impact": "जास्त"})
        elif rev_yoy_pct > 0:
            f_score += 5
            good_points.append({"title": f"Revenue वाढ +{rev_yoy_pct}%", "impact": "कमी"})
        else:
            f_score -= 12
            bad_points.append({"title": f"Revenue घट {rev_yoy_pct}%", "impact": "जास्त"})

    if profit_yoy_pct is not None:
        if profit_yoy_pct >= 15:
            f_score += 12
            good_points.append({"title": f"Profit YoY +{profit_yoy_pct}%", "impact": "जास्त"})
        elif profit_yoy_pct > 0:
            f_score += 5
            good_points.append({"title": f"Profit वाढ +{profit_yoy_pct}%", "impact": "कमी"})
        else:
            f_score -= 12
            bad_points.append({"title": f"Profit घट {profit_yoy_pct}%", "impact": "जास्त"})

    if profit_qoq_pct is not None:
        if profit_qoq_pct > 0:
            f_score += 6
            good_points.append({"title": f"QoQ Profit वाढ +{profit_qoq_pct}%", "impact": "कमी"})
        else:
            f_score -= 6
            bad_points.append({"title": f"QoQ Profit घट {profit_qoq_pct}%", "impact": "कमी"})

    if ocf_status == "Positive":
        f_score += 10
        good_points.append({"title": "Operating Cashflow Positive", "impact": "जास्त"})
    elif ocf_status == "Negative":
        f_score -= 10
        bad_points.append({"title": "Operating Cashflow Negative", "impact": "जास्त"})

    if debt_eq is not None:
        if debt_eq <= 0.6:
            f_score += 8
            good_points.append({"title": f"Debt/Equity {debt_eq} (कमी कर्ज)", "impact": "जास्त"})
        elif debt_eq >= 1.8:
            f_score -= 10
            bad_points.append({"title": f"Debt/Equity {debt_eq} (जास्त कर्ज)", "impact": "जास्त"})

    if roe_pct is not None:
        if roe_pct >= 15:
            f_score += 8
            good_points.append({"title": f"ROE {roe_pct}% (चांगली कार्यक्षमता)", "impact": "जास्त"})
        elif roe_pct < 8:
            f_score -= 6
            bad_points.append({"title": f"ROE {roe_pct}% (कमी)", "impact": "कमी"})

    if pe is not None and pe > 60:
        f_score -= 6
        bad_points.append({"title": f"P/E {pe} (महाग valuation)", "impact": "कमी"})
    elif pe is not None and 0 < pe <= 28:
        f_score += 5
        good_points.append({"title": f"P/E {pe} (वाजवी valuation)", "impact": "कमी"})

    f_score = max(0, min(100, f_score))

    if f_score >= 70:
        verdict = "Strong Fundamental"
    elif f_score >= 50:
        verdict = "Moderate / Watch"
    else:
        verdict = "Weak / Risky"

    return {
        "mcap_cr": mcap_cr,
        "pe": pe,
        "roe_pct": roe_pct,
        "debt_eq": debt_eq,
        "sector": sector,
        "industry": industry,
        "peers": peers,
        "rev_yoy_pct": rev_yoy_pct,
        "profit_yoy_pct": profit_yoy_pct,
        "profit_qoq_pct": profit_qoq_pct,
        "ocf_status": ocf_status,
        "fcf_status": fcf_status,
        "debt_trend": debt_trend,
        "fundamental_score": f_score,
        "fundamental_verdict": verdict,
        "good_points": good_points,
        "bad_points": bad_points,
    }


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

                tech_score = 0
                reasons = []
                if spread_pct <= 12:
                    tech_score += 30
                    reasons.append("Tight SMA Bundle")
                elif spread_pct <= 20:
                    tech_score += 15
                    reasons.append("Forming Bundle")

                if price >= sma200 and prev_close < sma200:
                    tech_score += 25
                    reasons.append("200 SMA Reclaim")
                elif -5 <= dist_200_pct <= 8:
                    tech_score += 15
                    reasons.append("Near 200 SMA")

                if price > last_open and price > prev_high:
                    tech_score += 20
                    reasons.append("Weekly Breakout")
                if avg_vol_8w > 0 and last_vol > (avg_vol_8w * 1.5):
                    tech_score += 15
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
                        "tech_score": min(100, tech_score),
                        "flag": flag,
                        "reasons": reasons,
                    }
                )
            except Exception:
                continue
    return candidates


def enrich_all(candidates, limit=80):
    candidates.sort(key=lambda x: x["tech_score"], reverse=True)
    selected = candidates[:limit]

    sector_peers_map = {}
    for item in selected:
        sec = "General"
        try:
            info = yf.Ticker(item["yahoo_symbol"]).info or {}
            sec = info.get("sector") or "General"
        except Exception:
            pass
        sector_peers_map.setdefault(sec, []).append(item["symbol"])
        time.sleep(0.08)

    final_list = []
    for item in selected:
        f = get_fundamentals_report(item["yahoo_symbol"], sector_peers_map)
        mcap_cr = f["mcap_cr"]
        if mcap_cr is not None and not (2000 <= mcap_cr <= 20000):
            continue

        combined_score = round(item["tech_score"] * 0.55 + f["fundamental_score"] * 0.45, 1)
        selection_reason = (
            f"Technical ({item['tech_score']}/100): {', '.join(item['reasons']) or 'Base'} "
            f"+ Fundamental ({f['fundamental_score']}/100): {f['fundamental_verdict']}."
        )

        final_list.append(
            {
                **item,
                **f,
                "score": combined_score,
                "selection_reason": selection_reason,
                "reason": (
                    f"₹{item['price']} | {f'₹{int(mcap_cr)} Cr' if mcap_cr else 'MCap N/A'} | "
                    f"Tech {item['tech_score']} / Fund {f['fundamental_score']} | {f['fundamental_verdict']}"
                ),
            }
        )
        time.sleep(0.12)

    final_list.sort(key=lambda x: x["score"], reverse=True)
    return final_list


def main():
    symbols = fetch_all_nse_symbols()
    print(f"Loaded symbols: {len(symbols)}")
    candidates = scan_batch_weekly(symbols, batch_size=100)
    stocks = enrich_all(candidates, limit=80)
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
